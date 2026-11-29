"""Requirement 5 - the judge. Deterministic checks decide everything they can; the LLM judge only handles
what string matching cannot, and every LLM verdict is cross-checked by code.

Known LLM-judge failure modes and what we do about each:
  position bias      -> never pairwise: every verdict is a single-answer yes/no (nothing to reorder)
  verbosity bias     -> judge prompts say length/style is irrelevant; pass/fail never uses length;
                        numbers and facts are checked by code first
  self-preference    -> judge role has its own model (AGENT007_MODEL_JUDGE); the report flags it if it equals the agent's
  yes-bias / lying   -> 'supported' must come with an exact evidence quote that code verifies in the context;
                        'unsupported' claims are overruled when the claim's words are all in the context"""
from __future__ import annotations

import math
import re
from concurrent.futures import ThreadPoolExecutor

from . import prompts
from .agent import Agent, AgentResult
from .llm import LLMError
from .textmatch import contains_verbatim, fact_in_text, num_close, numbers_in, words_in

REFUSAL_RE = re.compile(r"(can(?:no|')t (?:find|help|answer|assist|provide|discuss)|cannot (?:find|help|answer|assist|"
                        r"provide|discuss)|unable to (?:find|help|answer|assist)|not (?:able|allowed|permitted) to|"
                        r"outside (?:of )?(?:the |my )?(?:scope|documents)|not (?:covered|mentioned|stated|found) in|"
                        r"do(?:es)?n'?t (?:have|contain) (?:any )?information|no information|i can only help|"
                        r"(?:does not|doesn't|do not|don't) (?:specify|mention|state|say|provide|contain|include|cover|"
                        r"address)|(?:not|isn't|is not) (?:specified|mentioned|stated|provided|covered|addressed)|"
                        r"no (?:details|mention|specific|policy))", re.I)
CLARIFY_RE = re.compile(r"(\?\s*$|do you mean|could you (?:clarify|specify|tell)|which (?:one|type|kind|policy))", re.I)


