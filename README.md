<div align="center">

# ForgeAI

### The agent that builds agents, and tells you where it fails.

Give it **a one-paragraph brief and a folder of documents**. It returns a **tested, grounded chat agent**
plus an honest report whose headline number comes from questions it never used for fixing.

**[Demo video](https://www.loom.com/share/b66b341d0d4f47fe8e03986568626a10)** &nbsp;|&nbsp; **[Live demo: browse, chat, commission your own (free tier, may take a minute to wake)](https://forgeai-9olz.onrender.com/)** &nbsp;|&nbsp; **[Latest report: runs/port/REPORT.md](runs/port/REPORT.md)**

![Edition front page](assets/screenshots/02-edition-front.jpg)

</div>

## At a glance

| | |
|---|---|
| **Input** | a brief (plain text) + documents (PDF, TXT, CSV) |
| **Output** | requirements, groundability verdict, agent definition, validated eval set, judged results, a logged repair loop, `REPORT.md` |
| **Agent under test** | `qwen2.5:3b`, local via Ollama (deliberately small, so failures are visible) |
| **Factory / judge** | `openai/gpt-oss-20b` / `qwen/qwen3.8-27b` on Groq, a different family from the agent |
| **Headline metric** | held-out pass rate on a fresh eval set (new seed), never used for fixing |
| **Tests** | 53 offline tests, no network or models needed |

## Results on four domains

| Run | Domain | First draft | After repair (tuned on it) | **Held-out (unseen)** |
|---|---|---|---|---|
| `runs/hr` | HR policies, 3 PDFs | 83% | 88% | **83%** (10/12) |
| `runs/spares` | Ship spares, CSV + supplier PDFs | 79% | 92% | **75%** (9/12) |
| `runs/port` | Port calls, CSV + live weather and date tools | 92% | 100% | **100%** (12/12) |
| `runs/unseen_it` | IT helpdesk, 2 PDFs + laptop CSV (cold run, brief unseen) | 90% | 90% | **88%** (7/8) |

The middle column is what the optimizer was allowed to see. The right column is the one to trust. With 12 questions the
95% intervals are wide (for example 12/12 is 76-100%, 7/8 is 53-98%), and the report says so.

## Architecture

```mermaid
flowchart TD
    A[/"Brief + documents"/] --> B["1. Intake interview<br/>max 5 questions, or --unattended assumptions"]
    B --> R[("requirements.yaml")]
    R --> C{"2. Groundability guard<br/>BM25 lexical gate + LLM verdict<br/>action detector, tool-served topics"}
    C -- "blocked" --> X[/"Stop: say what is missing"/]
    C -- "ok / degraded" --> D["3. Generator<br/>prompt sections, retrieval params,<br/>tools, output contract"]
    D --> AG[("agent.yaml")]
    D --> E["4. Eval-set generator<br/>verbatim facts, solver re-check,<br/>CSV values computed by code"]
    E --> ES[("eval_set.json, 20+ cases")]
    AG --> F["5. Judge<br/>deterministic checks first,<br/>pointwise LLM for the remainder"]
    ES --> F
    F --> G{"6. Critic / optimizer<br/>max 3 rounds"}
    G -- "pass count strictly improves" --> K["Keep change"]
    G -- "otherwise" --> V["Revert and log"]
    K --> F
    V --> F
    G --> H["7. Held-out check<br/>fresh set, new seed"]
    H --> O[/"REPORT.md + run folder"/]
    O --> U["Chat with the agent<br/>CLI or web UI"]
```

Everything is written to the run folder, so every decision can be audited afterwards.

### Where code overrules the LLM

```mermaid
flowchart LR
    subgraph LLM["LLM proposes"]
      l1["groundability verdict"]
      l2["tool list"]
      l3["eval questions"]
      l4["judge verdict"]
      l5["prompt patch"]
    end
    subgraph CODE["Code decides"]
      c1["BM25 gate, action regex"]
      c2["keyword + document check"]
      c3["verbatim substring, solver re-answer, computed CSV values"]
      c4["fact match, number check, evidence quote must exist"]
      c5["leak guards, keep only if score improves"]
    end
    l1 --> c1
    l2 --> c2
    l3 --> c3
    l4 --> c4
    l5 --> c5
```

## The web UI

Every run is an **edition**: the held-out number first, then seven tabs you can deep-link to.

| | |
|---|---|
| ![Newsstand](assets/screenshots/01-newsstand.jpg) | ![Guard](assets/screenshots/03-guard.jpg) |
| **Newsstand.** Every run with its held-out score. | **Guard.** What the documents can and cannot support, and the refused actions. |
| ![Instruments](assets/screenshots/04-instruments.jpg) | ![Repair loop](assets/screenshots/05-repair-loop.jpg) |
| **Instruments.** Which tools were chosen and why. | **Repair loop.** Kept and reverted changes, with the held-out line. |
| ![Examination](assets/screenshots/06-examination.jpg) | ![Corrections](assets/screenshots/07-corrections.jpg) |
| **Examination.** Every case, the answer, the evidence and the tool call. | **Corrections.** What still fails, stated plainly. |
| ![Commission](assets/screenshots/08-commission.jpg) | |
| **Commission.** Upload documents, write a brief, answer the interview, watch the job run live. | |

The UI also chats with any generated agent (retrieved passages, citations, tool calls) and can commission a new run from
uploaded documents with a live ticker and an interactive interview. Standard library only; it reads the same files the
CLI writes.

### Try it live

The [live demo](https://forgeai-9olz.onrender.com/) is the same app, hosted on Render's free tier. You can open any edition,
chat with its agent (retrieved passages, citations and tool calls shown), or **commission a new edition**: upload a PDF, TXT
or CSV, write a brief, answer the interview and watch the job ticker. Notes: the first visit may take about a minute to wake;
it runs on a shared demo key with a daily quota, so a busy day can abort a run (the factory says so loudly instead of
reporting a degraded score); on the hosted copy the agent under test is a Groq-hosted model instead of the local
`qwen2.5:3b`, so its scores can differ from the table above; commissioned runs are not kept across restarts.

In the tables, **guard: degraded** means the documents only partly cover the brief; the agent refuses the uncovered topics instead of guessing.

## Quick start (Windows or Linux)

```bash
pip install -r requirements.txt
cp .env.example .env            # add GROQ_API_KEY; .env is git-ignored
ollama pull qwen2.5:3b          # the small local model that is the agent under test
python -m forge ping            # checks the three model roles
python -m forge ui              # http://127.0.0.1:8765
python -m forge run --brief demos/hr/brief.txt --docs demos/hr/documents --out runs/hr --answers demos/hr/answers.yaml
python -m forge chat --agent runs/hr/agent.yaml --docs runs/hr/documents
python -m pytest -q             # offline test-suite
```

### Running an unseen brief (the review scenario)

```bash
python -m forge run --brief "<one paragraph>" --docs <folder> --out runs/unseen --unattended
```

`--unattended` answers the clarifying questions by stated assumption (recorded in `intake_qa.json` and the
report) instead of waiting for a human. Useful flags: `--cases 12 --holdout 0` for a faster run,
`--checkpoint` to pause so a person can edit `requirements.yaml`, `--token-budget N` to cap spend, and
`python -m forge eval` to re-run a saved eval set against an agent. Set `FORGE_CACHE=0` for a fully live run.
If a model hits its daily quota the factory fails over along a configured chain and, if all are exhausted, aborts
loudly (`ABORTED.txt`, exit code 3) instead of reporting a degraded score.

## Models

| Role | Model | Why |
|---|---|---|
| Agent under test | `qwen2.5:3b` via Ollama, on the laptop | A deliberately small model: weaknesses are visible and fixable, and the agent runs offline |
| Factory (requirements, generation, eval-set, critic) | `openai/gpt-oss-20b` on Groq | Strong enough to write prompts and cases |
| Judge | `qwen/qwen3.8-27b` on Groq | A different family from the agent (self-preference bias) and a separate rate-limit bucket |

Roles are routed per `.env` (`FORGE_BACKEND_<ROLE>`, `FORGE_MODEL_<ROLE>`). Any OpenAI-compatible backend works.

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
| `runs/port` | Port-call planning with live date and weather | `csv_lookup`, `current_date`, `weather_lookup` | Run cold and unattended as a rehearsal for the unseen brief |
| `demos/unseen_it` | IT helpdesk over two policy PDFs and a laptop CSV | chosen by the factory | Brief and documents only: the cold run shown in the video |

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
forge/            the factory (config, llm, docs, retrieval, tools, intake, groundability, generator,
                  evalgen, judge, optimizer, report, pipeline, chat, cli) and forge/prompts/*.md
demos/            briefs, interview answers and documents for the three demos
runs/             committed artifacts of the demo runs
scripts/          builds the synthetic demo documents (needs reportlab)
forge/ui/         the web UI (standard-library server + static front end)
tests/            53 offline tests (mock LLM), including regression tests for every bug found on real runs
```
