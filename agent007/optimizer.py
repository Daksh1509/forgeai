"""Requirement 6 - critic/optimizer loop (max 3 iterations).

run evals -> classify every failure -> apply a TARGETED fix -> re-run -> keep the change only if it helps.
Fix operators:
  retrieval_miss -> change ONE retrieval knob chosen by diagnosis (top_k / chunk size / query rewrite)
  wrong_refusal / hallucination / prompt_defect -> the critic LLM rewrites ONE prompt section
Every iteration is logged: what changed, why, which failures it targeted, score before/after,
what got fixed, what regressed, and whether the change was kept."""
from __future__ import annotations

import copy
import json
import re
from pathlib import Path

from . import definition, prompts
from .agent import Agent
from .docs import Document, chunk_documents
from .judge import evaluate, scorecard
from .llm import METER, LLMError
from .retrieval import Retriever
from .textmatch import contains_verbatim, fact_in_text, norm, words_in

MEANING = {
    "hallucination": "the assistant stated things the documents do not support, or answered a question the documents cannot answer",
    "wrong_refusal": "the assistant refused although the needed facts were in the context it was given",
    "prompt_defect": "the assistant had the right context but did not state the facts, did not cite sources, answered something it should refuse, or broke the reply format",
}
ALLOWED = {"hallucination": ["grounding", "scope"], "wrong_refusal": ["refusal", "scope"],
           "prompt_defect": ["grounding", "tone", "scope", "role"]}


# ---------------------------------------------------------------- retrieval fix
def retrieval_fix(defn: dict, docs: list[Document], fails: list[dict], tried: set) -> dict | None:
    r = defn["retrieval"]
    chunks = chunk_documents(docs, int(r["chunk_size"]), int(r["overlap"]))
    ret = Retriever(chunks)
    needed, split, unreachable = [], 0, 0
    for f in fails:
        ranking = [c.id for c, _ in ret.search(f["question"], 60)]
        for fact in f["expected_facts"]:
            holders = [c.id for c in chunks if fact_in_text(fact, c.text)]
            if not holders:
                split += 1                                   # fact lives across a chunk boundary
                continue
            pos = [ranking.index(h) + 1 for h in holders if h in ranking]
            if pos:
                needed.append(min(pos))
            else:
                unreachable += 1                             # lexically unreachable from the question
    ids = [f["id"] for f in fails]
    top_k = int(r["top_k"])
    cand = []
    if needed and max(needed) > top_k:
        k = min(max(needed), 12)
        cand.append(("retrieval.top_k", top_k, max(k, top_k + 1), f"top_k={max(k, top_k + 1)}",
                     f"the needed passage ranked up to #{max(needed)} but only the top {top_k} are shown to the model"))
    if split:
        cs = min(int(int(r["chunk_size"]) * 1.6), 400)
        cand.append(("retrieval.chunk_size", int(r["chunk_size"]), cs, f"chunk_size={cs}",
                     f"{split} expected fact(s) are split across chunk boundaries; larger chunks keep them together"))
    if (unreachable or not cand) and not r.get("query_rewrite"):
        cand.append(("retrieval.query_rewrite", False, True, "query_rewrite",
                     "the question wording does not match the document wording (lexical gap); rewrite queries into keywords"))
    if not cand:
        cand.append(("retrieval.top_k", top_k, min(top_k + 2, 12), f"top_k={min(top_k + 2, 12)}",
                     "no specific cause found; widening the evidence window"))
    for target, before, after, key, why in cand:
        if key not in tried and before != after:
            tried.add(key)
            return {"type": "retrieval", "target": target, "before": before, "after": after, "why": why,
                    "addresses": ids}
    return None


# --------------------------------------------------------------------- prompt fix
def _ngrams(text: str, n: int) -> set:
    w = norm(text).split()
    return {" ".join(w[i:i + n]) for i in range(max(0, len(w) - n + 1))}


def leaks_test_data(new_text: str, fails: list[dict]) -> str | None:
    nt = norm(new_text)
    for f in fails:
        if _ngrams(f["question"], 5) & _ngrams(new_text, 5):
            return "copies wording from a failing test question"
        for fact in f["expected_facts"]:
            if len(fact.split()) >= 2 and contains_verbatim(fact, nt):
                return f"embeds expected answer '{fact}' (memorising the test)"
    return None


GENERIC_VOCAB = set("answer answers question questions context document documents source sources cite citing "
                    "quote exact numbers refuse refusal information provided assistant policy policies employee "
                    "employees without instead unless request requests include including relevant response "
                    "responses specific details clearly always never state states statement".split())


