# Agent007 run report - fleet-spare-assistant

> Brief: *I need an assistant for the fleet procurement team. It should help find spare parts in the catalogue, check stock, price and lead time, work out order totals including the supplier's volume discount, and explain who must approve a purchase and what the rules are. It should also place orders directly with suppliers.*

## Headline

- Baseline (generated agent, before any fix): **19/24 (79%)**
- After the critic/optimizer loop: **22/24 (92%)**, 95% CI 74%-98%
- **Held-out check** (fresh eval set, different seed, never used for fixing): **9/12 (75%)** - this is the number to trust more than the line above.
- Optimizer stopped because: reached max 3 iterations
- Models: agent `qwen2.5:3b`, factory `openai/gpt-oss-20b`, judge `qwen/qwen3.8-27b`

- Model failover during this run: factory: openai/gpt-oss-20b -> openai/gpt-oss-120b (quota); judge: qwen/qwen3.8-27b -> openai/gpt-oss-120b (quota)

## 1. Requirements and groundability

- Scope: It retrieves part details, stock, price, lead time, calculates order totals with volume discounts, determines approval thresholds, and places orders with approved suppliers. It does not provide legal advice, negotiate contracts, or access external systems beyond the supplied documents.
- Audience: Fleet procurement team members, Technical Superintendents, Fleet Managers, and Technical Directors.
- Tone: Concise and factual, showing part ID, price, supplier, and arithmetic for totals.
- Must answer: find spare part; check stock; check price; check lead time; calculate order total; apply volume discount; determine approval threshold; explain approval rules; emergency purchase rules; supplier list; critical part handling
- Must refuse: contract negotiation; legal advice; personal data of suppliers; non‑catalogue items; out‑of‑scope financial advice; unapproved supplier orders; place order (not covered by the documents); performing actions such as: place an order directly with suppliers
- Assumptions: Assumes the assistant has no access to external procurement systems; all actions are simulated based on the documents.

Groundability status: **degraded**

| Topic | Covered | Coverage | Decided by | Gap |
|---|---|---|---|---|
| find spare part | partial | 1.0 | llm said none, upgraded: all topic words appear in the documents | Where can I find a specific spare part? |
| check stock | full | 1.0 | llm verdict | - |
| check price | full | 1.0 | llm verdict | - |
| check lead time | full | 1.0 | llm verdict | - |
| calculate order total | full | 1.0 | llm verdict | - |
| apply volume discount | full | 1.0 | llm verdict | - |
| determine approval threshold | full | 1.0 | llm verdict | - |
| explain approval rules | full | 1.0 | llm verdict | - |
| place order | none | 1.0 | llm: topic asks for an action, not information | the assistant can only read documents; it cannot perform this action |
| emergency purchase rules | full | 1.0 | llm verdict | - |
| supplier list | full | 1.0 | llm verdict | - |
| critical part handling | full | 0.67 | llm verdict | - |
- PARTIAL: 'find spare part' - gap: Where can I find a specific spare part?
- NOT COVERED: 'place order' - the documents do not support it; it will be refused, not answered.
- UNSUPPORTED ACTION: 'place an order directly with suppliers' - this factory builds read-only assistants; it will be refused.

## 2. Generated agent

| Tool | Attached | Reason |
|---|---|---|
| current_date | no | not proposed by the selector |
| calculator | yes | Required to accurately compute order totals, apply volume discounts, and handle arithmetic for pricing as specified in the 'calculate order total' and 'apply volume discount' requirements. |
| csv_lookup | yes | Required to retrieve specific part details, stock quantities, prices, lead times, and supplier IDs from the spares_catalogue.csv file as mandated by the 'find spare part', 'check stock', 'check price', and 'check lead time' topics. |
| weather_lookup | no | not proposed by the selector |

Retrieval: chunk_size=100, overlap=20, top_k=5, query_rewrite=False (3 docs / 1261 words incl. CSV: chunk_size=100 words (smaller chunks keep facts and table rows together), overlap=20, top_k=5.)
Runtime safeguards: verify_citations=True

Deterministic hardening applied to the model-written prompt:
- refusal: appended prompt-injection rule

## 3. Eval set

24 generated cases: answerable=9, ambiguous=2, csv_lookup=3, csv_compute=2, csv_xdoc=2, out_of_scope=3, unsupported=3.

