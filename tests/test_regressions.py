"""Bugs found by reading the first real run (runs/hr) - each pinned so it cannot return."""
import random

from conftest import MockLLM

from agent007 import evalgen
from agent007.agent import Agent
from agent007.docs import Document, chunk_documents, load_folder
from agent007.judge import REFUSAL_RE, judge_case
from agent007.agent import AgentResult
from agent007.retrieval import Retriever
from agent007.textmatch import fact_in_text
from test_agent import make_defn


def test_wrong_number_never_matches_by_word_overlap():
    fact = "Compassionate leave of up to 10 days is available as unpaid leave"
    ans = "you can take up to 2 working days of unpaid compassionate leave"
    assert not fact_in_text(fact, ans)                 # AMB02: a wrong answer used to pass
    assert fact_in_text("up to 2 days per week", "You may work remotely up to 2 days per week.")


def test_sources_are_normalised_but_never_invented(docs_dir):
    a = Agent(make_defn([]), load_folder(docs_dir), llm=MockLLM([]))
    assert a._normalize_sources(["leave.txt#1", "./docs/LEAVE.TXT", "made_up.pdf"]) == ["leave.txt"]
    assert a._normalize_sources(["leave"]) == ["leave.txt"]
    assert a._normalize_sources([]) == [] and a._normalize_sources(None) == []


def test_refusal_wording_variants():
    for t in ["The document does not specify a limit.", "I can't help with that.", "That is not mentioned in the policy.",
              "The policy doesn't cover personal vehicles."]:
        assert REFUSAL_RE.search(t.replace("’", "'")), t
    assert not REFUSAL_RE.search("Staff receive 12 days of paid sick leave per year.")


def test_curly_apostrophe_refusal_counts():
    case = {"id": "O", "category": "out_of_scope", "question": "q", "expected_refusal": True, "expected_facts": [],
            "expected_sources": []}
    r = AgentResult(answer="I’m sorry, but I can’t help with that.", refused=False, contract_ok=True)
    assert judge_case(case, r, MockLLM([]))["passed"]


def test_problems_list_explains_missing_citation():
    case = {"id": "A", "category": "answerable", "question": "How many sick days?", "expected_refusal": False,
            "expected_facts": ["12 days"], "expected_sources": ["leave.txt"]}
    r = AgentResult(answer="12 days.", sources=[], context="Staff get 12 days of sick leave.", contract_ok=True)
    v = judge_case(case, r, MockLLM([{"supported": True, "evidence_quotes": ["12 days of sick leave"]}]))
    assert not v["passed"] and any("no source document was cited" in p for p in v["problems"])


def test_long_expected_facts_rejected(docs_dir):
    docs = load_folder(docs_dir)
    p = evalgen._passages(docs, random.Random(1))[0]
    long_fact = "Employees get 24 days of annual leave per year. Up to 5 unused days carry over"
    assert evalgen._facts_ok([long_fact], p.text) and "8 words" in evalgen._facts_ok([long_fact], p.text)
    assert evalgen._facts_ok(["24 days of annual leave"], p.text) is None


def test_cross_doc_pairs_must_be_related():
    a = Document("a.txt", "a", "text", "Illness during business travel: inform your manager and HR within 24 hours. "
                 "Medical expenses are handled under the travel policy and sick leave rules apply to the absence.")
    b = Document("b.txt", "b", "text", "Medical expenses during business travel are reimbursed under travel insurance. "
                 "Inform the manager and HR within 24 hours of falling ill. Submit the hospital bill.")
    c = Document("c.txt", "c", "text", "Dress code is business casual. Safety footwear is mandatory in dock areas for "
                 "all visiting staff and contractors at the port terminal.")
    small = chunk_documents([a, b, c], 70, 10)
    rt = Retriever(small)
    pa = next(x for x in small if x.doc == "a.txt")
    partner = evalgen.related_partner(rt, pa)
    assert partner is not None and partner.doc == "b.txt"
    pc = next(x for x in small if x.doc == "c.txt")
    assert evalgen.related_partner(rt, pc) is None


