"""Requirement 7 - honest reporting. REPORT.md states what was built, how every iteration scored, what changed
and why, and - most importantly - what still fails and why."""
from __future__ import annotations

from .tools import REGISTRY

WHY = {
    "retrieval_miss": "The facts needed were not in the passages shown to the model, so no prompt can fix this; "
                      "only retrieval settings or a better retriever can.",
    "wrong_refusal": "The right facts were in front of the model but it refused - the refusal rule is still too aggressive.",
    "hallucination": "The model stated something the evidence does not support (or answered a question the "
                     "documents cannot answer).",
    "prompt_defect": "The model had what it needed but did not follow the instructions (missing fact or citation, "
                     "answered an out-of-scope request, or broke the reply format).",
}


def pct(x):
    return "n/a" if x is None else f"{x:.0%}"


def _row(label, s):
    ci = s["ci95"]
    return (f"| {label} | {s['passed']}/{s['n']} | **{pct(s['pass_rate'])}** ({pct(ci[0])}-{pct(ci[1])}) | "
            f"{pct(s['refusal_accuracy'])} | {pct(s['false_refusal_rate'])} | {pct(s['mean_facts_recall'])} | "
            f"{pct(s['grounded_rate'])} | {pct(s['cited_rate'])} |")


def build_report(ctx: dict) -> str:
    L = []
    a = L.append
    req, defn, meta = ctx["requirements"], ctx.get("definition"), ctx["meta"]
    a(f"# Agent007 run report - {req['name']}\n")
    a(f"> Brief: *{req['brief']}*\n")
    if ctx.get("blocked"):
        a("## Result: NO AGENT GENERATED\n")
        a("The groundability guard blocked generation: the documents cannot support this brief, and Agent007 refuses "
          "to build an agent that would have to hallucinate the gap away.\n")
        for w in ctx["groundability"]["warnings"]:
            a(f"- {w}")
        a("\nRe-run with a document folder that covers these topics, narrow the brief, or use `--force` to build "
          "an agent that refuses the uncovered topics.")
        return "\n".join(L) + "\n"
    hist = ctx["history"]
    base, final = hist[0]["score"], ctx["final_score"]
    a("## Headline\n")
    a(f"- Baseline (generated agent, before any fix): **{base['passed']}/{base['n']} ({pct(base['pass_rate'])})**")
    a(f"- After the critic/optimizer loop: **{final['passed']}/{final['n']} ({pct(final['pass_rate'])})**, "
      f"95% CI {pct(final['ci95'][0])}-{pct(final['ci95'][1])}")
    if ctx.get("holdout"):
        h = ctx["holdout"]
        a(f"- **Held-out check** (fresh eval set, different seed, never used for fixing): "
          f"**{h['passed']}/{h['n']} ({pct(h['pass_rate'])})** - this is the number to trust more than the line above.")
    a(f"- Optimizer stopped because: {ctx['stop_reason']}")
    a(f"- Models: agent `{meta['models']['agent']}`, factory `{meta['models']['factory']}`, "
      f"judge `{meta['models']['judge']}`\n")
    if meta.get("fallbacks"):
        a("- Model failover during this run: " + "; ".join(meta["fallbacks"]) + "\n")

    a("## 1. Requirements and groundability\n")
    a(f"- Scope: {req['scope']}\n- Audience: {req['audience']}\n- Tone: {req['tone']}")
    a(f"- Must answer: {'; '.join(req['must_answer_topics'])}")
    a(f"- Must refuse: {'; '.join(req['must_refuse_topics'])}")
    if req.get("assumptions"):
        a(f"- Assumptions: {'; '.join(req['assumptions'])}")
    g = ctx["groundability"]
    a(f"\nGroundability status: **{g['status']}**\n")
    a("| Topic | Covered | Coverage | Decided by | Gap |\n|---|---|---|---|---|")
    for t in g["topics"]:
        a(f"| {t['topic']} | {t['covered']} | {t['coverage']} | {t['decided_by']} | {t['missing'] or '-'} |")
    for w in g["warnings"]:
        a(f"- {w}")

    a("\n## 2. Generated agent\n")
    kept = {t['name'] for t in defn['tools']}
    a("| Tool | Attached | Reason |\n|---|---|---|")
    decided = {d["tool"]: d for d in defn["generation"]["tool_decisions"]}
    for name in REGISTRY:
        if name in decided:
            d = decided[name]
            a(f"| {name} | {'yes' if d['kept'] else 'no'} | {d['justification'] if d['kept'] else d['reason']} |")
        else:
            a(f"| {name} | {'yes' if name in kept else 'no'} | not proposed by the selector |")
    r = defn["retrieval"]
    a(f"\nRetrieval: chunk_size={r['chunk_size']}, overlap={r['overlap']}, top_k={r['top_k']}, "
      f"query_rewrite={r['query_rewrite']} ({defn['generation']['retrieval_rationale']})")
    a(f"Runtime safeguards: verify_citations={defn.get('runtime', {}).get('verify_citations', False)}")
    if defn["generation"]["hardening"]:
        a("\nDeterministic hardening applied to the model-written prompt:")
        for h in defn["generation"]["hardening"]:
            a(f"- {h}")

    es = ctx["eval_meta"]
    a("\n## 3. Eval set\n")
    a(f"{es['n_cases']} generated cases: " + ", ".join(f"{k}={v}" for k, v in es["counts"].items() if v) + ".")
    if es.get("below_minimum"):
        a("\n**WARNING: fewer than the 20 required cases survived validation** - see the rejection reasons below.")
    if es["rejected"]:
        from collections import Counter
        top = Counter(f"{x['category']}: {x['reason'][:60].rstrip(' :,')}" for x in es["rejected"]).most_common(5)
        a(f"\n{len(es['rejected'])} candidate cases were rejected by validation. Most common reasons:")
        for reason, n in top:
            a(f"- {n} x {reason}")
    for v in es["validation"]:
        a(f"- {v}")

    a("\n## 4. Scorecard per iteration\n")
    a("| Run | Passed | Pass rate (95% CI) | Refusal acc. | False refusals | Fact recall | Grounded | Cited |"
      "\n|---|---|---|---|---|---|---|---|")
    for h in hist:
        s = h.get("score_after") or h["score"]
        label = h["label"] + ("" if h["accepted"] else " (reverted)")
        a(_row(label, s))
    if ctx.get("holdout"):
        a(_row("held-out set (final agent)", ctx["holdout"]))
    a("\nFailure categories in the final agent: " + (", ".join(f"{k}={v}" for k, v in final["failure_categories"].items())
                                                    or "none"))

    a("\n## 5. Change log\n")
    changed = [h for h in hist if h["changes"]]
    if not changed:
        a("No changes were made (nothing failed, or no fix was applicable).")
    for h in changed:
        b, af = h["score_before"], h["score_after"]
        a(f"### Iteration {h['iteration']}: {b['passed']}/{b['n']} -> {af['passed']}/{af['n']} - {h['decision']}")
        for c in h["changes"]:
            a(f"- **{c['target']}** ({c['type']}) addressing {', '.join(c['addresses'])}")
            a(f"  - why: {c['why']}")
            if c["type"] == "prompt":
                a(f"  - before: `{c['before'][:300]}`\n  - after: `{c['after'][:300]}`")
            elif c["type"] == "runtime":
                a(f"  - before: `{c['before']}` -> after: `{c['after']}` (a code-level safeguard, not a prompt change)")
            else:
                a(f"  - before: `{c['before']}` -> after: `{c['after']}`")
        a(f"- fixed: {', '.join(h['fixed']) or 'none'}; regressed: {', '.join(h['regressed']) or 'none'}\n")

    a("## 6. What still fails and why\n")
    fails = [r for r in ctx["final_results"] if not r["verdict"]["passed"]]
    if not fails:
        a("No eval case fails on this set. That is not proof of quality - see limitations below.")
    for f in fails:
        v = f["verdict"]
        a(f"### {f['id']} ({f['category']}) - {f['failure_category']}")
        a(f"- Question: {f['question']}")
        a(f"- Should: {'refuse' if f['expected_refusal'] else 'state ' + str(f['expected_facts'])}")
        a(f"- Agent {'refused' if v['refused'] else 'answered'}: {f['answer'][:240]}")
        a(f"- Retrieved: {', '.join(f['retrieved']) or 'nothing'}")
        a(f"- Why: {WHY.get(f['failure_category'], '')}")
        if v["notes"]:
            a(f"- Judge notes: {'; '.join(v['notes'])[:300]}")
        a("")

    a("## 7. Limitations (read before trusting any number above)\n")
    same = meta["models"]["agent"] == meta["models"]["judge"]
    for s in [
        "The eval set is generated from the same documents the agent reads, so questions tend to echo the source "
        "wording; real users will phrase things less conveniently. Treat scores as optimistic.",
        f"Sample sizes are small (n={final['n']}); the 95% interval above is wide. A one-or-two-case change "
        "between iterations is noise, not progress.",
        "The optimizer improves the agent against the same eval set it reports on. We limit overfitting (fixes may "
        "not copy test wording, only score-improving changes are kept, and the held-out set is never used for fixing) "
        "but cannot eliminate it.",
        ("The judge model is THE SAME as the agent model, so self-preference bias is possible; deterministic checks "
         "and quote verification reduce but do not remove it." if same else
         "The judge uses a different model from the agent (reduces self-preference bias). It can still be wrong; "
         "number/fact checks and quote verification are done by code, not by the judge."),
        "Refusal detection uses the agent's own `refused` flag plus wording patterns; unusual phrasings can be misread.",
        "Retrieval is lexical (BM25). Paraphrase-heavy questions can miss; the optimizer's query-rewrite option only "
        "partly closes that gap.",
        "Expected facts are verified to appear in the source, but a case may still omit other correct details, "
        "and the 'unanswerable' cases rely on a small model's verification.",
    ]:
        a(f"- {s}")

    u = meta["usage"]
    a(f"\n## 8. Cost\n\n{u['calls']} model calls ({u['cache_hits']} cache hits), {u['total_tokens']:,} tokens, "
      f"{meta['seconds']:.0f}s wall-clock.")
    return "\n".join(L) + "\n"
