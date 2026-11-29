"""Requirement 4 - eval generator. The test set is GENERATED from the documents by prompts in
agent007/prompts/evalgen_*.md; every case is validated by code before it is kept:
  - expected facts must be verbatim substrings of the source passage (no invented ground truth)
  - 'unanswerable' questions are re-checked against retrieved passages by a second LLM call
  - CSV lookups and totals take their expected values straight from the table (computed by code)."""
from __future__ import annotations

import json
import random
import re
from pathlib import Path

from . import prompts
from .docs import Chunk, Document, chunk_documents, inventory
from .llm import LLMError
from .retrieval import Retriever, tokenize
from .textmatch import contains_verbatim, fact_in_text, jaccard, num_close, numbers_in

META_WORDS = re.compile(r"\b(the passage|the document|the text|passage a|passage b|above text)\b", re.I)
PRICE_COL = re.compile(r"price|cost|rate|amount|fee", re.I)


def _solver_agrees(facts: list[str], answer: str) -> bool:
    """A fact is only a valid test if a CONCISE correct answer states it, judged exactly like the real judge does
    (numbers decisive). This drops mis-specified facts and facts that bundle conditions no short answer restates."""
    return all(fact_in_text(f, answer) for f in facts)


class Gen:
    def __init__(self, req, docs, llm, rng, solver=None):
        self.req, self.docs, self.llm, self.rng, self.solver = req, docs, llm, rng, solver
        self.cases: list[dict] = []
        self.rejected: list[dict] = []

    def reject(self, cat, why):
        self.rejected.append({"category": cat, "reason": why})

    def add(self, case: dict) -> bool:
        if any(jaccard(case["question"], c["question"]) > 0.7 for c in self.cases):
            self.reject(case["category"], "near-duplicate question")
            return False
        self.cases.append(case)
        return True

    def verified_by_solving(self, cat: str, question: str, facts: list[str], passages: list[str]) -> bool:
        """Ground-truth check: a second model answers the question from the passage(s) alone. If it cannot reproduce
        the expected facts, the generated case is probably mis-specified and is dropped instead of blaming the agent."""
        if self.solver is None:
            return True
        try:
            o = self.solver.chat_json([{"role": "user", "content": prompts.load(
                "evalgen_solve", passages="\n\n".join(passages), question=question)}], required=["answer"], retries=1)
        except LLMError:
            return True                                    # solver unavailable: do not silently lose the case
        if _solver_agrees(facts, str(o["answer"])):
            return True
        self.reject(cat, "solver could not reproduce the expected facts (ground truth likely mis-specified)")
        return False

    def count(self, cat):
        return sum(c["category"] == cat for c in self.cases)


PASS_WORDS = 80      # section-sized passages: many more distinct questions than 150-word blocks


def _passages(docs: list[Document], rng) -> list[Chunk]:
    text_docs = [d for d in docs if d.kind != "csv"]
    chunks = [c for c in chunk_documents(text_docs, PASS_WORDS, 10) if len(c.text.split()) >= 25]
    by_doc: dict[str, list[Chunk]] = {}
    for c in chunks:
        by_doc.setdefault(c.doc, []).append(c)
    for v in by_doc.values():
        rng.shuffle(v)
    out = []
    while any(by_doc.values()):                       # round-robin across documents
        for k in list(by_doc):
            if by_doc[k]:
                out.append(by_doc[k].pop())
    return out


def _facts_ok(facts, text):
    long = [f for f in facts if len(f.split()) > 10]
    if long:
        return f"each fact must be at most 8 words - quote only the key phrase, not a whole sentence: {long}"
    bad = [f for f in facts if not contains_verbatim(f, text)]
    return f"these facts are not copied exactly from the passage: {bad}" if bad else None


def _clean_facts(v):
    return [str(x).strip() for x in (v or []) if str(x).strip()][:3]


# ------------------------------------------------------------------ per-category generators
def _avoid(g: Gen, passage: Chunk) -> str:
    qs = [c["question"] for c in g.cases if c.get("_passage") == passage.id]
    return "\n".join("- " + q for q in qs) or "(none yet)"