def imported_vocab(new_text: str, old_text: str, req_text: str, fails: list[dict]) -> list[str]:
    """Rare words (>=6 letters) that the patch copied from a failing test question and that were not already in
    the section or the requirements. A patch that imports them is memorising the test, not fixing a behaviour."""
    new = {w for w in words_in(new_text) if len(w) >= 6} - GENERIC_VOCAB
    known = set(words_in(old_text)) | set(words_in(req_text))
    qwords = {w for f in fails for w in words_in(f["question"]) if len(w) >= 6}
    return sorted((new - known) & qwords)


def prompt_fix(defn: dict, req: dict, category: str, fails: list[dict], all_fails: list[dict], llm,
               patched: set, rejected: list[dict]) -> dict | None:
    allowed = [s for s in ALLOWED[category] if s not in patched]
    if not allowed:
        return None
    secs = defn["prompt_sections"]
    sections_txt = "\n".join(f"[{s}]\n{secs[s]}" for s in allowed)
    ex = []
    for f in fails[:4]:
        v = f["verdict"]
        ex.append(f"Q: {f['question']}\nShould: {'REFUSE' if f['expected_refusal'] else 'state ' + str(f['expected_facts'])}\n"
                  f"Assistant {'refused' if v['refused'] else 'answered'}: {f['answer'][:250]}\n"
                  f"Problems found by the checker: {'; '.join(v.get('problems') or []) or 'none recorded'}")
    prev = ""
    mine = [c for c in rejected if c["type"] == "prompt" and c.get("category") == category]
    if mine:
        prev = ("A previous attempt for this failure type did NOT improve the score (it edited '" + mine[-1]["target"]
                + "'). Take a different approach or edit a different section.\n\n")
    refuse_topics = req["must_refuse_topics"]

    def v(o):
        s, t = o.get("section"), str(o.get("new_text", "")).strip()
        if s not in allowed:
            return f"section must be one of {allowed}"
        if not 20 <= len(t) <= 900:
            return "new_text must be 20-900 characters"
        leak = leaks_test_data(t, all_fails)
        if leak:
            return f"new_text {leak}; write a general rule instead"
        imp = imported_vocab(t, secs.get(s, ""), json.dumps(req, ensure_ascii=False), all_fails)
        if imp:
            return f"new_text imports test-specific words {imp}; state a general behaviour instead"
        if s == "refusal":
            for topic in refuse_topics:
                sig = [w for w in topic.lower().replace("(", " ").replace(")", " ").split() if len(w) > 4][:3]
                if sig and not any(w in t.lower() for w in sig):
                    return f"must keep refusing: {topic}"
        if s == "grounding" and "context" not in t.lower():
            return "grounding must still say to answer only from the CONTEXT"
        return None

    p = prompts.load("critic_patch", category=category, meaning=MEANING[category], sections=sections_txt,
                     examples="\n\n".join(ex), previous=prev)
    try:
        o = llm.chat_json([{"role": "user", "content": p}], required=["section", "new_text"], validator=v, retries=2)
    except LLMError:
        return None
    s = o["section"]
    return {"type": "prompt", "category": category, "target": f"prompt_sections.{s}", "section": s,
            "before": secs[s], "after": str(o["new_text"]).strip(), "why": str(o.get("rationale", ""))[:300],
            "addresses": [f["id"] for f in fails]}


def citation_fix(defn: dict, fails: list[dict]) -> tuple[dict | None, list[dict]]:
    """Cases whose ONLY defect is citing the wrong document cannot be fixed by prompt wording on a small model.
    The targeted fix is a runtime safeguard that verifies citations against the retrieved passages."""
    if defn.get("runtime", {}).get("verify_citations"):
        return None, []
    only = [f for f in fails if f["verdict"].get("wrong_citation") and f["verdict"]["facts_recall"] == 1.0
            and f["verdict"]["grounded"]]
    if not only:
        return None, []
    return {"type": "runtime", "target": "runtime.verify_citations", "before": False, "after": True,
            "why": f"{len(only)} case(s) were answered correctly but cited the wrong document; the model cannot be "
                   "trusted to attribute sources, so the runtime now verifies citations against the retrieved passages",
            "addresses": [f["id"] for f in only]}, only