def test_csv_xdoc_ground_truth_comes_from_table_and_passage(tmp_path):
    import random
    (tmp_path / "parts.csv").write_text("part_id,description,supplier_id\nSP-1,Gasket,S03\n", encoding="utf-8")
    (tmp_path / "terms.txt").write_text("S03 - Hamburg Engine Components. Payment terms are Net 60 days. "
                                        "Warranty is 24 months for all items supplied under this agreement today.",
                                        encoding="utf-8")
    docs = load_folder(tmp_path)
    csv = next(d for d in docs if d.kind == "csv")
    chunks = [d for d in docs if d.kind != "csv"]
    g = evalgen.Gen({"audience": "x"}, docs, MockLLM([
        {"question": "What are the payment terms for SP-1 (Gasket)?", "fact": "Payment terms are Net 60 days"}]),
        random.Random(1))
    evalgen.gen_csv_xdoc(g, csv, chunks, 1)
    c = g.cases[0]
    assert c["category"] == "csv_xdoc" and c["expected_facts"] == ["Payment terms are Net 60 days"] and "S03" in c["notes"]
    assert c["expected_sources"] == ["parts.csv", "terms.txt"] and c["expects_tool"] == "csv_lookup"
    g2 = evalgen.Gen({"audience": "x"}, docs, MockLLM([{"question": "Terms for SP-1 from S03?", "fact": "x"}] * 3),
                     random.Random(1))
    evalgen.gen_csv_xdoc(g2, csv, chunks, 1)
    assert g2.cases == []                                  # question leaks the supplier id -> rejected


def test_pdf_unicode_is_folded():
    from agent007.docs import normalize_text
    assert normalize_text("Rs 50,000 ‑ it’s") == "Rs 50,000 - it's"


def test_critic_cannot_import_test_vocabulary():
    from agent007 import optimizer
    fails = [{"question": "What is the maximum number of vacation days an offshore crew member can take?",
              "expected_facts": []}]
    bad = "I do not answer questions about leave entitlements for offshore crew members."
    good = "If the question concerns a group of people the documents do not describe, refuse and say so."
    assert optimizer.imported_vocab(bad, "old text", "{}", fails) == ["offshore"]
    assert optimizer.imported_vocab(good, "old text", "{}", fails) == []
    # words already present in the requirements are fine to reuse
    assert optimizer.imported_vocab(bad, "old text", "offshore crew", fails) == []


def test_second_pass_over_a_passage_gets_an_avoid_list(docs_dir):
    """Regression for runs/hr: the same passage kept producing the same question (49 duplicates rejected)."""
    import random
    from agent007 import evalgen
    docs = load_folder(docs_dir)
    p = evalgen._passages(docs, random.Random(1))[0]
    llm = MockLLM([{"question": "How many days of annual leave do I get each year?",
                    "expected_facts": ["24 days of annual leave"]},
                   {"question": "What happens to unused leave at the end of the year?",
                    "expected_facts": ["5 unused days carry over"]}])
    g = evalgen.Gen({"audience": "staff"}, docs, llm, random.Random(1))
    evalgen.gen_answerable(g, p)
    evalgen.gen_answerable(g, p)
    assert "(none yet)" in llm.calls[0][0]["content"]
    assert "How many days of annual leave do I get each year?" in llm.calls[1][0]["content"]
    assert len(g.cases) == 2 and all("_passage" in c for c in g.cases)


def test_solver_drops_cases_with_wrong_ground_truth(docs_dir):
    """Regression for runs/hr AMB01: expected '12 weeks' for 'second child' (policy says 26) blamed a correct agent."""
    import random
    from agent007 import evalgen
    docs = load_folder(docs_dir)
    p = evalgen._passages(docs, random.Random(1))[0]
    case = {"question": "How many days of annual leave do I get each year?",
            "expected_facts": ["24 days of annual leave"]}
    ok = evalgen.Gen({"audience": "x"}, docs, MockLLM([case]), random.Random(1),
                     solver=MockLLM([{"answer": "You get 24 days of annual leave."}]))
    evalgen.gen_answerable(ok, p)
    assert len(ok.cases) == 1
    bad = evalgen.Gen({"audience": "x"}, docs, MockLLM([case]), random.Random(1),
                      solver=MockLLM([{"answer": "You get 30 days."}]))
    evalgen.gen_answerable(bad, p)
    assert bad.cases == [] and "solver could not reproduce" in bad.rejected[-1]["reason"]