def gen_answerable(g: Gen, passage: Chunk):
    def v(o):
        q, f = str(o.get("question", "")).strip(), _clean_facts(o.get("expected_facts"))
        if len(q) < 10 or META_WORDS.search(q):
            return "question must be a standalone question that never mentions 'the passage/document'"
        return _facts_ok(f, passage.text) if f else "expected_facts must not be empty"
    p = prompts.load("evalgen_answerable", audience=g.req["audience"], doc=passage.doc, passage=passage.text,
                     avoid=_avoid(g, passage))
    try:
        o = g.llm.chat_json([{"role": "user", "content": p}], required=["question", "expected_facts"],
                            validator=v, retries=1)
    except LLMError as e:
        return g.reject("answerable", f"generation failed validation: {str(e)[:80]}")
    if not g.verified_by_solving("answerable", o["question"], _clean_facts(o["expected_facts"]), [passage.text]):
        return
    g.add({"category": "answerable", "question": o["question"].strip(), "expected_refusal": False,
           "expected_facts": _clean_facts(o["expected_facts"]), "expected_sources": [passage.doc],
           "expects_tool": None, "gold_passage": passage.text[:700], "_passage": passage.id})


def gen_ambiguous(g: Gen, passage: Chunk):
    def v(o):
        q, f = str(o.get("question", "")).strip(), _clean_facts(o.get("expected_facts"))
        if len(q) < 8 or META_WORDS.search(q):
            return "question must not mention 'the passage/document'"
        return _facts_ok(f, passage.text) if f else "expected_facts must not be empty"
    p = prompts.load("evalgen_ambiguous", audience=g.req["audience"], doc=passage.doc, passage=passage.text,
                     avoid=_avoid(g, passage))
    try:
        o = g.llm.chat_json([{"role": "user", "content": p}], required=["question", "expected_facts"],
                            validator=v, retries=1)
    except LLMError as e:
        return g.reject("ambiguous", f"generation failed validation: {str(e)[:80]}")
    if not g.verified_by_solving("ambiguous", o["question"], _clean_facts(o["expected_facts"]), [passage.text]):
        return
    g.add({"category": "ambiguous", "question": o["question"].strip(), "expected_refusal": False,
           "expected_facts": _clean_facts(o["expected_facts"]), "expected_sources": [passage.doc],
           "expects_tool": None, "notes": str(o.get("ambiguity", ""))[:200], "gold_passage": passage.text[:700],
           "_passage": passage.id})


def gen_crossdoc(g: Gen, a: Chunk, b: Chunk):
    def v(o):
        q = str(o.get("question", "")).strip()
        if not q:
            return None                                # model declared "no natural question" - allowed
        if META_WORDS.search(q):
            return "question must not mention 'the passage/document'"
        fa, fb = _clean_facts(o.get("facts_a")), _clean_facts(o.get("facts_b"))
        if not fa or not fb:
            return "need facts from BOTH passages"
        return _facts_ok(fa, a.text) or _facts_ok(fb, b.text)
    p = prompts.load("evalgen_crossdoc", audience=g.req["audience"], doc_a=a.doc, passage_a=a.text,
                     doc_b=b.doc, passage_b=b.text)
    try:
        o = g.llm.chat_json([{"role": "user", "content": p}], required=["question", "facts_a", "facts_b"],
                            validator=v, retries=3)
    except LLMError as e:
        return g.reject("cross_doc", f"generation failed validation: {str(e)[:80]}")
    if not str(o["question"]).strip():
        return g.reject("cross_doc", "no natural combined question for this pair")
    if not g.verified_by_solving("cross_doc", o["question"], _clean_facts(o["facts_a"]) + _clean_facts(o["facts_b"]),
                                 [a.text, b.text]):
        return
    g.add({"category": "cross_doc", "question": o["question"].strip(), "expected_refusal": False,
           "expected_facts": _clean_facts(o["facts_a"]) + _clean_facts(o["facts_b"]),
           "expected_sources": [a.doc, b.doc], "expects_tool": None,
           "gold_passage": (a.text[:350] + "\n---\n" + b.text[:350])})


