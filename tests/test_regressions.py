"""Bugs found by reading the first real run (runs/hr) - each pinned so it cannot return."""
import random

from conftest import MockLLM

from forge import evalgen
from forge.agent import Agent
from forge.docs import Document, chunk_documents, load_folder
from forge.judge import REFUSAL_RE, judge_case
from forge.agent import AgentResult
from forge.retrieval import Retriever
from forge.textmatch import fact_in_text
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
    chunks = chunk_documents([d for d in docs if d.kind != "csv"], 70, 10)
    g = evalgen.Gen({"audience": "x"}, docs, MockLLM([
        {"question": "What are the payment terms for SP-1 (Gasket)?", "fact": "Payment terms are Net 60 days"}]),
        random.Random(1))
    evalgen.gen_csv_xdoc(g, csv, chunks, 1)
    c = g.cases[0]
    assert c["category"] == "csv_xdoc" and c["expected_facts"][0] == "S03"       # supplier read from the table
    assert c["expected_sources"] == ["parts.csv", "terms.txt"] and c["expects_tool"] == "csv_lookup"
    g2 = evalgen.Gen({"audience": "x"}, docs, MockLLM([{"question": "Terms for SP-1 from S03?", "fact": "x"}] * 3),
                     random.Random(1))
    evalgen.gen_csv_xdoc(g2, csv, chunks, 1)
    assert g2.cases == []                                  # question leaks the supplier id -> rejected


def test_pdf_unicode_is_folded():
    from forge.docs import normalize_text
    assert normalize_text("Rs 50,000 ‑ it’s") == "Rs 50,000 - it's"


def test_critic_cannot_import_test_vocabulary():
    from forge import optimizer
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
    from forge import evalgen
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
    from forge import evalgen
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
    from forge.docs import Chunk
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
    from forge import optimizer
    v = {"passed": False, "facts_recall": 1.0, "grounded": True, "wrong_citation": True, "refused": False, "notes": [],
         "problems": ["cited x"]}
    f = {"id": "ANS12", "failure_category": "prompt_defect", "verdict": v, "question": "q", "expected_facts": ["a"]}
    d = make_defn([])
    fix, cases = optimizer.citation_fix(d, [f])
    assert fix["target"] == "runtime.verify_citations" and fix["addresses"] == ["ANS12"] and cases == [f]
    d["runtime"]["verify_citations"] = True
    assert optimizer.citation_fix(d, [f]) == (None, [])