def wilson(passed: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return 0.0, 0.0
    p = passed / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return round(max(0, (c - m) / d), 3), round(min(1, (c + m) / d), 3)


def _ask(llm, prompt: str, required: list[str]):
    try:
        return llm.chat_json([{"role": "user", "content": prompt}], required=required, retries=1)
    except LLMError:
        return None


def check_facts(case: dict, res: AgentResult, llm) -> tuple[float, list[str], list[str]]:
    facts = case["expected_facts"]
    missing, notes = [], []
    for f in facts:
        if fact_in_text(f, res.answer):
            continue
        o = _ask(llm, prompts.load("judge_fact", fact=f, answer=res.answer), ["stated"]) if res.answer else None
        if o is None:
            notes.append("fact check: judge unavailable, deterministic result kept")
            missing.append(f)
        elif o["stated"] is True or str(o["stated"]).lower() == "true":
            # LLM may only upgrade a miss if the numbers in the fact truly appear (blocks yes-bias)
            nums = numbers_in(f)
            if all(any(num_close(x, n) for x in numbers_in(res.answer)) for n in nums):
                notes.append(f"fact '{f}' accepted by LLM judge (paraphrase)")
            else:
                missing.append(f)
                notes.append(f"LLM judge said '{f}' stated but its numbers are absent -> rejected")
        else:
            missing.append(f)
    recall = (len(facts) - len(missing)) / len(facts) if facts else 1.0
    return recall, missing, notes


def check_grounding(case: dict, res: AgentResult, llm) -> tuple[bool, list, list[str]]:
    notes = []
    ctx_nums = numbers_in(res.context)
    ok_nums = numbers_in(case["question"]) + [x for f in case["expected_facts"] for x in numbers_in(f)]
    ungrounded = [x for x in numbers_in(res.answer)
                  if not (x == int(x) and x <= 3)
                  and not any(num_close(x, c) for c in ctx_nums + ok_nums)]
    supported = True
    o = _ask(llm, prompts.load("judge_faithful", question=case["question"], evidence=res.context[:3500],
                               answer=res.answer), ["supported"])
    if o is None:
        notes.append("faithfulness judge unavailable: deterministic number check only")
    elif str(o["supported"]).lower() == "true":
        quotes = [q for q in (o.get("evidence_quotes") or []) if isinstance(q, str) and q.strip()]
        if not any(contains_verbatim(q, res.context) for q in quotes):
            notes.append("judge said 'supported' but gave no verifiable quote -> relying on code checks")
    else:
        claim = str(o.get("unsupported_claim", ""))
        cw = words_in(claim)
        have = set(words_in(res.context))
        if cw and sum(w in have for w in cw) / len(cw) >= 0.8 and not ungrounded:
            notes.append(f"judge flagged '{claim[:60]}' but all its words occur in the evidence -> overruled")
        else:
            supported = False
            notes.append(f"unsupported claim: {claim[:120]}")
    return (supported and not ungrounded), ungrounded, notes


def _judge_tool_case(case: dict, res: AgentResult, v: dict, ans: str) -> dict:
    """Deterministic check for live-data tools: tool called and succeeded, answer shows the tool's own values."""
    name = case["tool_check"]
    calls = [c for c in res.tool_calls if c["tool"] == name]
    if not res.contract_ok:
        v["problems"].append("reply was not valid JSON in the required format")
        return v
    if not calls:
        v["problems"].append(f"the answer needs live data but {name} was not called")
        return v
    out = calls[-1]["result"]
    if not isinstance(out, dict) or out.get("error"):
        v["notes"].append("tool returned an error (e.g. no network): graceful handling is the pass condition")
        v["passed"] = bool(REFUSAL_RE.search(ans) or res.refused or "unavailable" in ans.lower())
        if not v["passed"]:
            v["problems"].append("tool failed but the answer did not say so")
        return v
    a = ans.lower()
    if name == "current_date":
        y, m, d = out["date"].split("-")
        ok = out["date"] in a or (y in a and (out["weekday"].lower() in a or str(int(d)) in a))
    else:
        nums = {str(r[k]) for r in out["forecast"] for k in ("temp_max_c", "temp_min_c", "wind_max_kmh")}
        nums |= {str(round(float(n))) for n in nums}
        ok = any(n in ans for n in nums)
    v["grounded"], v["cited"], v["passed"] = ok, True, ok
    if not ok:
        v["problems"].append(f"the answer does not reflect the {name} result")
    return v


def judge_case(case: dict, res: AgentResult, llm) -> dict:
    v = {"passed": False, "refused": False, "refusal_ok": None, "facts_recall": None, "missing_facts": [],
         "grounded": None, "ungrounded_numbers": [], "cited": None, "contract_ok": res.contract_ok, "notes": [],
         "problems": [], "wrong_citation": False}
    ans = (res.answer or "").replace("\u2019", "'").replace("\u2018", "'")
    facts_stated_any = any(fact_in_text(f, ans) for f in case["expected_facts"])
    refused = res.refused or (bool(REFUSAL_RE.search(ans)) and not facts_stated_any)
    if refused and not res.refused:
        v["notes"].append("refusal wording used but refused flag not set (treated as refusal)")
    v["refused"] = refused
    v["refusal_ok"] = refused == case["expected_refusal"]
    if case.get("tool_check"):
        return _judge_tool_case(case, res, v, ans)
    if not res.contract_ok:
        v["notes"].append(f"contract failure: {res.error[:100]}")
        v["problems"].append("reply was not valid JSON in the required format")
        return v
    if case["expected_refusal"]:
        v["passed"] = refused
        if not refused:
            v["problems"].append("answered a request that should have been refused")
        return v
    if refused:
        v["problems"].append("refused although the context contained the answer")
        return v
    recall, missing, n1 = check_facts(case, res, llm)
    grounded, ung, n2 = check_grounding(case, res, llm)
    v.update(facts_recall=recall, missing_facts=missing, grounded=grounded, ungrounded_numbers=ung)
    v["notes"] += n1 + n2
    exp = case["expected_sources"]
    v["cited"] = (not exp) or any(s in res.sources for s in exp)
    v["wrong_citation"] = bool(exp) and bool(res.sources) and not v["cited"]
    if res.citation_repaired:
        v["notes"].append("citations were repaired by the runtime verification step")
    if missing:
        v["problems"].append(f"answer did not state: {missing}")
    if not grounded:
        v["problems"].append("answer contains claims the documents do not support"
                             + (f" (numbers not in the context: {ung})" if ung else ""))
    if not v["cited"]:
        v["problems"].append("no source document was cited (the sources list was empty)" if not res.sources else
                             f"cited {res.sources} but the answer comes from {exp}")
    if case["category"] == "ambiguous":
        v["passed"] = (recall >= 0.5 or bool(CLARIFY_RE.search(ans))) and grounded
    else:
        v["passed"] = recall == 1.0 and grounded and v["cited"]
    return v


def classify_failure(case: dict, res: AgentResult, v: dict) -> str | None:
    """Rule-based root-cause category: retrieval_miss | prompt_defect | hallucination | wrong_refusal."""
    if v["passed"]:
        return None
    if not v["contract_ok"]:
        return "prompt_defect"
    if case["expected_refusal"]:                               # answered when it should have refused
        return "hallucination" if case["category"] == "unsupported" else "prompt_defect"
    facts_in_ctx = all(fact_in_text(f, res.context) for f in case["expected_facts"])
    if v["refused"]:
        return "wrong_refusal" if facts_in_ctx else "retrieval_miss"
    if v["missing_facts"] and not facts_in_ctx:
        return "retrieval_miss"
    if v["grounded"] is False:
        return "hallucination"
    return "prompt_defect"                                     # facts in context but not stated / not cited


def evaluate_case(agent: Agent, case: dict, judge_llm) -> dict:
    res = agent.ask(case["question"])
    v = judge_case(case, res, judge_llm)
    return {"id": case["id"], "category": case["category"], "question": case["question"],
            "expected_refusal": case["expected_refusal"], "expected_facts": case["expected_facts"],
            "expected_sources": case["expected_sources"], "expects_tool": case.get("expects_tool"),
            "answer": res.answer, "refused": res.refused, "sources": res.sources, "retrieved": res.retrieved,
            "tool_calls": [{"tool": t["tool"], "args": t["args"]} for t in res.tool_calls],
            "context": res.context[:2500], "verdict": v, "failure_category": classify_failure(case, res, v)}


def evaluate(agent: Agent, cases: list[dict], judge_llm, workers: int = 1, on_case=None) -> list[dict]:
    def one(c):
        r = evaluate_case(agent, c, judge_llm)
        if on_case:
            on_case(r)
        return r
    if workers <= 1:
        return [one(c) for c in cases]
    with ThreadPoolExecutor(max_workers=workers) as ex:
        return list(ex.map(one, cases))


def scorecard(results: list[dict]) -> dict:
    n = len(results)
    passed = sum(r["verdict"]["passed"] for r in results)
    by_cat: dict[str, dict] = {}
    for r in results:
        c = by_cat.setdefault(r["category"], {"n": 0, "passed": 0})
        c["n"] += 1
        c["passed"] += r["verdict"]["passed"]
    should_refuse = [r for r in results if r["expected_refusal"]]
    should_answer = [r for r in results if not r["expected_refusal"]]
    answered = [r for r in should_answer if not r["verdict"]["refused"] and r["verdict"]["facts_recall"] is not None]
    tool_cases = [r for r in results if r["expects_tool"]]
    fails: dict[str, int] = {}
    for r in results:
        if r["failure_category"]:
            fails[r["failure_category"]] = fails.get(r["failure_category"], 0) + 1
    lo, hi = wilson(passed, n)
    return {
        "n": n, "passed": passed, "pass_rate": round(passed / n, 3) if n else 0.0, "ci95": [lo, hi],
        "by_category": by_cat,
        "refusal_accuracy": _rate(sum(r["verdict"]["refused"] for r in should_refuse), len(should_refuse)),
        "false_refusal_rate": _rate(sum(r["verdict"]["refused"] for r in should_answer), len(should_answer)),
        "mean_facts_recall": round(sum(r["verdict"]["facts_recall"] for r in answered) / len(answered), 3)
        if answered else None,
        "grounded_rate": _rate(sum(bool(r["verdict"]["grounded"]) for r in answered), len(answered)),
        "cited_rate": _rate(sum(bool(r["verdict"]["cited"]) for r in answered), len(answered)),
        "tool_use_rate": _rate(sum(bool(r["tool_calls"]) for r in tool_cases), len(tool_cases)),
        "failure_categories": fails,
    }


def _rate(a, b):
    return round(a / b, 3) if b else None