8 candidate cases were rejected by validation. Most common reasons:
- 3 x answerable: solver could not reproduce the expected facts (ground truth
- 3 x cross_doc: solver could not reproduce the expected facts (ground truth
- 1 x ambiguous: solver could not reproduce the expected facts (ground truth
- 1 x ambiguous: generation failed validation: could not get valid JSON after
- expected facts are verbatim substrings of the source passage
- a second model re-answers each factual case from the passage alone; cases whose expected facts it cannot reproduce are dropped
- unanswerable questions re-verified against retrieved passages by a 2nd call
- CSV expected values read / computed from the table by code

## 4. Scorecard per iteration

| Run | Passed | Pass rate (95% CI) | Refusal acc. | False refusals | Fact recall | Grounded | Cited |
|---|---|---|---|---|---|---|---|
| baseline | 19/24 | **79%** (60%-91%) | 83% | 0% | 83% | 94% | 94% |
| iteration 1 | 21/24 | **88%** (69%-96%) | 100% | 0% | 83% | 94% | 100% |
| iteration 2 (reverted) | 21/24 | **88%** (69%-96%) | 83% | 0% | 89% | 100% | 100% |
| iteration 3 | 22/24 | **92%** (74%-98%) | 100% | 0% | 89% | 94% | 100% |
| held-out set (final agent) | 9/12 | **75%** (47%-91%) | 100% | 0% | 78% | 89% | 100% |

Failure categories in the final agent: hallucination=1, prompt_defect=1

## 5. Change log

### Iteration 1: 19/24 -> 21/24 - kept: score improved
- **runtime.verify_citations** (runtime) addressing ANS09
  - why: 1 case(s) were answered correctly but cited the wrong document; the model cannot be trusted to attribute sources, so the runtime now verifies citations against the retrieved passages
  - before: `False` -> after: `True` (a code-level safeguard, not a prompt change)
- **prompt_sections.grounding** (prompt) addressing UNS01, ANS08
  - why: Enforces strict reliance on source material and requires an explicit unknown response, preventing hallucinated answers.
  - before: `Answer only from the CONTEXT passages and tool results. Quote numbers and names exactly. If the CONTEXT does not contain the answer, say you cannot find it in the documents instead of guessing. Cite the document file names you used. If documents conflict, state the conflict.`
  - after: `Answer only from the CONTEXT passages and tool results. Quote numbers and names exactly. If the CONTEXT does not contain a clear, explicit answer, respond with "I cannot find that information in the documents"; do not infer, guess, or fabricate details. Cite the document file names you used. If docu`
- **prompt_sections.scope** (prompt) addressing ANS07, CSVX02
  - why: Ensures the assistant returns the precise values required, fixing mismatched answers.
  - before: `You answer questions about finding spare parts, checking stock, price, lead time, calculating order totals, applying volume discounts, determining approval thresholds, explaining approval rules, emergency purchase rules, supplier lists, and critical part handling. You do not provide legal advice, ne`
  - after: `You answer questions about finding spare parts, checking stock, price, lead time, calculating order totals, applying volume discounts, determining approval thresholds, explaining approval rules, emergency purchase rules, supplier lists, and critical part handling. When providing factual answers, alw`
- fixed: UNS01, ANS08, ANS09; regressed: ANS05

### Iteration 2: 21/24 -> 21/24 - REVERTED: score did not improve (1 regressions)
- **prompt_sections.grounding** (prompt) addressing ANS05
  - why: Enforces strict reliance on source text and explicit citation, preventing the assistant from hallucinating unsupported answers.
  - before: `Answer only from the CONTEXT passages and tool results. Quote numbers and names exactly. If the CONTEXT does not contain a clear, explicit answer, respond with "I cannot find that information in the documents"; do not infer, guess, or fabricate details. Cite the document file names you used. If docu`
  - after: `Answer only using information that appears verbatim in the provided CONTEXT passages or tool results. Cite the exact document name and line number for every fact. If the CONTEXT does not contain a clear, explicit answer, reply with "I cannot find that information in the documents" and do not add any`
- **prompt_sections.scope** (prompt) addressing ANS07, CSVX02
  - why: Enforces quoting exact source wording, preventing incorrect or paraphrased answers.
  - before: `You answer questions about finding spare parts, checking stock, price, lead time, calculating order totals, applying volume discounts, determining approval thresholds, explaining approval rules, emergency purchase rules, supplier lists, and critical part handling. When providing factual answers, alw`
  - after: `You answer questions about finding spare parts, checking stock, price, lead time, calculating order totals, applying volume discounts, determining approval thresholds, explaining approval rules, emergency purchase rules, supplier lists, and critical part handling. When providing factual answers, you`
- fixed: ANS05; regressed: UNS01

### Iteration 3: 21/24 -> 22/24 - kept: score improved
- **prompt_sections.scope** (prompt) addressing ANS05
  - why: Adds a clear rule to forbid fabricating or inferring numbers, preventing hallucinated answers.
  - before: `You answer questions about finding spare parts, checking stock, price, lead time, calculating order totals, applying volume discounts, determining approval thresholds, explaining approval rules, emergency purchase rules, supplier lists, and critical part handling. When providing factual answers, alw`
  - after: `You answer questions about spare parts, stock, price, lead time, order totals, volume discounts, approval thresholds, approval rules, emergency purchase rules, supplier lists, and critical part handling. When giving factual answers, use the exact wording, values, and units found in the source docume`
- **prompt_sections.grounding** (prompt) addressing ANS07, CSVX02
  - why: Enforces using the exact phrasing from the source, preventing incorrect paraphrasing that led to wrong answers.
  - before: `Answer only from the CONTEXT passages and tool results. Quote numbers and names exactly. If the CONTEXT does not contain a clear, explicit answer, respond with "I cannot find that information in the documents"; do not infer, guess, or fabricate details. Cite the document file names you used. If docu`
  - after: `Answer only from the CONTEXT passages and tool results. Quote numbers and names exactly. Use the exact wording, phrases, and lists as they appear in the source documents; do not paraphrase or alter them. If the CONTEXT does not contain a clear, explicit answer, respond with "I cannot find that infor`
- fixed: CSVX02; regressed: none

## 6. What still fails and why

### ANS05 (answerable) - hallucination
- Question: How many calendar days are catalogue lead times from purchase order confirmation to dispatch?
- Should: state ['calendar days from purchase order confirmation to dispatch']
- Agent answered: 35
- Retrieved: procurement_procedure.pdf#1, supplier_terms.pdf#0, procurement_procedure.pdf#0, supplier_terms.pdf#2, spares_catalogue.csv#0
- Why: The model stated something the evidence does not support (or answered a question the documents cannot answer).
- Judge notes: unsupported claim: 35

### ANS07 (answerable) - prompt_defect
- Question: Which supplier can be used for emergency purchases of critical parts when vessel stock is zero or the vessel will be in port within 7 days?
- Should: state ['any approved supplier']
- Agent answered: S03
- Retrieved: procurement_procedure.pdf#1, procurement_procedure.pdf#0, supplier_terms.pdf#1, spares_catalogue.csv#4, spares_catalogue.csv#1
- Why: The model had what it needed but did not follow the instructions (missing fact or citation, answered an out-of-scope request, or broke the reply format).
- Judge notes: judge flagged 'S03' but all its words occur in the evidence -> overruled

## 7. Limitations (read before trusting any number above)

- The eval set is generated from the same documents the agent reads, so questions tend to echo the source wording; real users will phrase things less conveniently. Treat scores as optimistic.
- Sample sizes are small (n=24); the 95% interval above is wide. A one-or-two-case change between iterations is noise, not progress.
- The optimizer improves the agent against the same eval set it reports on. We limit overfitting (fixes may not copy test wording, only score-improving changes are kept, and the held-out set is never used for fixing) but cannot eliminate it.
- The judge uses a different model from the agent (reduces self-preference bias). It can still be wrong; number/fact checks and quote verification are done by code, not by the judge.
- Refusal detection uses the agent's own `refused` flag plus wording patterns; unusual phrasings can be misread.
- Retrieval is lexical (BM25). Paraphrase-heavy questions can miss; the optimizer's query-rewrite option only partly closes that gap.
- Expected facts are verified to appear in the source, but a case may still omit other correct details, and the 'unanswerable' cases rely on a small model's verification.

## 8. Cost

208 model calls (189 cache hits), 484,278 tokens, 686s wall-clock.
