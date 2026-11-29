"""Minimal generic chat runner: loads any produced agent definition and chats in the terminal."""
from __future__ import annotations

from . import definition
from .agent import Agent
from .docs import load_folder


def build_agent(defn_path: str, docs_path: str, llm=None) -> Agent:
    return Agent(definition.load(defn_path), load_folder(docs_path), llm=llm)


def chat_loop(defn_path: str, docs_path: str, verbose: bool = False):
    agent = build_agent(defn_path, docs_path)
    print(f"Loaded agent '{agent.defn['name']}' | tools: {agent.tools or 'none'} | "
          f"{len(agent.chunks)} chunks from {len(agent.docs)} docs. Type 'exit' to quit.\n")
    history = []
    while True:
        try:
            q = input("you> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if q.lower() in ("exit", "quit", ""):
            if q:
                break
            continue
        r = agent.ask(q, history)
        tag = " [REFUSED]" if r.refused else ""
        print(f"agent{tag}> {r.answer or '(no answer: ' + r.error + ')'}")
        if r.sources:
            print(f"  sources: {', '.join(r.sources)}")
        if verbose:
            print(f"  retrieved: {r.retrieved}\n  tools: {r.tool_calls}")
        print()
        history.append((q, r.answer))
