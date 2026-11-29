"""Requirement 1 - intake interviewer: brief + document folder -> <=5 questions -> requirements doc."""
from __future__ import annotations

import re
from typing import Callable

from . import prompts
from .docs import Document, inventory
from .llm import LLMError

MAX_QUESTIONS = 5


def slugify(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-") or "agent"


def _str_list(v) -> list[str]:
    if isinstance(v, str):
        v = [v]
    return [str(x).strip() for x in (v or []) if str(x).strip()]


def ask_questions(brief: str, docs: list[Document], llm, max_q: int = MAX_QUESTIONS) -> list[str]:
    max_q = min(max_q, MAX_QUESTIONS)                          # hard cap from the spec
    p = prompts.load("intake_questions", brief=brief, inventory=inventory(docs), max_questions=max_q)
    obj = llm.chat_json([{"role": "user", "content": p}], required=["questions"],
                        validator=lambda o: None if isinstance(o["questions"], list) else "questions must be a list")
    qs = [q for q in _str_list(obj["questions"]) if len(q) > 5]
    return qs[:max_q]                                          # enforced in code, not trusted to the model


def run_interview(questions: list[str], ask_fn: Callable[[str], str] | None = None,
                  answers: list[str] | None = None) -> list[dict]:
    qa = []
    for i, q in enumerate(questions):
        if answers is not None and i < len(answers):
            a = str(answers[i]).strip()
        elif ask_fn is not None:
            a = ask_fn(q).strip()
        else:
            a = ""
        qa.append({"question": q, "answer": a})
    return qa


def _validate_req(o: dict):
    for k in ("summary", "scope", "audience", "tone"):
        if not str(o.get(k, "")).strip():
            return f"'{k}' must be a non-empty string"
    for k in ("must_answer_topics", "must_refuse_topics"):
        if not isinstance(o.get(k), list) or not _str_list(o[k]):
            return f"'{k}' must be a non-empty list of strings"
    return None


def write_requirements(brief: str, docs: list[Document], qa: list[dict], llm) -> dict:
    qa_txt = "\n".join(f"Q: {x['question']}\nA: {x['answer'] or '(no answer - assume a sensible default)'}"
                       for x in qa) or "(no clarifying questions were needed)"
    p = prompts.load("intake_requirements", brief=brief, inventory=inventory(docs), qa=qa_txt)
    o = llm.chat_json([{"role": "user", "content": p}],
                      required=["summary", "scope", "audience", "tone", "must_answer_topics",
                                "must_refuse_topics"], validator=_validate_req)
    return {
        "name": slugify(str(o.get("name") or o["summary"])[:40]),
        "summary": str(o["summary"]).strip(),
        "brief": brief.strip(),
        "scope": str(o["scope"]).strip(),
        "audience": str(o["audience"]).strip(),
        "tone": str(o["tone"]).strip(),
        "must_answer_topics": _str_list(o["must_answer_topics"]),
        "must_refuse_topics": _str_list(o["must_refuse_topics"]),
        "requested_actions": _str_list(o.get("requested_actions")),
        "assumptions": _str_list(o.get("assumptions")),
        "clarifications": qa,
        "documents": [d.name for d in docs],
    }


def run_intake(brief: str, docs: list[Document], llm, ask_fn=None, answers=None, max_q: int = MAX_QUESTIONS):
    try:
        questions = ask_questions(brief, docs, llm, max_q)
    except LLMError:
        questions = []                      # an intake failure must not stop the factory; assumptions get logged
    qa = run_interview(questions, ask_fn, answers)
    req = write_requirements(brief, docs, qa, llm)
    if qa and not any(x["answer"] for x in qa):
        req["assumptions"].append("Requester was unavailable; all clarifying questions were answered by assumption.")
    return req
