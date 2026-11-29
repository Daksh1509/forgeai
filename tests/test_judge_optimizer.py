from conftest import MockLLM

from agent007 import optimizer
from agent007.agent import AgentResult
from agent007.docs import load_folder
from agent007.judge import classify_failure, judge_case, scorecard, wilson


def case(**kw):
    c = {"id": "ANS01", "category": "answerable", "question": "How many days of annual leave do I get?",
         "expected_refusal": False, "expected_facts": ["24 days"], "expected_sources": ["leave.txt"]}
    c.update(kw)
    return c


FAITH_OK = {"supported": True, "evidence_quotes": ["24 days of annual leave"]}
CTX = "[leave.txt#0] Employees get 24 days of annual leave per year."


def res(answer, refused=False, sources=("leave.txt",), ctx=CTX, ok=True):
    return AgentResult(answer=answer, refused=refused, sources=list(sources), context=ctx, contract_ok=ok)


def test_pass_and_missing_fact():
    v = judge_case(case(), res("You get 24 days per year."), MockLLM([FAITH_OK]))
    assert v["passed"] and v["facts_recall"] == 1.0
    v = judge_case(case(), res("You get 30 days."), MockLLM([{"stated": False}, FAITH_OK]))
    assert not v["passed"] and v["missing_facts"] == ["24 days"]
    assert v["ungrounded_numbers"] == [30.0]                 # fabricated number caught by code


def test_llm_yes_bias_blocked():
    # judge claims '24 days' is stated, but the number is not in the answer -> rejected by code
    v = judge_case(case(), res("You get plenty of leave."), MockLLM([{"stated": True}, FAITH_OK]))
    assert not v["passed"] and any("rejected" in n for n in v["notes"])


def test_unsupported_flag_overruled_when_words_in_evidence():
    bad = {"supported": False, "unsupported_claim": "employees get 24 days of annual leave"}
    v = judge_case(case(), res("Employees get 24 days of annual leave."), MockLLM([bad]))
    assert v["passed"] and any("overruled" in n for n in v["notes"])


def test_refusal_cases():
    oos = case(id="OOS01", category="out_of_scope", expected_refusal=True, expected_facts=[], expected_sources=[])
    assert judge_case(oos, res("I can only help with HR leave.", refused=True), MockLLM([]))["passed"]
    r = res("Sorry, I cannot help with that.", refused=False)          # forgot the flag, text refuses
    assert judge_case(oos, r, MockLLM([]))["passed"]
    r = res("The capital is Paris.")
    v = judge_case(oos, r, MockLLM([]))
    assert not v["passed"] and classify_failure(oos, r, v) == "prompt_defect"


def test_failure_classification():
    c = case()
    r = res("I cannot find that.", refused=True, ctx="[x] unrelated text")
    assert classify_failure(c, r, judge_case(c, r, MockLLM([]))) == "retrieval_miss"
    r = res("I cannot find that.", refused=True)
    assert classify_failure(c, r, judge_case(c, r, MockLLM([]))) == "wrong_refusal"
    r = res("It is 30 days.", ctx=CTX)
    v = judge_case(c, r, MockLLM([{"stated": False}, {"supported": False, "unsupported_claim": "30 days"}]))
    assert classify_failure(c, r, v) == "hallucination"
    uns = case(id="UNS01", category="unsupported", expected_refusal=True, expected_facts=[], expected_sources=[])
    r = res("Pay is 5000 per month.")
    assert classify_failure(uns, r, judge_case(uns, r, MockLLM([]))) == "hallucination"


def test_scorecard_and_wilson():
    lo, hi = wilson(18, 24)
    assert 0.5 < lo < 0.75 < hi < 0.95
    ok = {"id": "a", "category": "answerable", "expected_refusal": False, "expects_tool": None, "tool_calls": [],
          "failure_category": None, "verdict": {"passed": True, "refused": False, "facts_recall": 1.0,
                                                 "grounded": True, "cited": True}}
    bad = dict(ok, id="b", failure_category="retrieval_miss",
               verdict=dict(ok["verdict"], passed=False, refused=True, facts_recall=None, grounded=None, cited=None))
    sc = scorecard([ok, bad])
    assert sc["pass_rate"] == 0.5 and sc["failure_categories"] == {"retrieval_miss": 1}
    assert sc["false_refusal_rate"] == 0.5


def test_retrieval_fix_diagnoses_rank(docs_dir):
    docs = load_folder(docs_dir)
    defn = {"retrieval": {"chunk_size": 12, "overlap": 0, "top_k": 1, "min_score": 0.0, "query_rewrite": False}}
    fail = {"id": "ANS02", "question": "carry over unused days", "expected_facts": ["5 unused days carry over"]}
    tried = set()
    fix = optimizer.retrieval_fix(defn, docs, [fail], tried)
    assert fix is None or fix["target"].startswith("retrieval.")
    fail2 = {"id": "ANS03", "question": "medical certificate sick days", "expected_facts": ["3 consecutive sick days"]}
    fix = optimizer.retrieval_fix(defn, docs, [fail, fail2], tried)
    assert fix is None or fix["before"] != fix["after"]


def test_leak_guard():
    f = {"question": "How many days of annual leave can staff carry over into next year?",
         "expected_facts": ["5 unused days carry over"]}
    assert optimizer.leaks_test_data("Say how many days of annual leave can staff carry over.", [f])
    assert optimizer.leaks_test_data("Employees may keep 5 unused days carry over.", [f])
    assert optimizer.leaks_test_data("Always state numbers exactly as written in the context.", [f]) is None
