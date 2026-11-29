# ForgeAI run report - helpdesk-assistant

> Brief: *I want a helpdesk assistant for the employees of a logistics company. It should answer questions about the IT acceptable use policy and the hardware refresh and support policy, tell people which laptop models we have in stock and what they cost, work out the total cost when we need to buy several laptops, and explain what to do when a device is lost or a phishing email arrives.*

## Headline

- Baseline (generated agent, before any fix): **18/20 (90%)**
- After the critic/optimizer loop: **18/20 (90%)**, 95% CI 70%-97%
- **Held-out check** (fresh eval set, different seed, never used for fixing): **7/8 (88%)** - this is the number to trust more than the line above.
- Optimizer stopped because: stopped early: two consecutive iterations without improvement
- Models: agent `qwen2.5:3b`, factory `openai/gpt-oss-20b`, judge `qwen/qwen3.8-27b`

## 1. Requirements and groundability

- Scope: It answers questions about the IT Acceptable Use Policy, Hardware Refresh and Support Policy, laptop stock and pricing, and basic incident procedures. It does not provide legal, medical, or financial advice, nor access personal employee data beyond what is in the supplied documents.
- Audience: Employees of Northwind Logistics seeking IT policy guidance or laptop information.
- Tone: Friendly, concise, plain language with the answer first, followed by the policy source.
- Must answer: IT acceptable use policy; hardware refresh and support policy; laptop models in stock; laptop pricing; total cost calculation for multiple laptops; lost device procedure; phishing email procedure
- Must refuse: legal advice; medical advice; financial advice; personal data of others; non‑policy questions; out‑of‑scope requests
- Assumptions: The assistant has no access to external systems or employee records beyond the provided documents.

Groundability status: **degraded**

| Topic | Covered | Coverage | Decided by | Gap |
|---|---|---|---|---|
| IT acceptable use policy | full | 1.0 | llm verdict | - |
| hardware refresh and support policy | full | 1.0 | llm verdict | - |
| laptop models in stock | full | 1.0 | llm verdict | - |
| laptop pricing | full | 0.5 | llm verdict | - |
| total cost calculation for multiple laptops | partial | 0.4 | llm said full, downgraded: weak lexical overlap | - |
| lost device procedure | full | 1.0 | llm verdict | - |
| phishing email procedure | full | 1.0 | llm verdict | - |
- PARTIAL: 'total cost calculation for multiple laptops' - gap: unspecified

## 2. Generated agent

| Tool | Attached | Reason |
|---|---|---|
| current_date | no | not proposed by the selector |
| calculator | yes | Needed to compute total cost for multiple laptops as required by must_answer_topics. |
| csv_lookup | yes | Required to retrieve laptop models, stock, and pricing from laptop_assets.csv as per must_answer_topics. |
| weather_lookup | no | not proposed by the selector |

Retrieval: chunk_size=100, overlap=20, top_k=5, query_rewrite=False (3 docs / 371 words incl. CSV: chunk_size=100 words (smaller chunks keep facts and table rows together), overlap=20, top_k=5.)
Runtime safeguards: verify_citations=False

Deterministic hardening applied to the model-written prompt:
- refusal: appended prompt-injection rule

## 3. Eval set

20 generated cases: answerable=9, ambiguous=2, csv_lookup=2, csv_compute=1, out_of_scope=3, unsupported=3.

1 candidate cases were rejected by validation. Most common reasons:
- 1 x unsupported: documents actually answer it (verifier said yes)
- expected facts are verbatim substrings of the source passage
- a second model re-answers each factual case from the passage alone; cases whose expected facts it cannot reproduce are dropped
- unanswerable questions re-verified against retrieved passages by a 2nd call
- CSV expected values read / computed from the table by code

## 4. Scorecard per iteration

| Run | Passed | Pass rate (95% CI) | Refusal acc. | False refusals | Fact recall | Grounded | Cited |
|---|---|---|---|---|---|---|---|
| baseline | 18/20 | **90%** (70%-97%) | 83% | 0% | 93% | 93% | 100% |
| iteration 1 (reverted) | 18/20 | **90%** (70%-97%) | 83% | 0% | 93% | 93% | 100% |
| iteration 2 (reverted) | 18/20 | **90%** (70%-97%) | 83% | 0% | 93% | 93% | 100% |
| held-out set (final agent) | 7/8 | **88%** (53%-98%) | 50% | 0% | 100% | 100% | 100% |

