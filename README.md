# Agent007 - the agent that builds agents

Agent007 takes **a one-paragraph brief and a folder of documents** and produces a **tested, grounded chat agent**:
a requirements doc, a groundability verdict, an agent definition, a generated and validated eval set, an
independent judge, a critic/optimizer loop that fixes the agent in logged, targeted steps, and an honest report.

```
brief + documents
   |
   v
[1] intake interview (<=5 questions) --> requirements.yaml
[2] groundability guard              --> can the documents support this brief? (ok / degraded / blocked)
[3] generator                        --> agent.yaml (prompt sections, retrieval params, tools, output contract)
[4] eval-set generator               --> eval_set.json (>=20 validated cases)
[5] judge   --> verdicts + failure classes  \
[6] critic/optimizer (max 3 iterations)     / targeted, logged fixes; a change is kept only if the score improves
[7] held-out check + REPORT.md
   |
   v
python -m agent007 chat --agent runs/<x>/agent.yaml --docs runs/<x>/documents
```

Everything the factory does is written to the run folder, so each run can be audited after the fact.

## Quick start (Windows or Linux)

```bash
pip install -r requirements.txt
cp .env.example .env            # add GROQ_API_KEY; .env is git-ignored
ollama pull qwen2.5:3b          # the small local model that is the agent under test
python -m agent007 ping            # checks the three model roles
python -m agent007 run --brief demos/hr/brief.txt --docs demos/hr/documents --out runs/hr --answers demos/hr/answers.yaml
python -m agent007 chat --agent runs/hr/agent.yaml --docs runs/hr/documents
python -m pytest -q             # offline test-suite, no network or models needed
```

### Web UI

```bash
python -m agent007 ui          # http://127.0.0.1:8765, standard library only, localhost only
```

A newspaper-style front end over the run artifacts: every run is an "edition" with the held-out score first and seven
tabs (brief, groundability guard, tools, repair loop, every eval case with its evidence, remaining failures, models and
cost). It also chats with any generated agent (showing retrieved passages, citations and tool calls), and can commission
a new run from uploaded documents with a live progress ticker and an interactive interview. It reads the same files the
CLI writes; nothing is hidden behind it.

### Running an unseen brief (the review scenario)

```bash
python -m agent007 run --brief "<one paragraph>" --docs <folder> --out runs/unseen --unattended
```

`--unattended` answers the clarifying questions by stated assumption (recorded in `intake_qa.json` and the
report) instead of waiting for a human. Useful flags: `--cases 12 --holdout 0` for a faster run,
`--checkpoint` to pause so a person can edit `requirements.yaml`, `--token-budget N` to cap spend, and
`python -m agent007 eval` to re-run a saved eval set against an agent (regression mode).
Set `AGENT007_CACHE=0` to disable the on-disk response cache for a fully live run.

## Models

| Role | Model | Why |
|---|---|---|
| Agent under test | `qwen2.5:3b` via Ollama, on the laptop | A deliberately small model: weaknesses are visible and fixable, and the agent runs offline |
| Factory (requirements, generation, eval-set, critic) | `openai/gpt-oss-20b` on Groq | Strong enough to write prompts and cases |
| Judge | `qwen/qwen3.8-27b` on Groq | A different family from the agent (self-preference bias) and a separate rate-limit bucket |

Roles are routed per `.env` (`AGENT007_BACKEND_<ROLE>`, `AGENT007_MODEL_<ROLE>`). Any OpenAI-compatible backend works.

## Design decisions

**Deterministic code wherever possible; the LLM only for what needs language.** The interesting failure mode of
an agent factory is an LLM that agrees with itself. So the factory puts a code check in front of or behind every LLM
decision:

