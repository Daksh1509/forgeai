from conftest import MockLLM

from agent007 import definition
from agent007.agent import Agent
from agent007.docs import load_folder


def make_defn(tools):
    return definition.new_definition(
        "t", "test", {"role": "You are HR bot.", "scope": "HR leave.", "tone": "Plain.",
                      "grounding": "Use only context.", "refusal": "Refuse off-topic."},
        [{"name": t, "justification": "x"} for t in tools])


def test_answer_and_source_filtering(docs_dir):
    llm = MockLLM([{"action": "answer", "answer": "24 days", "sources": ["leave.txt", "made_up.pdf"],
                    "refused": False}])
    r = Agent(make_defn([]), load_folder(docs_dir), llm=llm).ask("How many days of annual leave?")
    assert r.answer == "24 days" and r.sources == ["leave.txt"] and not r.refused
    assert r.retrieved and r.retrieved[0].startswith("leave.txt")


def test_tool_loop(docs_dir):
    llm = MockLLM([{"action": "tool", "tool": "csv_lookup", "args": {"filters": {"name": "gasket"}}},
                   {"action": "answer", "answer": "Gasket costs 10", "sources": ["parts.csv"], "refused": False}])
    r = Agent(make_defn(["csv_lookup"]), load_folder(docs_dir), llm=llm).ask("price of gasket?")
    assert r.tool_calls[0]["result"]["rows"][0]["price"] == "10" and "10" in r.answer
    assert "TOOL RESULT" in llm.calls[1][-1]["content"]


def test_unattached_tool_rejected(docs_dir):
    llm = MockLLM([{"action": "tool", "tool": "weather_lookup", "args": {"location": "x"}}])
    r = Agent(make_defn([]), load_folder(docs_dir), llm=llm).ask("weather?")
    assert not r.contract_ok            # validator refuses tools the definition didn't attach


def test_definition_roundtrip(tmp_path):
    d = make_defn(["calculator"])
    definition.save(d, tmp_path / "a.yaml")
    d2 = definition.load(tmp_path / "a.yaml")
    assert d2["prompt_sections"] == d["prompt_sections"] and definition.tool_names(d2) == ["calculator"]
    assert "calculator" in definition.render_system_prompt(d2)


def test_table_row_question_answered_unaided_is_sent_back_to_the_tool(docs_dir):
    llm = MockLLM([{"action": "answer", "answer": "about 99", "sources": [], "refused": False},
                   {"action": "tool", "tool": "csv_lookup", "args": {"filters": {"part_id": "P2"}}},
                   {"action": "answer", "answer": "P2 Gasket costs 10", "sources": ["parts.csv"], "refused": False}])
    r = Agent(make_defn(["csv_lookup"]), load_folder(docs_dir), llm=llm).ask("What is the price of P2?")
    assert r.answer == "P2 Gasket costs 10" and len(r.tool_calls) == 1
    assert any("must come from csv_lookup" in m["content"] for m in llm.calls[1])


def test_nudge_only_when_question_names_a_row(docs_dir):
    llm = MockLLM([{"action": "answer", "answer": "General.", "sources": [], "refused": False}])
    r = Agent(make_defn(["csv_lookup"]), load_folder(docs_dir), llm=llm).ask("How many tools do you have?")
    assert r.answer == "General." and not r.tool_calls


def test_repeated_identical_tool_call_is_not_rerun_and_forces_an_answer(docs_dir):
    call = {"action": "tool", "tool": "csv_lookup", "args": {"filters": {"part_id": "P3"}}}
    llm = MockLLM([call, call, {"action": "answer", "answer": "Pump seal lead time 9 days",
                                "sources": ["parts.csv"], "refused": False}])
    r = Agent(make_defn(["csv_lookup"]), load_folder(docs_dir), llm=llm).ask("lead time of P3?")
    assert len(r.tool_calls) == 1 and "9 days" in r.answer
    assert any("already made exactly this call" in m["content"] for m in llm.calls[2])