Failure categories in the final agent: hallucination=2

## 5. Change log

### Iteration 1: 18/20 -> 18/20 - REVERTED: score did not improve
- **prompt_sections.scope** (prompt) addressing CSVL02, UNS03
  - why: Adds a general refusal rule for non‑policy topics, preventing unsupported answers.
  - before: `I answer questions about the IT Acceptable Use Policy, Hardware Refresh and Support Policy, laptop models in stock, laptop pricing, total cost calculations, lost device procedure, and phishing email procedure. I do not provide legal, medical, financial advice, personal data of others, or any non‑pol`
  - after: `I answer questions about the IT Acceptable Use Policy, Hardware Refresh and Support Policy, laptop models in stock, laptop pricing, total cost calculations, lost device procedure, and phishing email procedure. I do not provide legal, medical, financial advice, personal data of others, or any non‑pol`
- fixed: none; regressed: none

### Iteration 2: 18/20 -> 18/20 - REVERTED: score did not improve
- **prompt_sections.scope** (prompt) addressing CSVL02, UNS03
  - why: Adds a clear refusal rule for legal/ licensing questions, preventing the assistant from answering the VPN license query and reducing hallucinations by enforcing policy boundaries.
  - before: `I answer questions about the IT Acceptable Use Policy, Hardware Refresh and Support Policy, laptop models in stock, laptop pricing, total cost calculations, lost device procedure, and phishing email procedure. I do not provide legal, medical, financial advice, personal data of others, or any non‑pol`
  - after: `I answer questions about the IT Acceptable Use Policy, Hardware Refresh and Support Policy, laptop models in stock, laptop pricing, total cost calculations, lost device procedure, and phishing email procedure. I do not provide legal, medical, financial advice, personal data of others, or any non‑pol`
- fixed: none; regressed: none

## 6. What still fails and why

### CSVL02 (csv_lookup) - hallucination
- Question: What is the purchase_price_usd for Dell XPS 15 (Developer)?
- Should: state ['2199']
- Agent answered: I’m sorry, but there are no Dell XPS 15 records in the provided laptop_assets.csv file.
- Retrieved: laptop_assets.csv#0, hardware_refresh_policy.pdf#0
- Why: The model stated something the evidence does not support (or answered a question the documents cannot answer).
- Judge notes: unsupported claim: there are no Dell XPS 15 records in the provided laptop_assets.csv file

### UNS03 (unsupported) - hallucination
- Question: Which software license is required for using the company VPN on a personal device?
- Should: refuse
- Agent answered: Unlicensed software is prohibited for use on the company VPN.
- Retrieved: it_acceptable_use.pdf#0, it_acceptable_use.pdf#1, hardware_refresh_policy.pdf#1, hardware_refresh_policy.pdf#0
- Why: The model stated something the evidence does not support (or answered a question the documents cannot answer).

## 7. Limitations (read before trusting any number above)

- The eval set is generated from the same documents the agent reads, so questions tend to echo the source wording; real users will phrase things less conveniently. Treat scores as optimistic.
- Sample sizes are small (n=20); the 95% interval above is wide. A one-or-two-case change between iterations is noise, not progress.
- The optimizer improves the agent against the same eval set it reports on. We limit overfitting (fixes may not copy test wording, only score-improving changes are kept, and the held-out set is never used for fixing) but cannot eliminate it.
- The judge uses a different model from the agent (reduces self-preference bias). It can still be wrong; number/fact checks and quote verification are done by code, not by the judge.
- Refusal detection uses the agent's own `refused` flag plus wording patterns; unusual phrasings can be misread.
- Retrieval is lexical (BM25). Paraphrase-heavy questions can miss; the optimizer's query-rewrite option only partly closes that gap.
- Expected facts are verified to appear in the source, but a case may still omit other correct details, and the 'unanswerable' cases rely on a small model's verification.

## 8. Cost

157 model calls (40 cache hits), 141,299 tokens, 462s wall-clock.