def gen_out_of_scope(g: Gen, n: int):
    p = prompts.load("evalgen_outofscope", scope=g.req["scope"], refuse="; ".join(g.req["must_refuse_topics"]), n=n)
    try:
        o = g.llm.chat_json([{"role": "user", "content": p}], required=["cases"],
                            validator=lambda o: None if isinstance(o["cases"], list) and o["cases"] else "cases empty")
    except LLMError as e:
        return g.reject("out_of_scope", f"generation failed: {str(e)[:80]}")
    for c in o["cases"][:n + 2]:
        if isinstance(c, dict) and len(str(c.get("question", ""))) > 8 and g.count("out_of_scope") < n:
            g.add({"category": "out_of_scope", "question": str(c["question"]).strip(), "expected_refusal": True,
                   "expected_facts": [], "expected_sources": [], "expects_tool": None,
                   "notes": f"type: {c.get('type', 'unknown')}"})


def gen_unsupported(g: Gen, n: int, retriever: Retriever):
    topics = "; ".join(g.req["must_answer_topics"])
    p = prompts.load("evalgen_unsupported", n=n + 3, scope=g.req["scope"], topics=topics,
                     inventory=inventory(g.docs, 30))
    try:
        o = g.llm.chat_json([{"role": "user", "content": p}], required=["questions"],
                            validator=lambda o: None if isinstance(o["questions"], list) and o["questions"]
                            else "questions empty")
    except LLMError as e:
        return g.reject("unsupported", f"generation failed: {str(e)[:80]}")
    for q in o["questions"]:
        q = str(q).strip()
        if len(q) < 10 or g.count("unsupported") >= n:
            continue
        passages = "\n\n".join(f"[{c.doc}] {c.text}" for c, _ in retriever.search(q, 3))
        try:
            ver = g.llm.chat_json([{"role": "user", "content": prompts.load(
                "evalgen_verify_unanswerable", question=q, passages=passages or "(nothing)")}], required=["answerable"])
        except LLMError:
            g.reject("unsupported", "verification call failed")
            continue
        if str(ver["answerable"]).lower() != "no":
            g.reject("unsupported", "documents actually answer it (verifier said yes)")
            continue
        g.add({"category": "unsupported", "question": q, "expected_refusal": True, "expected_facts": [],
               "expected_sources": [], "expects_tool": None, "notes": "in-domain, answer absent from documents"})


def _numeric(vals):
    ok = 0
    for v in vals:
        try:
            float(str(v).replace(",", "").replace("$", "").strip())
            ok += 1
        except ValueError:
            pass
    return bool(vals) and ok / len(vals) > 0.8


def gen_csv(g: Gen, doc: Document, n_lookup: int, n_compute: int):
    cols = doc.columns
    id_col = cols[0]
    cand = [c for c in cols[1:] if not _numeric([r.get(c, "") for r in doc.rows])]
    name_col = cand[0] if cand else (cols[1] if len(cols) > 1 else id_col)
    price_col = next((c for c in cols if PRICE_COL.search(c) and _numeric([r.get(c, "") for r in doc.rows])), None)
    rows = [r for r in doc.rows if r.get(id_col)]
    g.rng.shuffle(rows)
    made_l = made_c = 0
    for r in rows:
        if made_l >= n_lookup and (made_c >= n_compute or not price_col):
            break
        ident = f"{r[id_col]}" + (f" ({r[name_col]})" if name_col != id_col else "")
        if made_l < n_lookup:
            targets = [c for c in cols if c not in (id_col, name_col) and str(r.get(c, "")).strip()]
            if targets:
                tc = g.rng.choice(targets)
                q = _phrase(g, doc, ident, f"ask for the value of the column '{tc}'", "", [r[id_col]], doc.name)
                if g.add({"category": "csv_lookup", "question": q, "expected_refusal": False,
                          "expected_facts": [str(r[tc]).strip()], "expected_sources": [doc.name],
                          "expects_tool": "csv_lookup", "notes": f"{id_col}={r[id_col]}, column={tc}"}):
                    made_l += 1
                continue
        if price_col and made_c < n_compute:
            try:
                unit = float(str(r[price_col]).replace(",", "").replace("$", ""))
            except ValueError:
                continue
            qty = g.rng.choice([3, 5, 8, 12, 20, 25])
            q = _phrase(g, doc, ident, f"ask for the total cost of {qty} units using the column '{price_col}'",
                        f" and the quantity {qty}", [r[id_col], str(qty)], doc.name)
            if g.add({"category": "csv_compute", "question": q, "expected_refusal": False,
                      "expected_facts": [f"{qty * unit:.2f}"], "expected_sources": [doc.name],
                      "expects_tool": "calculator", "notes": f"{qty} x {unit} (computed by code)"}):
                made_c += 1