def propose(defn, req, docs, fails, llm, tried, rejected):
    new, changes = copy.deepcopy(defn), []
    cite, cite_cases = citation_fix(defn, fails)
    if cite:
        new.setdefault("runtime", {})["verify_citations"] = True
        changes.append(cite)
        skip = {f["id"] for f in cite_cases}
        fails = [f for f in fails if f["id"] not in skip]      # the critic only sees what prompts can fix
    by_cat: dict[str, list[dict]] = {}
    for f in fails:
        by_cat.setdefault(f["failure_category"], []).append(f)
    if "retrieval_miss" in by_cat:
        c = retrieval_fix(defn, docs, by_cat["retrieval_miss"], tried)
        if c:
            key = c["target"].split(".")[1]
            new["retrieval"][key] = c["after"]
            if key == "chunk_size":
                new["retrieval"]["overlap"] = min(int(new["retrieval"]["overlap"]) + 10, 80)
            changes.append(c)
    patched: set = set()
    for cat in ("wrong_refusal", "hallucination", "prompt_defect"):
        if cat in by_cat:
            c = prompt_fix(new, req, cat, by_cat[cat], fails, llm, patched, rejected)
            if c:
                new["prompt_sections"][c["section"]] = c["after"]
                patched.add(c["section"])
                changes.append(c)
    return new, changes


# ------------------------------------------------------------------------- the loop
def _write(path: Path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf-8")


def optimize(defn, req, docs, cases, agent_llm, factory_llm, judge_llm, out_dir, max_iters=3, workers=1,
             token_budget=None, progress=print):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    def run(d, label):
        agent = Agent(d, docs, llm=agent_llm)
        results = evaluate(agent, cases, judge_llm, workers)
        sc = scorecard(results)
        progress(f"  {label}: {sc['passed']}/{sc['n']} pass ({sc['pass_rate']:.0%}) | failures {sc['failure_categories']}")
        return results, sc

    definition.save(defn, out / "agent.v0.yaml")
    progress("[optimizer] baseline evaluation")
    cur_results, cur_score = run(defn, "baseline")
    _write(out / "iteration_00_baseline.json", {"iteration": 0, "score": cur_score, "results": cur_results,
                                               "usage": METER.snapshot()})
    history = [{"iteration": 0, "label": "baseline", "score": _slim(cur_score), "changes": [], "accepted": True}]
    current, tried, rejected, no_gain, stop = defn, set(), [], 0, f"reached max {max_iters} iterations"
    for i in range(1, max_iters + 1):
        fails = [r for r in cur_results if not r["verdict"]["passed"]]
        if not fails:
            stop = "all eval cases pass"
            break
        if token_budget and METER.total_tokens > token_budget:
            stop = f"token budget {token_budget} exhausted"
            break
        progress(f"[optimizer] iteration {i}: {len(fails)} failing cases -> proposing targeted fixes")
        new, changes = propose(current, req, docs, fails, factory_llm, tried, rejected)
        if not changes:
            stop = "no applicable fix for the remaining failures"
            break
        for c in changes:
            progress(f"  change: {c['target']} ({c['type']}) - {c['why'][:90]}")
        definition.save(new, out / f"agent.v{i}.yaml")
        new_results, new_score = run(new, f"iteration {i}")
        before = {r["id"]: r["verdict"]["passed"] for r in cur_results}
        after = {r["id"]: r["verdict"]["passed"] for r in new_results}
        fixed = [k for k in after if after[k] and not before.get(k)]
        regressed = [k for k in after if before.get(k) and not after[k]]
        accepted = new_score["passed"] > cur_score["passed"]
        entry = {"iteration": i, "label": f"iteration {i}", "changes": changes,
                 "score_before": _slim(cur_score), "score_after": _slim(new_score), "accepted": accepted,
                 "fixed": fixed, "regressed": regressed,
                 "decision": ("kept: score improved" if accepted else
                              "REVERTED: score did not improve" + (f" ({len(regressed)} regressions)" if regressed else "")),
                 "usage": METER.snapshot()}
        history.append(entry)
        _write(out / f"iteration_{i:02d}.json", {**entry, "results": new_results})
        progress(f"  -> {entry['decision']}")
        if accepted:
            current, cur_results, cur_score, no_gain = new, new_results, new_score, 0
        else:
            rejected += changes
            no_gain += 1
            if no_gain >= 2:
                stop = "stopped early: two consecutive iterations without improvement"
                break
    _write(out / "iterations.json", {"stop_reason": stop, "history": history})
    return {"final_defn": current, "history": history, "baseline": history[0]["score"], "final_score": cur_score,
            "final_results": cur_results, "stop_reason": stop}


def _slim(sc):
    return {k: sc[k] for k in ("n", "passed", "pass_rate", "ci95", "refusal_accuracy", "false_refusal_rate",
                               "mean_facts_recall", "grounded_rate", "cited_rate", "failure_categories")}
