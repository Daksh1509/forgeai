"""The factory: brief + documents -> requirements -> groundability -> agent -> eval set -> fix loop -> report."""
from __future__ import annotations

import json
import shutil
import sys
import time
from pathlib import Path

import yaml

from . import definition, evalgen, generator, groundability, intake
from .agent import Agent
from .config import get_role_config
from .docs import load_folder
from .judge import evaluate, scorecard
from .llm import LLM, METER, QuotaError
from .optimizer import optimize
from .report import build_report


def _save_yaml(path: Path, obj):
    path.write_text(definition.dump_yaml(obj), encoding="utf-8")


def _save_json(path: Path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf-8")


def _abort_if_quota(out, progress):
    """A provider quota error silently degrades LLM stages (callers swallow LLMError). Stop instead of shipping a
    run that looks complete but is not."""
    if METER.quota_error:
        (out / "ABORTED.txt").write_text(METER.quota_error + "\n", encoding="utf-8")
        progress("      ABORTED: " + METER.quota_error)
        raise QuotaError(METER.quota_error)


def run_factory(brief: str, docs_dir: str, out_dir: str, answers=None, ask_fn=None, n_cases: int = 24,
                max_iters: int = 3, force: bool = False, checkpoint: bool = False, workers: int | None = None,
                holdout: int = 12, token_budget: int | None = None, seed: int = 7, progress=print) -> dict:
    t0 = time.time()
    METER.quota_error = ""
    METER.fallbacks.clear()
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for pat in ("iteration_*.json", "agent*.yaml", "eval_set*.json", "holdout_results.json", "REPORT.md",
                "scorecard.json", "run_meta.json", "groundability.json", "requirements*.yaml", "tool_decisions.json",
                "intake_qa.json", "iterations.json", "ABORTED.txt"):
        for old in out.glob(pat):                     # stale files from an earlier run would mix with this one
            old.unlink()
    docs = load_folder(docs_dir)
    factory, agent_llm, judge_llm = LLM("factory"), LLM("agent"), LLM("judge")
    workers = workers or 1          # sequential by default: the local agent is the bottleneck and Groq is rate-limited

    def bk(x):
        return getattr(getattr(x, "cfg", None), "backend", "?")
    models = {"agent": agent_llm.model, "factory": factory.model, "judge": judge_llm.model,
              "backend": f"agent={bk(agent_llm)}, factory={bk(factory)}, judge={bk(judge_llm)}"}
    (out / "brief.txt").write_text(brief, encoding="utf-8")
    dst = out / "documents"
    if Path(docs_dir).resolve() != dst.resolve():
        shutil.copytree(docs_dir, dst, dirs_exist_ok=True)
    progress(f"[1/7] intake interview ({len(docs)} documents, backend={models['backend']}, agent={models['agent']})")
    req = intake.run_intake(brief, docs, factory, ask_fn=ask_fn, answers=answers)
    _save_json(out / "intake_qa.json", req["clarifications"])
    progress(f"      {len(req['clarifications'])} clarifying question(s); topics: {req['must_answer_topics']}")

    _abort_if_quota(out, progress)
    progress("[2/7] groundability guard")
    rep = groundability.check(req, docs, factory)
    _save_json(out / "groundability.json", rep)
    _abort_if_quota(out, progress)
    for w in rep["warnings"]:
        progress("      " + w)
    req = groundability.apply_report(req, rep)
    _save_yaml(out / "requirements.yaml", req)
    meta = {"models": models, "usage": {}, "seconds": 0}
    if rep["status"] == "blocked" and not force:
        progress("      BLOCKED: documents cannot support this brief. No agent generated (use --force to override).")
        ctx = {"requirements": req, "groundability": rep, "blocked": True, "meta": meta}
        (out / "REPORT.md").write_text(build_report(ctx), encoding="utf-8")
        return {"status": "blocked", "out": str(out)}
    if checkpoint:
        input(f"\n  Review/edit {out / 'requirements.yaml'} then press Enter to continue... ")
        req = yaml.safe_load((out / "requirements.yaml").read_text(encoding="utf-8"))

    progress("[3/7] generating agent definition")
    defn = generator.generate(req, docs, factory)
    _save_json(out / "tool_decisions.json", defn["generation"]["tool_decisions"])
    _abort_if_quota(out, progress)
    progress(f"      tools attached: {[t['name'] for t in defn['tools']] or 'none'}")

    progress(f"[4/7] generating eval set (target {n_cases})")
    es = evalgen.generate_eval_set(req, docs, factory, n_cases, seed, solver=judge_llm,
                                   tools=[t["name"] for t in defn["tools"]])
    evalgen.save(es, out / "eval_set.json")
    progress(f"      {es['meta']['n_cases']} cases: { {k: v for k, v in es['meta']['counts'].items() if v} }")

    _abort_if_quota(out, progress)
    progress("[5-6/7] evaluate -> classify -> fix loop")
    res = optimize(defn, req, docs, es["cases"], agent_llm, factory, judge_llm, out, max_iters, workers,
                   token_budget, progress)
    _abort_if_quota(out, progress)
    final = res["final_defn"]
    definition.save(final, out / "agent.yaml")

    hold = None
    if holdout:
        progress(f"[holdout] fresh eval set (seed {seed + 1}, {holdout} cases) on the final agent")
        hs = evalgen.generate_eval_set(req, docs, factory, holdout, seed + 1, solver=judge_llm,
                                    tools=[t["name"] for t in final["tools"]])
        evalgen.save(hs, out / "eval_set_holdout.json")
        hres = evaluate(Agent(final, docs, llm=agent_llm), hs["cases"], judge_llm, workers)
        hold = scorecard(hres)
        _save_json(out / "holdout_results.json", {"score": hold, "results": hres})
        progress(f"      held-out: {hold['passed']}/{hold['n']} ({hold['pass_rate']:.0%})")

    meta["usage"], meta["seconds"] = METER.snapshot(), time.time() - t0
    meta["fallbacks"] = list(METER.fallbacks)
    _save_json(out / "scorecard.json", {"baseline": res["baseline"], "final": res["final_score"], "holdout": hold,
                                        "iterations": res["history"], "stop_reason": res["stop_reason"]})
    _save_json(out / "run_meta.json", {**meta, "docs": [d.name for d in docs], "n_cases": n_cases, "seed": seed})
    ctx = {"requirements": req, "groundability": rep, "definition": final, "history": res["history"],
           "final_score": res["final_score"], "final_results": res["final_results"], "holdout": hold,
           "stop_reason": res["stop_reason"], "eval_meta": es["meta"], "meta": meta}
    (out / "REPORT.md").write_text(build_report(ctx), encoding="utf-8")
    progress(f"[7/7] done in {meta['seconds']:.0f}s -> {out / 'REPORT.md'}")
    return {"status": "ok", "out": str(out), "final": res["final_score"], "holdout": hold}