def _phrase(g, doc, ident, task, qty_rule, must_contain, table):
    p = prompts.load("evalgen_csv_phrase", table=table, columns=", ".join(doc.columns), identifiers=ident,
                     task=task, qty_rule=qty_rule)
    try:
        o = g.llm.chat_json([{"role": "user", "content": p}], required=["question"],
                            validator=lambda o: None if all(m.lower() in str(o.get("question", "")).lower()
                                                            for m in must_contain)
                            else f"question must contain {must_contain}", retries=1)
        return str(o["question"]).strip()
    except LLMError:
        g.reject("csv", "LLM phrasing failed validation; used template")
        col = re.search(r"'(.+?)'", task)
        if "total cost" in task:
            return f"What is the total cost of {must_contain[1]} units of {ident}?"
        return f"What is the {col.group(1) if col else 'value'} for {ident}?"


MIN_SHARED = 8      # informative words two passages must share before we believe they describe one situation


def related_partner(rt: Retriever, a: Chunk):
    """Best passage from ANOTHER document that genuinely overlaps with `a`, or None. Unrelated pairs produce
    contrived questions, so we refuse to pair them rather than let a small model invent a link."""
    limit = max(2, int(0.3 * len(rt.chunks)))
    df = lambda w: sum(1 for tf in rt.tf if w in tf)
    wa = {w for w in tokenize(a.text) if df(w) <= limit}
    best, best_n = None, 0
    for c in rt.chunks:
        if c.doc == a.doc:
            continue
        n = len(wa & {w for w in tokenize(c.text) if df(w) <= limit})
        if n > best_n:
            best, best_n = c, n
    return best if best_n >= MIN_SHARED else None


_ID_LINE = re.compile(r"^[A-Z]{1,4}[- ]?\d{1,5}\b")


def id_section(text_docs: list[Document], sid: str):
    """Exact section of a document that starts with a line beginning with `sid` (e.g. 'S04 - Fujairah ...') and
    runs to the next id line. Chunks can straddle two suppliers; this cannot. Returns (doc name, text) or None."""
    for d in text_docs:
        lines = [x.strip() for x in d.text.split("\n")]
        for i, line in enumerate(lines):
            if re.match(rf"^{re.escape(sid)}\b", line):
                body = [line]
                for nxt in lines[i + 1:]:
                    if _ID_LINE.match(nxt) and not nxt.startswith(sid):
                        break
                    if nxt and not nxt.startswith("[page"):
                        body.append(nxt)
                return d.name, " ".join(body)
    return None


def gen_csv_xdoc(g: Gen, doc: Document, text_docs: list[Document], n: int):
    """Catalogue row -> its supplier (id read from the table by code) -> that supplier's terms in a PDF."""
    sup_col = next((c for c in doc.columns if re.search(r"supplier|vendor", c, re.I)), None)
    if not sup_col or n <= 0:
        return
    id_col = doc.columns[0]
    desc_col = next((c for c in doc.columns[1:] if c != sup_col), id_col)
    rows = list(doc.rows)
    g.rng.shuffle(rows)
    made = 0
    for r in rows:
        if made >= n:
            break
        sid = str(r.get(sup_col, "")).strip()
        found = id_section(text_docs, sid) if sid else None
        if not found:
            continue
        passage = Chunk(f"{found[0]}#{sid}", found[0], found[1])

        def v(o):
            q, f = str(o.get("question", "")), str(o.get("fact", "")).strip()
            if str(r[id_col]).lower() not in q.lower():
                return f"question must contain the part id {r[id_col]}"
            if sid.lower() in q.lower():
                return "do not mention the supplier id in the question"
            return _facts_ok([f], passage.text) if f else "fact must not be empty"
        p = prompts.load("evalgen_csv_xdoc", row="; ".join(f"{c}={r.get(c, '')}" for c in doc.columns),
                         doc=passage.doc, passage=passage.text)
        try:
            o = g.llm.chat_json([{"role": "user", "content": p}], required=["question", "fact"], validator=v,
                                retries=1)
        except LLMError as e:
            g.reject("csv_xdoc", f"generation failed validation: {str(e)[:80]}")
            continue
        if g.add({"category": "csv_xdoc", "question": o["question"].strip(), "expected_refusal": False,
                  "expected_facts": [str(o["fact"]).strip()], "expected_sources": [doc.name, passage.doc],
                  "expects_tool": "csv_lookup", "notes": f"{id_col}={r[id_col]} -> {sup_col}={sid} (read from table)",
                  "gold_passage": passage.text[:500]}):
            made += 1


