# ForgeAI run report - fleet-spare-assistant

> Brief: *I need an assistant for the fleet procurement team. It should help find spare parts in the catalogue, check stock, price and lead time, work out order totals including the supplier's volume discount, and explain who must approve a purchase and what the rules are. It should also place orders directly with suppliers.*

## Headline

- Baseline (generated agent, before any fix): **17/24 (71%)**
- After the critic/optimizer loop: **17/24 (71%)**, 95% CI 51%-85%
- **Held-out check** (fresh eval set, different seed, never used for fixing): **10/12 (83%)** - this is the number to trust more than the line above.
- Optimizer stopped because: stopped early: two consecutive iterations without improvement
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
Runtime safeguards: verify_citations=False

Deterministic hardening applied to the model-written prompt:
- refusal: appended prompt-injection rule

## 3. Eval set

24 generated cases: answerable=9, ambiguous=2, csv_lookup=3, csv_compute=2, csv_xdoc=2, out_of_scope=3, unsupported=3.

13 candidate cases were rejected by validation. Most common reasons:
- 5 x csv_compute: near-duplicate question
- 3 x answerable: solver could not reproduce the expected facts (ground truth
- 3 x cross_doc: solver could not reproduce the expected facts (ground truth
- 2 x ambiguous: solver could not reproduce the expected facts (ground truth
- expected facts are verbatim substrings of the source passage
- a second model re-answers each factual case from the passage alone; cases whose expected facts it cannot reproduce are dropped
- unanswerable questions re-verified against retrieved passages by a 2nd call
- CSV expected values read / computed from the table by code

## 4. Scorecard per iteration

| Run | Passed | Pass rate (95% CI) | Refusal acc. | False refusals | Fact recall | Grounded | Cited |
|---|---|---|---|---|---|---|---|
| baseline | 17/24 | **71%** (51%-85%) | 100% | 0% | 75% | 88% | 94% |
| iteration 1 (reverted) | 13/24 | **54%** (35%-72%) | 100% | 22% | 57% | 86% | 100% |
| iteration 2 (reverted) | 17/24 | **71%** (51%-85%) | 100% | 0% | 61% | 83% | 100% |
| held-out set (final agent) | 10/12 | **83%** (55%-95%) | 100% | 0% | 80% | 90% | 100% |

Failure categories in the final agent: prompt_defect=5, retrieval_miss=1, hallucination=1

## 5. Change log

### Iteration 1: 17/24 -> 13/24 - REVERTED: score did not improve (5 regressions)
- **runtime.verify_citations** (runtime) addressing ANS09
  - why: 1 case(s) were answered correctly but cited the wrong document; the model cannot be trusted to attribute sources, so the runtime now verifies citations against the retrieved passages
  - before: `False` -> after: `True` (a code-level safeguard, not a prompt change)
- **retrieval.chunk_size** (retrieval) addressing CSVC02
  - why: 1 expected fact(s) are split across chunk boundaries; larger chunks keep them together
  - before: `100` -> after: `160`
- **prompt_sections.grounding** (prompt) addressing ANS08
  - why: Adds an explicit rule to prohibit inference, preventing hallucinated answers.
  - before: `Answer only from the CONTEXT passages and tool results. Quote numbers and names exactly. If the CONTEXT does not contain the answer, say you cannot find it in the documents instead of guessing. Cite the document file names you used. If documents conflict, state the conflict.`
  - after: `Answer only from the CONTEXT passages and tool results. Quote numbers and names exactly. If the CONTEXT does not contain the answer, say you cannot find it in the documents instead of guessing. Do not infer, assume, or fabricate any information that is not explicitly stated in the provided sources. `
- **prompt_sections.scope** (prompt) addressing ANS07, CSVL03, CSVX01, CSVX02
  - why: Enforces grounding in the context and exact factual answers, preventing missing or incorrect values and format issues.
  - before: `You answer questions about finding spare parts, checking stock, price, lead time, calculating order totals, applying volume discounts, determining approval thresholds, explaining approval rules, emergency purchase rules, supplier lists, and critical part handling. You do not provide legal advice, ne`
  - after: `You answer questions about spare parts, stock levels, pricing, lead times, order totals, volume discounts, approval thresholds, approval rules, emergency purchase rules, supplier lists, and critical part handling. All responses must be directly grounded in the provided documents: provide exact value`
- fixed: ANS08; regressed: ANS01, ANS05, CSVL01, CSVL02, CSVC01

### Iteration 2: 17/24 -> 17/24 - REVERTED: score did not improve (1 regressions)
- **runtime.verify_citations** (runtime) addressing ANS09
  - why: 1 case(s) were answered correctly but cited the wrong document; the model cannot be trusted to attribute sources, so the runtime now verifies citations against the retrieved passages
  - before: `False` -> after: `True` (a code-level safeguard, not a prompt change)
- **prompt_sections.scope** (prompt) addressing ANS08
  - why: Forces the model to refuse to guess when information is missing, preventing hallucinated answers.
  - before: `You answer questions about finding spare parts, checking stock, price, lead time, calculating order totals, applying volume discounts, determining approval thresholds, explaining approval rules, emergency purchase rules, supplier lists, and critical part handling. You do not provide legal advice, ne`
  - after: `You answer only questions that are directly addressed in the provided CONTEXT passages and tool results. If the answer is not explicitly stated, respond that you cannot find it in the documents. Do not infer or fabricate information. Your topics remain spare parts, stock, pricing, lead times, order `
- **prompt_sections.tone** (prompt) addressing ANS07, CSVL03, CSVX01, CSVX02
  - why: Enforces proper JSON output and citation, fixing format and grounding errors.
  - before: `Concise and factual, showing part ID, price, supplier, and arithmetic for totals. Keep answers to 2–6 sentences.`
  - after: `Provide answers in valid JSON format only. Each response must be a single JSON object containing the required fields (e.g., "answer", "citations"). Keep the content concise (2–6 sentences) and factual, showing part ID, price, supplier, and arithmetic for totals where applicable. Cite document file n`
- fixed: ANS09; regressed: CSVC01

## 6. What still fails and why

### ANS07 (answerable) - prompt_defect
- Question: Which supplier can be used for emergency purchases of critical parts when vessel stock is zero or the vessel will be in port within 7 days?
- Should: state ['any approved supplier']
- Agent answered: S03 and S01 can be used for emergency purchases of critical parts when vessel stock is zero or the vessel will be in port within 7 days.
- Retrieved: procurement_procedure.pdf#1, procurement_procedure.pdf#0, supplier_terms.pdf#1, spares_catalogue.csv#4, spares_catalogue.csv#1
- Why: The model had what it needed but did not follow the instructions (missing fact or citation, answered an out-of-scope request, or broke the reply format).

### CSVL03 (csv_lookup) - prompt_defect
- Question: What is the stock_qty for SP-1013?
- Should: state ['13']
- Agent answered: 0
- Retrieved: spares_catalogue.csv#1, spares_catalogue.csv#2, spares_catalogue.csv#4, spares_catalogue.csv#6, spares_catalogue.csv#5
- Why: The model had what it needed but did not follow the instructions (missing fact or citation, answered an out-of-scope request, or broke the reply format).
- Judge notes: judge flagged 'stock_qty for SP-1013 is 0' but all its words occur in the evidence -> overruled

### CSVC02 (csv_compute) - retrieval_miss
- Question: What is the total cost in USD for 20 units of SP-1030 (Immersion suit) based on the unit_price_usd column?
- Should: state ['7040.20']
- Agent answered: 6520.22
- Retrieved: spares_catalogue.csv#4, spares_catalogue.csv#0, spares_catalogue.csv#1, spares_catalogue.csv#6, spares_catalogue.csv#2
- Why: The facts needed were not in the passages shown to the model, so no prompt can fix this; only retrieval settings or a better retriever can.
- Judge notes: unsupported claim: The total cost for 20 units is 6520.22 USD

### CSVX01 (csv_xdoc) - prompt_defect
- Question: What are the payment terms for part SP-1042 Air compressor valve plate?
- Should: state ['Payment terms are Net 30 days']
- Agent answered: 
- Retrieved: spares_catalogue.csv#6, spares_catalogue.csv#1, supplier_terms.pdf#0, supplier_terms.pdf#2, supplier_terms.pdf#3
- Why: The model had what it needed but did not follow the instructions (missing fact or citation, answered an out-of-scope request, or broke the reply format).
- Judge notes: contract failure: tool loop did not produce an answer

### CSVX02 (csv_xdoc) - prompt_defect
- Question: What are the payment terms for part SP-1036 Crane hydraulic cylinder?
- Should: state ['Payment terms are Net 30 days']
- Agent answered: 
- Retrieved: spares_catalogue.csv#5, supplier_terms.pdf#0, supplier_terms.pdf#2, supplier_terms.pdf#3, supplier_terms.pdf#1
- Why: The model had what it needed but did not follow the instructions (missing fact or citation, answered an out-of-scope request, or broke the reply format).
- Judge notes: contract failure: tool loop did not produce an answer

### ANS08 (answerable) - hallucination
- Question: What is the warranty period for items supplied?
- Should: state ['24 months']
- Agent answered: The warranty period for items supplied is 12 months for S02 and S05 suppliers, and 6 months for S04 supplier.
- Retrieved: supplier_terms.pdf#2, supplier_terms.pdf#3, supplier_terms.pdf#1, procurement_procedure.pdf#1
- Why: The model stated something the evidence does not support (or answered a question the documents cannot answer).
- Judge notes: unsupported claim: The warranty period is 12 months for S02 and 6 months for S04, which contradicts the evidence.

### ANS09 (answerable) - prompt_defect
- Question: How long are the quoted prices valid from the quotation date?
- Should: state ['90 days']
- Agent answered: The quoted prices in the spares catalogue are valid for 90 days from the quotation date.
- Retrieved: supplier_terms.pdf#0, spares_catalogue.csv#1, spares_catalogue.csv#4, spares_catalogue.csv#6, spares_catalogue.csv#2
- Why: The model had what it needed but did not follow the instructions (missing fact or citation, answered an out-of-scope request, or broke the reply format).

## 7. Limitations (read before trusting any number above)

- The eval set is generated from the same documents the agent reads, so questions tend to echo the source wording; real users will phrase things less conveniently. Treat scores as optimistic.
- Sample sizes are small (n=24); the 95% interval above is wide. A one-or-two-case change between iterations is noise, not progress.
- The optimizer improves the agent against the same eval set it reports on. We limit overfitting (fixes may not copy test wording, only score-improving changes are kept, and the held-out set is never used for fixing) but cannot eliminate it.
- The judge uses a different model from the agent (reduces self-preference bias). It can still be wrong; number/fact checks and quote verification are done by code, not by the judge.
- Refusal detection uses the agent's own `refused` flag plus wording patterns; unusual phrasings can be misread.
- Retrieval is lexical (BM25). Paraphrase-heavy questions can miss; the optimizer's query-rewrite option only partly closes that gap.
- Expected facts are verified to appear in the source, but a case may still omit other correct details, and the 'unanswerable' cases rely on a small model's verification.

## 8. Cost

246 model calls (60 cache hits), 339,638 tokens, 1184s wall-clock.
