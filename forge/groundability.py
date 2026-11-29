"""Requirement 2 - groundability guard.

Every topic the brief asks for is checked against the documents BEFORE any agent is generated:
a cheap deterministic lexical gate first (so the LLM can't say 'yes' to everything), then an LLM verdict
with the best passages as evidence. Uncovered topics are descoped into explicit refusals, partially
covered topics are kept with their known gap, and a brief that the documents mostly cannot support is
blocked outright."""
from __future__ import annotations

import copy

from . import prompts
from .docs import Document, chunk_documents
from .llm import LLMError
import re

from .retrieval import Retriever, stem, tokenize
from .tools import REGISTRY

_GENERIC = {"policy", "policies", "rules", "rule", "process", "processes", "information", "general", "guidelines",
            "guideline", "questions", "details", "procedure", "procedures", "overview", "related", "employee",
            "employees", "staff", "find", "check", "determine", "explain", "calculate", "identify", "place", "get",
            "show", "list", "provide", "understand", "answer", "help", "tell", "handle", "work", "use", "look",
            "see", "know", "give", "support", "manage"}
GENERIC = _GENERIC | {stem(w) for w in _GENERIC}
# A topic is only blocked by the lexical gate when NONE of its content words occur in the documents.
EXEC_VERBS = re.compile(r"\b(place|send|submit|book|approve|create|update|change|cancel|pay|purchase|issue|raise|"
                        r"track|notify|email|schedule|reserve|enrol)\w*\b", re.I)


def coverage(topic: str, text: str) -> float:
    words = [w for w in tokenize(topic) if w not in GENERIC] or tokenize(topic)
    if not words:
        return 0.0
    have = set(tokenize(text))
    return sum(1 for w in words if w in have) / len(words)


def tool_for_topic(topic: str) -> str | None:
    """An external-data tool (live weather, today's date) that can serve this topic, matched on its keywords."""
    t = topic.lower()
    if EXEC_VERBS.search(t):
        return None
    for tool in REGISTRY.values():
        if tool.external and any(k in t for k in tool.keywords):
            return tool.name
    return None


def check_topic(topic: str, retriever: Retriever, llm) -> dict:
    served = tool_for_topic(topic)
    if served:                    # the data comes from a tool, not from the documents - so the documents need not cover it
        return {"topic": topic, "coverage": 1.0, "covered": "full", "evidence": f"tool: {served}", "missing": "",
                "decided_by": f"served by tool {served}"}
    hits = retriever.search(topic, 3)
    best_cov = max((coverage(topic, c.text) for c, _ in hits), default=0.0)
    out = {"topic": topic, "coverage": round(best_cov, 2), "covered": "none", "evidence": "", "missing": "",
           "decided_by": "lexical gate"}
    if not hits or best_cov == 0:
        out["missing"] = "no passage in the documents mentions this topic"
        return out
    passages = "\n\n".join(f"[{c.doc}] {c.text}" for c, _ in hits)
    try:
        v = llm.chat_json([{"role": "user", "content": prompts.load("groundability_verdict", topic=topic,
                                                                     passages=passages)}],
                          required=["covered"],
                          validator=lambda o: None if str(o.get("covered")).lower() in ("full", "partial", "none")
                          else "covered must be full, partial or none")
        if str(v.get("kind", "")).lower() == "action":
            out.update(covered="none", evidence="", decided_by="llm: topic asks for an action, not information",
                       missing="the assistant can only read documents; it cannot perform this action")
            return out
    except LLMError:
        out.update(covered="partial", decided_by="llm failed -> conservative partial",
                   missing="could not verify coverage")
        return out
    cov = str(v["covered"]).lower()
    if cov == "none" and best_cov >= 0.99:                     # every topic word is in the documents: don't refuse outright
        cov = "partial"
        out["decided_by"] = "llm said none, upgraded: all topic words appear in the documents"
    elif cov == "full" and best_cov < 0.5:                       # LLM yes-bias guard
        cov = "partial"
        out["decided_by"] = "llm said full, downgraded: weak lexical overlap"
    else:
        out["decided_by"] = "llm verdict"
    out.update(covered=cov, evidence=str(v.get("evidence", "")), missing=str(v.get("missing", "")))
    return out


def _action_supported(action: str) -> str | None:
    a = action.lower()
    if EXEC_VERBS.search(a):          # doing something in the world is never a read-only capability
        return None
    for t in REGISTRY.values():
        if t.keywords and any(k in a for k in t.keywords):
            return t.name
    return None


def check(requirements: dict, docs: list[Document], llm) -> dict:
    retriever = Retriever(chunk_documents(docs, 120, 20))
    topics = [check_topic(t, retriever, llm) for t in requirements["must_answer_topics"]]
    actions = []
    for a in requirements.get("requested_actions", []):
        tool = _action_supported(a)
        actions.append({"action": a, "supported": bool(tool), "by_tool": tool})
    n = len(topics) or 1
    none_ct = sum(t["covered"] == "none" for t in topics)
    ok_ct = sum(t["covered"] in ("full", "partial") for t in topics)
    unsupported = [a for a in actions if not a["supported"]]
    if ok_ct < 2 or none_ct / n >= 0.5:
        status = "blocked"
    elif none_ct or unsupported or any(t["covered"] == "partial" for t in topics):
        status = "degraded"
    else:
        status = "ok"
    warnings = []
    for t in topics:
        if t["covered"] == "none":
            warnings.append(f"NOT COVERED: '{t['topic']}' - the documents do not support it; it will be refused, "
                            "not answered.")
        elif t["covered"] == "partial":
            warnings.append(f"PARTIAL: '{t['topic']}' - gap: {t['missing'] or 'unspecified'}")
    for a in unsupported:
        warnings.append(f"UNSUPPORTED ACTION: '{a['action']}' - this factory builds read-only assistants; "
                        "it will be refused.")
    return {"status": status, "topics": topics, "actions": actions, "warnings": warnings}


def apply_report(requirements: dict, report: dict) -> dict:
    """Return requirements with gaps made explicit: uncovered topics become refusals."""
    req = copy.deepcopy(requirements)
    gaps = [t for t in report["topics"] if t["covered"] == "none"]
    partial = [t for t in report["topics"] if t["covered"] == "partial"]
    req["must_answer_topics"] = [t["topic"] for t in report["topics"] if t["covered"] != "none"]
    for t in gaps:
        req["must_refuse_topics"].append(f"{t['topic']} (not covered by the documents)")
    for a in report["actions"]:
        if not a["supported"]:
            req["must_refuse_topics"].append(f"performing actions such as: {a['action']}")
    req["known_gaps"] = [f"{t['topic']}: {t['missing']}" for t in partial if t["missing"]]
    req["groundability"] = {"status": report["status"], "warnings": report["warnings"]}
    return req