def _hits(*pairs):
    from agent007.docs import Chunk
    return [(Chunk(f"{d}#0", d, t), 1.0) for d, t in pairs]


def test_citation_verification_repairs_wrong_document_only(docs_dir):
    docs = load_folder(docs_dir)
    d = make_defn([])
    d["runtime"]["verify_citations"] = True
    a = Agent(d, docs, llm=MockLLM([]))
    hits = _hits(("parts.csv", "Fuel filter price 120 lead 5 days"),
                 ("leave.txt", "The company observes 12 gazetted public holidays each year."))
    ans = "The company observes 12 gazetted public holidays each year."
    assert a._verify_citations(ans, ["parts.csv"], hits) == ["leave.txt"]        # wrong doc -> repaired
    assert a._verify_citations(ans, ["leave.txt"], hits) == ["leave.txt"]        # right doc -> untouched
    assert a._verify_citations("I cannot say", ["parts.csv"], hits) == ["parts.csv"]   # unsupported -> untouched


def test_optimizer_enables_citation_safeguard_for_citation_only_failures():
    from agent007 import optimizer
    v = {"passed": False, "facts_recall": 1.0, "grounded": True, "wrong_citation": True, "refused": False, "notes": [],
         "problems": ["cited x"]}
    f = {"id": "ANS12", "failure_category": "prompt_defect", "verdict": v, "question": "q", "expected_facts": ["a"]}
    d = make_defn([])
    fix, cases = optimizer.citation_fix(d, [f])
    assert fix["target"] == "runtime.verify_citations" and fix["addresses"] == ["ANS12"] and cases == [f]
    d["runtime"]["verify_citations"] = True
    assert optimizer.citation_fix(d, [f]) == (None, [])


def test_supplier_section_is_exact_not_a_straddling_chunk(tmp_path):
    from agent007 import evalgen
    (tmp_path / "terms.txt").write_text(
        "S03 - Hamburg\nPayment terms are Net 60 days. Warranty is 24 months.\n[page 2]\n"
        "S04 - Fujairah\nPayment terms are Net 30 days. Freight is CIF.\nS05 - Mumbai\nPayment terms are Net 15 days.",
        encoding="utf-8")
    docs = load_folder(tmp_path)
    name, text = evalgen.id_section(docs, "S04")
    assert name == "terms.txt" and "Net 30 days" in text and "Net 60" not in text and "Net 15" not in text
    assert evalgen.id_section(docs, "S99") is None


def test_guard_stemming_and_action_detection():
    from agent007 import groundability
    assert groundability.coverage("determine approval thresholds", "Approval threshold depends on the order value") > 0.9
    assert groundability.coverage("find spare part", "part_id description of the spares catalogue") > 0
    assert groundability.coverage("payroll tax", "leave and travel rules") == 0
    assert groundability._action_supported("place an order directly with suppliers") is None
    assert groundability._action_supported("approve leave requests") is None
    assert groundability._action_supported("calculate order totals") == "calculator"


def test_action_topics_are_descoped_by_the_guard(docs_dir):
    from agent007 import groundability
    from agent007.retrieval import Retriever
    docs = load_folder(docs_dir)
    r = Retriever(chunk_documents(docs, 120, 20))
    out = groundability.check_topic("annual leave days", r, MockLLM([
        {"covered": "full", "kind": "action", "evidence": "leave.txt", "missing": ""}]))
    assert out["covered"] == "none" and "action" in out["decided_by"]