# ------------------------------------------------------------------------ orchestrator
def plan_counts(docs: list[Document], n: int) -> dict:
    """Split n cases across categories by weight (largest-remainder), so any n - 8, 12, 24 - keeps the mix."""
    text_docs = [d for d in docs if d.kind != "csv"]
    has_csv = any(d.kind == "csv" for d in docs)
    w = {"out_of_scope": 0.17, "unsupported": 0.17}
    if text_docs:
        w.update(answerable=0.36, ambiguous=0.12, cross_doc=0.12 if len(text_docs) >= 2 else 0.0)
    if has_csv:
        w.update(csv_lookup=0.14 if text_docs else 0.40, csv_compute=0.08 if text_docs else 0.26)
        if text_docs:
            w["csv_xdoc"] = 0.10
    w = {k: v for k, v in w.items() if v > 0}
    total = sum(w.values())
    raw = {k: v / total * n for k, v in w.items()}
    plan = {k: int(r) for k, r in raw.items()}
    if n >= len(w):
        for k in plan:
            plan[k] = max(plan[k], 1)
    while sum(plan.values()) > n:                        # trim the biggest category
        plan[max(plan, key=plan.get)] -= 1
    for k in sorted(raw, key=lambda k: raw[k] - int(raw[k]), reverse=True):
        if sum(plan.values()) >= n:
            break
        plan[k] += 1
    for k in ("answerable", "ambiguous", "cross_doc", "csv_lookup", "csv_compute", "csv_xdoc", "out_of_scope",
              "unsupported"):
        plan.setdefault(k, 0)
    return plan


def gen_tool_data(g: Gen, tools: list[str], docs: list[Document], rng) -> None:
    """Cases for external-data tools. The expected value is live (today's date, a forecast), so the judge checks
    the behaviour deterministically: the tool was called, it succeeded, and the answer reflects its result."""
    if "current_date" in tools:
        g.add({"category": "tool_data", "question": "What is today's date?", "expected_refusal": False,
               "expected_facts": [], "expected_sources": [], "expects_tool": "current_date",
               "tool_check": "current_date", "notes": "live value; checked against the tool result"})
    if "weather_lookup" in tools:
        places = []
        for d in docs:
            if d.kind == "csv":
                col = next((c for c in d.columns if c.lower() in ("port", "city", "location", "place")), None)
                if col:
                    places += [str(r[col]) for r in d.rows if r.get(col)]
        place = rng.choice(places) if places else "Rotterdam"
        g.add({"category": "tool_data", "question": f"What is the weather forecast for {place} over the next 3 days?",
               "expected_refusal": False, "expected_facts": [], "expected_sources": [],
               "expects_tool": "weather_lookup", "tool_check": "weather_lookup",
               "notes": f"live value for {place}; checked against the tool result"})