- **Groundability guard.** A lexical gate (stemmed BM25 overlap) runs before the LLM verdict, an LLM "yes" with weak
  overlap is downgraded, topics that ask for an *action* (place, send, approve, book...) are detected and refused
  because the factory builds read-only assistants, and topics served by a tool (live weather, today's date) are
  recognised as such. Uncovered topics become explicit refusals in the agent; a brief the documents mostly cannot
  support is blocked.
- **Tool selection.** The LLM proposes tools; code checks each against the brief (keywords), the documents (a CSV tool
  needs a CSV) and a justification. Every decision is written to `tool_decisions.json`. Weather is only ever attached
  to a brief that asks for it.
- **Eval-set generation.** Expected facts must be verbatim substrings of the source passage and at most 10 words.
  A second model re-answers each factual case from the passage alone; cases whose facts it cannot reproduce are dropped
  (so a wrong ground truth is not blamed on the agent). Unanswerable questions are re-verified. CSV expected values
  are computed by code, never written by an LLM. Rejected cases and the reasons are listed in the report.
- **Mix.** Answerable, ambiguous, cross-document, CSV lookup / compute / cross-document, tool-data (live date and
  weather), out-of-scope and unsupported (in-domain but not in the documents) cases.

### The judge and its bias defenses

- **Verdicts are pointwise** (one answer judged against its own expected facts), so there is no position bias and no
  length-comparison bias.
- **Deterministic checks decide first:** refusal behaviour, expected facts (numbers are decisive), numbers in the answer
  that are not in the retrieved context, and the citation. The LLM only judges the fuzzy remainder.
- **The LLM cannot wave an answer through.** Its "supported" verdict must include an evidence quote, and code verifies
  the quote is in the context. Its "unsupported" flags are overruled if every word of the claim appears in the evidence.
- **Judge model is a different family from the agent**, which limits self-preference.
- **Tool cases are judged on behaviour:** the tool was called, it succeeded, and the answer reflects its result.
- Each failure is classified by rule into `retrieval_miss`, `prompt_defect`, `hallucination` or `wrong_refusal`, and the
  scorecard reports Wilson 95% intervals.

### The critic / optimizer loop

- The classification picks the *kind* of fix: retrieval parameters (top_k, chunk size, query rewrite), a runtime
  safeguard (citation verification), or a patch of **one** prompt section.
- Guards stop the critic from cheating: an n-gram leak guard and an expected-fact leak guard (no test answers pasted into
  the prompt), an imported-vocabulary guard (no overfitting to test wording) and refusal-topic preservation.
- **A change is kept only if the pass count strictly improves**, otherwise it is reverted and logged as reverted.
  The loop stops after 3 iterations, after two non-improving iterations, or on a token budget.
- Every iteration is saved (`agent.v0.yaml` ... `agent.vN.yaml`, `iteration_*.json`, `iterations.json`).

### Honest reporting

`REPORT.md` leads with the **held-out score**: a fresh eval set with a different seed, never used for fixing. It also
lists the change log (including reverted changes), remaining failures with explanations, limitations and the cost.

## What a run produces (`runs/<name>/`)

`requirements.yaml`, `intake_qa.json`, `groundability.json`, `tool_decisions.json`, `agent.v0..vN.yaml`, `agent.yaml`
(final), `eval_set.json`, `eval_set_holdout.json`, `iteration_*.json`, `iterations.json`, `holdout_results.json`,
`scorecard.json`, `run_meta.json`, `documents/`, and `REPORT.md`.

## Demo runs (all artifacts committed)

| Run | Brief | Tools the factory chose | Notes |
|---|---|---|---|
| `runs/hr` | HR policy assistant over 3 PDFs | none | Pure retrieval; refusals and groundability |
| `runs/spares` | Ship-spares procurement over a CSV catalogue + supplier PDFs | `csv_lookup`, `calculator` | The brief also asks to *place orders*: the guard flags that as an unsupported action |
| `runs/port` | Port-call planning with live date and weather | `csv_lookup`, `current_date`, `weather_lookup` | Run cold, unattended, as a rehearsal for the unseen brief |
| `demos/unseen_it` | IT helpdesk over two policy PDFs and a laptop CSV | chosen by the factory | Brief and documents only: a fourth domain kept for the on-camera cold run |

Scores are in each run's `REPORT.md` (headline = held-out).

## Limitations (stated plainly)

- The eval set is generated from the same documents the agent uses, with small n (about 24 cases, 12 held-out), so the
  intervals are wide. The held-out set reduces, but does not remove, tuning toward the generator's style.
- The agent under test is a 3B model. Several remaining failures are genuine small-model weaknesses (reading the wrong
  table column, confusing a CSV field with a policy rule); the loop fixes what prompts and retrieval can fix, no more.
- Retrieval is lexical BM25 (stemmed). It is transparent and needs no embedding model, but it can miss paraphrases.
- Refusal detection combines the agent's own flag with a regex over refusal wording.
- The factory builds read-only assistants. Briefs that ask for actions are refused by design.
- Live tools (weather) depend on the network; if the service is unavailable the judge expects a graceful message.
- Documents supported: PDF, text, CSV. Scanned PDFs (no text layer) are not OCR'd.

## Repository map

```
agent007/            the factory (config, llm, docs, retrieval, tools, intake, groundability, generator,
                  evalgen, judge, optimizer, report, pipeline, chat, cli) and agent007/prompts/*.md
demos/            briefs, interview answers and documents for the three demos
runs/             committed artifacts of the demo runs
scripts/          builds the synthetic demo documents (needs reportlab)
agent007/ui/      the web UI (standard-library server + static front end)
tests/            51 offline tests (mock LLM), including regression tests for every bug found on real runs
```