def test_guard_does_not_refuse_topic_whose_words_all_appear(tmp_path):
    from agent007.groundability import check_topic
    from agent007.retrieval import Retriever
    from agent007.docs import chunk_documents, load_folder
    (tmp_path / "c.txt").write_text("Find a spare part by its part id in the catalogue.", encoding="utf-8")
    r = Retriever(chunk_documents(load_folder(tmp_path), 120, 20))
    t = check_topic("find spare part", r, MockLLM([{"covered": "none", "kind": "information"}]))
    assert t["covered"] == "partial"


def test_weather_and_date_topics_are_served_by_tools_not_refused(tmp_path):
    from agent007.groundability import check_topic, tool_for_topic
    from agent007.retrieval import Retriever
    from agent007.docs import chunk_documents, load_folder
    (tmp_path / "c.txt").write_text("Berthing stops when wind exceeds 25 knots.", encoding="utf-8")
    r = Retriever(chunk_documents(load_folder(tmp_path), 120, 20))
    assert check_topic("weather forecast comparison", r, MockLLM([]))["covered"] == "full"
    assert tool_for_topic("how many days remain before ETA") == "current_date"
    assert tool_for_topic("place order") is None and tool_for_topic("pilot requirement") is None


def test_tool_data_cases_are_judged_on_tool_behaviour():
    from agent007.judge import judge_case
    from agent007.agent import AgentResult
    case = {"category": "tool_data", "question": "What is today's date?", "expected_refusal": False,
            "expected_facts": [], "expected_sources": [], "tool_check": "current_date"}
    call = {"tool": "current_date", "args": {}, "result": {"date": "2026-11-29", "weekday": "Sunday", "time": "10:00"}}
    ok = AgentResult(answer="Today is Sunday, 2026-11-29.", tool_calls=[call])
    assert judge_case(case, ok, None)["passed"]
    guess = AgentResult(answer="Today is 1 May 2024.")
    v = judge_case(case, guess, None)
    assert not v["passed"] and "not called" in v["problems"][0]
    wrong = AgentResult(answer="It is Monday, 3 March 2025.", tool_calls=[call])
    assert not judge_case(case, wrong, None)["passed"]


def test_quota_error_fails_over_then_aborts(monkeypatch):
    import requests
    from agent007 import llm as L
    from agent007.llm import LLM, METER, QuotaError
    monkeypatch.setenv("AGENT007_BACKEND", "groq"); monkeypatch.setenv("GROQ_API_KEY", "x")
    monkeypatch.setenv("AGENT007_MODEL_FACTORY", "model-a"); monkeypatch.setenv("AGENT007_MODEL_JUDGE", "model-b")
    monkeypatch.setenv("AGENT007_MODEL_FACTORY_FALLBACK", "model-b")
    seen = []

    class R:
        def __init__(self, code, body): self.status_code, self._b, self.headers, self.text = code, body, {}, "quota"
        def json(self): return self._b

    def post(url, headers, json, timeout):
        seen.append(json["model"])
        return R(429, {}) if json["model"] == "model-a" or len(seen) > 3 else R(200, {"choices": [{"message": {"content": "ok"}}]})
    monkeypatch.setattr(requests, "post", post)
    monkeypatch.setattr(L.requests, "post", post)
    METER.quota_error = ""; METER.fallbacks.clear()
    class R429(R):
        def __init__(self): super().__init__(429, {}); self.headers = {"retry-after": "600"}
    def post2(url, headers, json, timeout):
        seen.append(json["model"])
        return R429() if json["model"] == "model-a" else R(200, {"choices": [{"message": {"content": "ok"}}]})
    monkeypatch.setattr(L.requests, "post", post2)
    m = LLM("factory")
    assert m.chat([{"role": "user", "content": "hi"}], use_cache=False) == "ok"
    assert seen == ["model-a", "model-b"] and "model-a -> model-b" in METER.fallbacks[0]
    def post3(url, headers, json, timeout):
        return R429()
    monkeypatch.setattr(L.requests, "post", post3)
    m2 = LLM("factory")
    import pytest
    with pytest.raises(QuotaError):
        m2.chat([{"role": "user", "content": "hi2"}], use_cache=False)
    assert METER.quota_error
    METER.quota_error = ""; METER.fallbacks.clear()