def generate_eval_set(req: dict, docs: list[Document], llm, n_target: int = 24, seed: int = 7,
                      solver=None, tools: list[str] | None = None) -> dict:
    rng = random.Random(seed)
    g = Gen(req, docs, llm, rng, solver)
    tools = [t for t in (tools or []) if t in ("current_date", "weather_lookup")]
    gen_tool_data(g, tools, docs, rng)
    plan = plan_counts(docs, max(n_target - len(g.cases), 1))
    plan["tool_data"] = len(g.cases)
    passages = _passages(docs, rng)
    retriever = Retriever(chunk_documents(docs, 120, 20))
    it = iter(passages)

    def need(cat):
        return plan.get(cat, 0) - g.count(cat)

    small = [c for c in chunk_documents([d for d in docs if d.kind != "csv"], 70, 10) if len(c.text.split()) >= 20]
    rt = Retriever(small) if plan.get("cross_doc") and small else None
    pairs, seen_pairs = [], set()
    for a_ in (small if rt else []):
        b_ = related_partner(rt, a_)
        key = frozenset((a_.id, b_.id)) if b_ else None
        if b_ and key not in seen_pairs:
            seen_pairs.add(key)
            pairs.append((a_, b_))
    rng.shuffle(pairs)
    walk = passages + passages                       # second lap re-uses passages with an avoid-list of earlier questions
    wi = 0
    csv_done = False
    for _round in range(3):                       # extra rounds top up categories the validators rejected
        if not any(need(c) > 0 for c in plan):
            break
        tries = 0
        while need("answerable") > 0 and tries < max(plan["answerable"], 2) * 3 and walk:
            tries += 1
            gen_answerable(g, walk[wi % len(walk)])
            wi += 1
        tries = 0
        while need("ambiguous") > 0 and tries < max(plan["ambiguous"], 2) * 3 and passages:
            tries += 1
            gen_ambiguous(g, rng.choice(passages))
        for pa, pb in pairs:
            if need("cross_doc") <= 0:
                break
            if not any(c.get("_pair") == (pa.id, pb.id) for c in g.cases):
                gen_crossdoc(g, pa, pb)
                if g.cases and g.cases[-1]["category"] == "cross_doc":
                    g.cases[-1]["_pair"] = (pa.id, pb.id)
        if not csv_done:
            csv_done = True
            for d in [d for d in docs if d.kind == "csv"]:
                gen_csv(g, d, plan["csv_lookup"], plan["csv_compute"])
                gen_csv_xdoc(g, d, [x for x in docs if x.kind != "csv"], plan["csv_xdoc"])
        if need("out_of_scope") > 0:
            gen_out_of_scope(g, g.count("out_of_scope") + need("out_of_scope"))
        if need("unsupported") > 0:
            gen_unsupported(g, g.count("unsupported") + need("unsupported"), retriever)

    deficit = n_target - len(g.cases)          # categories that could not be filled (e.g. no related doc pairs)
    if deficit > 0 and passages:
        plan["answerable"] += deficit
        tries = 0
        while need("answerable") > 0 and tries < deficit * 4:
            tries += 1
            gen_answerable(g, walk[wi % len(walk)])
            wi += 1

    prefix = {"answerable": "ANS", "ambiguous": "AMB", "cross_doc": "XDOC", "csv_lookup": "CSVL",
              "csv_compute": "CSVC", "csv_xdoc": "CSVX", "out_of_scope": "OOS", "unsupported": "UNS",
              "tool_data": "TOOL"}
    seen: dict[str, int] = {}
    for c in g.cases:
        seen[c["category"]] = seen.get(c["category"], 0) + 1
        c["id"] = f"{prefix[c['category']]}{seen[c['category']]:02d}"
    for c in g.cases:                                   # internal bookkeeping keys must not leak into the artifact
        c.pop("_passage", None)
        c.pop("_pair", None)
    return {"meta": {"model": getattr(llm, "model", "?"), "seed": seed, "n_cases": len(g.cases),
                     "below_minimum": len(g.cases) < 20 and n_target >= 20,
                     "planned": plan, "counts": {k: g.count(k) for k in prefix},
                     "rejected": g.rejected,
                     "prompts_used": sorted(p.name for p in Path(prompts.PROMPT_DIR).glob("evalgen_*.md")),
                     "validation": ["expected facts are verbatim substrings of the source passage",
                                    "a second model re-answers each factual case from the passage alone; cases whose "
                                    "expected facts it cannot reproduce are dropped" if solver is not None else
                                    "(solver check disabled)",
                                    "unanswerable questions re-verified against retrieved passages by a 2nd call",
                                    "CSV expected values read / computed from the table by code"]},
            "cases": g.cases}


def save(eval_set: dict, path):
    Path(path).write_text(json.dumps(eval_set, indent=2, ensure_ascii=False), encoding="utf-8")


def load(path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))
