"""ForgeAI command line.  python -m forge <command>"""
from __future__ import annotations

import argparse
import json
import sys


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass
    p = argparse.ArgumentParser(prog="forge", description="ForgeAI - the agent that builds agents")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("models", help="list models available on the current backend")
    c = sub.add_parser("chat", help="chat with any generated agent definition")
    c.add_argument("--agent", required=True, help="path to agent.yaml")
    c.add_argument("--docs", required=True, help="document folder the agent was built from")
    c.add_argument("-v", "--verbose", action="store_true")
    u = sub.add_parser("ui", help="open the web UI over the run artifacts (http://127.0.0.1:8765)")
    u.add_argument("--port", type=int, default=8765)
    u.add_argument("--no-browser", action="store_true")
    u.add_argument("--host", default=None, help="bind address (default 127.0.0.1; use 0.0.0.0 inside a container)")
    sub.add_parser("ping", help="send one test prompt to each role's model")
    r = sub.add_parser("run", help="run the whole factory on a brief + document folder")
    r.add_argument("--brief", required=True, help="brief text, or path to a .txt file")
    r.add_argument("--docs", required=True)
    r.add_argument("--out", required=True, help="output folder for all run artifacts")
    r.add_argument("--answers", help="yaml/json list of answers to the clarifying questions (replays an interview)")
    r.add_argument("--unattended", action="store_true", help="no human: questions are answered by assumption")
    r.add_argument("--cases", type=int, default=24)
    r.add_argument("--iters", type=int, default=3)
    r.add_argument("--holdout", type=int, default=12, help="size of the held-out eval set (0 = skip)")
    r.add_argument("--workers", type=int)
    r.add_argument("--token-budget", type=int)
    r.add_argument("--checkpoint", action="store_true", help="pause so the requester can edit requirements.yaml")
    r.add_argument("--force", action="store_true", help="build even if the groundability guard blocks")
    e = sub.add_parser("eval", help="score an existing agent against an existing eval set (regression mode)")
    e.add_argument("--agent", required=True)
    e.add_argument("--docs", required=True)
    e.add_argument("--evalset", required=True)
    e.add_argument("--workers", type=int, default=1)
    a = p.parse_args(argv)

    if a.cmd == "models":
        from .llm import list_models
        print("\n".join(list_models()))
    elif a.cmd == "ping":
        from .llm import LLM
        for role in ("agent", "factory", "judge"):
            llm = LLM(role)
            print(f"{role:8s} {llm.cfg.backend}/{llm.model}: ", end="")
            print(llm.chat([{"role": "user", "content": "Reply with the single word: pong"}], max_tokens=10))
    elif a.cmd == "ui":
        from .ui.server import serve
        serve(a.port, not a.no_browser, a.host)
    elif a.cmd == "run":
        from pathlib import Path
        import yaml
        from .pipeline import run_factory
        brief = Path(a.brief).read_text(encoding="utf-8") if Path(a.brief).is_file() else a.brief
        answers = yaml.safe_load(Path(a.answers).read_text(encoding="utf-8")) if a.answers else None
        ask = None
        if not a.unattended and answers is None:
            ask = lambda q: input(f"  ? {q}\n  > ")
        from .llm import QuotaError
        try:
            out = run_factory(brief, a.docs, a.out, answers=answers, ask_fn=ask, n_cases=a.cases, max_iters=a.iters,
                              force=a.force, checkpoint=a.checkpoint, workers=a.workers, holdout=a.holdout,
                              token_budget=a.token_budget)
        except QuotaError:
            sys.exit(3)
        sys.exit(0 if out["status"] == "ok" else 2)
    elif a.cmd == "eval":
        from . import definition, evalgen
        from .agent import Agent
        from .docs import load_folder
        from .judge import evaluate, scorecard
        from .llm import LLM
        es = evalgen.load(a.evalset)
        res = evaluate(Agent(definition.load(a.agent), load_folder(a.docs), llm=LLM("agent")), es["cases"],
                       LLM("judge"), a.workers)
        sc = scorecard(res)
        print(json.dumps(sc, indent=2))
        for r in res:
            if not r["verdict"]["passed"]:
                print(f"FAIL {r['id']} [{r['failure_category']}] {r['question'][:80]}")
    elif a.cmd == "chat":
        from .chat import chat_loop
        chat_loop(a.agent, a.docs, a.verbose)


if __name__ == "__main__":
    main()
