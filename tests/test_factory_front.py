from conftest import MockLLM

from agent007 import generator, groundability, intake
from agent007.docs import load_folder

REQ_JSON = {"name": "HR Bot", "summary": "Answers HR leave questions", "scope": "Leave policy.",
            "audience": "Staff", "tone": "Friendly",
            "must_answer_topics": ["annual leave days", "sick leave certificate", "payroll tax filing"],
            "must_refuse_topics": ["legal advice", "other employees' data"],
            "requested_actions": ["book leave for me"], "assumptions": []}


def test_intake_caps_questions_and_unattended(docs_dir):
    docs = load_folder(docs_dir)
    llm = MockLLM([{"questions": [f"Question number {i} here?" for i in range(9)]}, REQ_JSON])
    req = intake.run_intake("brief", docs, llm)
    assert len(req["clarifications"]) == 5
    assert any("unavailable" in a for a in req["assumptions"])
    assert req["name"] == "hr-bot"


def test_intake_uses_supplied_answers(docs_dir):
    docs = load_folder(docs_dir)
    llm = MockLLM([{"questions": ["Who asks?", "What tone?"]}, REQ_JSON])
    req = intake.run_intake("brief", docs, llm, answers=["shore staff", "formal"])
    assert [c["answer"] for c in req["clarifications"]] == ["shore staff", "formal"]


def test_groundability_flags_gap_and_unsupported_action(docs_dir):
    docs = load_folder(docs_dir)
    req = intake.run_intake("b", docs, MockLLM([{"questions": []}, REQ_JSON]))
    llm = MockLLM([{"covered": "full", "evidence": "leave.txt", "missing": ""},
                   {"covered": "full", "evidence": "leave.txt", "missing": ""}])
    rep = groundability.check(req, docs, llm)
    by = {t["topic"]: t for t in rep["topics"]}
    assert by["payroll tax filing"]["covered"] == "none" and by["payroll tax filing"]["decided_by"] == "lexical gate"
    assert rep["status"] == "degraded" and any("UNSUPPORTED ACTION" in w for w in rep["warnings"])
    new = groundability.apply_report(req, rep)
    assert "payroll tax filing" not in new["must_answer_topics"]
    assert any("payroll tax filing" in t for t in new["must_refuse_topics"])


def test_groundability_blocks_unsupported_brief(docs_dir):
    docs = load_folder(docs_dir)
    req = dict(REQ_JSON, must_answer_topics=["crew visa renewal", "cargo insurance claims", "annual leave days"],
               requested_actions=[])
    rep = groundability.check(req, docs, MockLLM([{"covered": "full", "evidence": "leave.txt", "missing": ""}]))
    assert rep["status"] == "blocked"


def test_tool_guard():
    docs_nocsv = []
    kept, dec = generator.guard_tools(
        [{"name": "weather_lookup", "justification": "because"}, {"name": "csv_lookup", "justification": "x"},
         {"name": "calculator", "justification": "totals"}, {"name": "bogus", "justification": "x"}],
        "hr policy assistant for leave", docs_nocsv)
    assert kept == []
    reasons = {d["tool"]: d["reason"] for d in dec}
    assert "mentions" in reasons["weather_lookup"] and "CSV" in reasons["csv_lookup"]
    assert "mentions" in reasons["calculator"] and reasons["bogus"] == "not in registry"


def test_generate_end_to_end_with_hardening(docs_dir):
    docs = load_folder(docs_dir)
    req = intake.run_intake("b", docs, MockLLM([{"questions": []}, REQ_JSON]))
    llm = MockLLM([{"tools": [{"name": "weather_lookup", "justification": "just in case"}]},
                   {"role": "You are an HR bot.", "scope": "Leave.", "tone": "Short.", "grounding": "Be helpful.",
                    "refusal": "Refuse bad things.", "refusal_message": "Sorry, can't help with that."}])
    d = generator.generate(req, docs, llm)
    assert d["tools"] == []                                  # weather rejected by guard
    assert "CONTEXT" in d["prompt_sections"]["grounding"]    # hardened
    assert "legal advice" in d["prompt_sections"]["refusal"]
    assert d["output_contract"]["refusal_message"].startswith("Sorry")
    assert d["generation"]["hardening"]
