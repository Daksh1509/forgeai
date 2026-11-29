import random

from conftest import MockLLM

from agent007 import evalgen
from agent007.docs import load_folder
from agent007.textmatch import fact_in_text

REQ = {"audience": "staff", "scope": "HR leave", "must_refuse_topics": ["legal advice"],
       "must_answer_topics": ["annual leave"]}


def test_fact_matching():
    assert fact_in_text("24 days", "You get 24 working days off.")
    assert fact_in_text("6379.08", "The total is 6,379.08 USD")
    assert not fact_in_text("25 days", "You get 24 days")
    assert fact_in_text("medical certificate", "A medical certificate is required")
    assert not fact_in_text("5", "There are 15 items")


def test_answerable_rejects_invented_facts(docs_dir):
    docs = load_folder(docs_dir)
    p = evalgen._passages(docs, random.Random(1))[0]
    bad = {"question": "How many days of annual leave do I get?", "expected_facts": ["30 days"]}
    good = {"question": "How many days of annual leave do I get?", "expected_facts": ["24 days of annual leave"]}
    g = evalgen.Gen(REQ, docs, MockLLM([bad, bad]), random.Random(1))
    evalgen.gen_answerable(g, p)
    assert g.cases == [] and g.rejected                      # invented fact -> rejected, never kept
    g = evalgen.Gen(REQ, docs, MockLLM([good]), random.Random(1))
    evalgen.gen_answerable(g, p)
    assert g.cases[0]["expected_facts"] == ["24 days of annual leave"]


def test_csv_cases_expected_values_come_from_table(docs_dir):
    docs = load_folder(docs_dir)
    csv = next(d for d in docs if d.kind == "csv")

    def phrase(messages):
        return {"question": "bad question with no id"}      # forces validator failure -> template fallback
    g = evalgen.Gen(REQ, docs, MockLLM([phrase] * 20), random.Random(3))
    evalgen.gen_csv(g, csv, 2, 1)
    by = {c["category"]: c for c in g.cases}
    assert by["csv_compute"]["expects_tool"] == "calculator"
    vals = {r["part_id"]: float(r["price"]) for r in csv.rows}
    note = by["csv_compute"]["notes"]
    qty, price = note.split(" (")[0].split(" x ")
    assert float(by["csv_compute"]["expected_facts"][0]) == round(float(qty) * float(price), 2)
    assert price in [str(v) for v in vals.values()] or float(price) in vals.values()
    assert g.count("csv_lookup") == 2


def test_plan_counts(docs_dir):
    docs = load_folder(docs_dir)
    for n in (6, 8, 12, 24, 30):
        plan = evalgen.plan_counts(docs, n)
        assert sum(plan.values()) == n, (n, plan)
    plan = evalgen.plan_counts(docs, 12)
    assert plan["answerable"] >= 2 and plan["out_of_scope"] >= 1 and plan["csv_lookup"] >= 1
