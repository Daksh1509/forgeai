from agent007.docs import chunk_documents, load_folder
from agent007.llm import extract_json
from agent007.retrieval import Retriever
from agent007.tools import REGISTRY, ToolContext, run_tool


def test_extract_json_messy():
    assert extract_json('ok ```json\n{"a": [1,2,], "b": "x}"}\n``` thanks') == {"a": [1, 2], "b": "x}"}
    assert extract_json('<think>hmm</think>{"k": 1}') == {"k": 1}


def test_load_and_retrieve(docs_dir):
    docs = load_folder(docs_dir)
    assert {d.name for d in docs} == {"leave.txt", "parts.csv"}
    r = Retriever(chunk_documents(docs, 40, 10))
    top = r.search("how many days of annual leave carry over", 1)[0][0]
    assert top.doc == "leave.txt"


def test_chunk_size_knob(docs_dir):
    docs = load_folder(docs_dir)
    assert len(chunk_documents(docs, 10, 0)) > len(chunk_documents(docs, 200, 0))


def test_tools(docs_dir):
    ctx = ToolContext(load_folder(docs_dir))
    allowed = list(REGISTRY)
    assert run_tool("calculator", {"expression": "10% of 3"}, ctx, allowed).get("error")
    assert run_tool("calculator", {"expression": "2*(3+4)"}, ctx, allowed)["result"] == 14
    assert run_tool("calculator", {"expression": "__import__('os')"}, ctx, allowed).get("error")
    out = run_tool("csv_lookup", {"filters": {"price": "<100"}, "sort_by": "lead_days"}, ctx, allowed)
    assert [r["part_id"] for r in out["rows"]] == ["P2", "P3"]
    assert "error" in run_tool("weather_lookup", {"location": "Kochi"}, ctx, ["calculator"])
    assert "error" in run_tool("csv_lookup", {"filters": {"nope": "x"}}, ctx, allowed)
