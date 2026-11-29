from conftest import MockLLM

from forge import definition
from forge.agent import Agent
from forge.docs import load_folder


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
