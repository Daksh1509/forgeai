# ForgeAI run report - fleet-spare-assistant

> Brief: *I need an assistant for the fleet procurement team. It should help find spare parts in the catalogue, check stock, price and lead time, work out order totals including the supplier's volume discount, and explain who must approve a purchase and what the rules are. It should also place orders directly with suppliers.*

## Headline

- Baseline (generated agent, before any fix): **6/7 (86%)**
- After the critic/optimizer loop: **6/7 (86%)**, 95% CI 49%-97%
- **Held-out check** (fresh eval set, different seed, never used for fixing): **4/5 (80%)** - this is the number to trust more than the line above.
- Optimizer stopped because: no applicable fix for the remaining failures
- Models: agent `qwen2.5:3b`, factory `openai/gpt-oss-20b`, judge `qwen/qwen3.8-27b`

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
| emergency purchase rules | partial | 1.0 | llm failed -> conservative partial | could not verify coverage |
| supplier list | partial | 1.0 | llm failed -> conservative partial | could not verify coverage |
| critical part handling | partial | 0.67 | llm failed -> conservative partial | could not verify coverage |
- PARTIAL: 'find spare part' - gap: Where can I find a specific spare part?
- NOT COVERED: 'place order' - the documents do not support it; it will be refused, not answered.
- PARTIAL: 'emergency purchase rules' - gap: could not verify coverage
- PARTIAL: 'supplier list' - gap: could not verify coverage
- PARTIAL: 'critical part handling' - gap: could not verify coverage
- UNSUPPORTED ACTION: 'place an order directly with suppliers' - this factory builds read-only assistants; it will be refused.

## 2. Generated agent

| Tool | Attached | Reason |
|---|---|---|
| current_date | no | not proposed by the selector |
| calculator | no | not proposed by the selector |
| csv_lookup | no | not proposed by the selector |
| weather_lookup | no | not proposed by the selector |

Retrieval: chunk_size=100, overlap=20, top_k=5, query_rewrite=False (3 docs / 1261 words incl. CSV: chunk_size=100 words (smaller chunks keep facts and table rows together), overlap=20, top_k=5.)
Runtime safeguards: verify_citations=False

Deterministic hardening applied to the model-written prompt:
- refusal: appended prompt-injection rule

## 3. Eval set

7 generated cases: csv_lookup=3, csv_compute=2, csv_xdoc=2.

**WARNING: fewer than the 20 required cases survived validation** - see the rejection reasons below.

182 candidate cases were rejected by validation. Most common reasons:
- 131 x answerable: generation failed validation: RATE LIMIT on openai/gpt-oss-2
- 20 x csv_xdoc: generation failed validation: RATE LIMIT on openai/gpt-oss-2
- 18 x ambiguous: generation failed validation: RATE LIMIT on openai/gpt-oss-2
- 4 x csv: LLM phrasing failed validation; used template
- 3 x cross_doc: generation failed validation: RATE LIMIT on openai/gpt-oss-2
- expected facts are verbatim substrings of the source passage
- a second model re-answers each factual case from the passage alone; cases whose expected facts it cannot reproduce are dropped
- unanswerable questions re-verified against retrieved passages by a 2nd call
- CSV expected values read / computed from the table by code

## 4. Scorecard per iteration

| Run | Passed | Pass rate (95% CI) | Refusal acc. | False refusals | Fact recall | Grounded | Cited |
|---|---|---|---|---|---|---|---|
| baseline | 6/7 | **86%** (49%-97%) | n/a | 0% | 86% | 100% | 100% |
| held-out set (final agent) | 4/5 | **80%** (38%-96%) | n/a | 0% | 80% | 100% | 100% |

Failure categories in the final agent: prompt_defect=1

## 5. Change log

No changes were made (nothing failed, or no fix was applicable).
## 6. What still fails and why

### CSVX01 (csv_xdoc) - prompt_defect
- Question: What are the payment terms for part SP-1013 Bilge pump motor 7.5kW?
- Should: state ['Net 30 days']
- Agent answered: The payment terms for part SP-1013 Bilge pump motor 7.5kW are Net 7 days, with a 2% expedite fee for orders over US$1457.85.
- Retrieved: spares_catalogue.csv#1, spares_catalogue.csv#2, supplier_terms.pdf#0, supplier_terms.pdf#2, supplier_terms.pdf#3
- Why: The model had what it needed but did not follow the instructions (missing fact or citation, answered an out-of-scope request, or broke the reply format).
- Judge notes: judge flagged 'The payment terms are Net 7 days, with a 2% expedite fee for' but all its words occur in the evidence -> overruled

## 7. Limitations (read before trusting any number above)

- The eval set is generated from the same documents the agent reads, so questions tend to echo the source wording; real users will phrase things less conveniently. Treat scores as optimistic.
- Sample sizes are small (n=7); the 95% interval above is wide. A one-or-two-case change between iterations is noise, not progress.
- The optimizer improves the agent against the same eval set it reports on. We limit overfitting (fixes may not copy test wording, only score-improving changes are kept, and the held-out set is never used for fixing) but cannot eliminate it.
- The judge uses a different model from the agent (reduces self-preference bias). It can still be wrong; number/fact checks and quote verification are done by code, not by the judge.
- Refusal detection uses the agent's own `refused` flag plus wording patterns; unusual phrasings can be misread.
- Retrieval is lexical (BM25). Paraphrase-heavy questions can miss; the optimizer's query-rewrite option only partly closes that gap.
- Expected facts are verified to appear in the source, but a case may still omit other correct details, and the 'unanswerable' cases rely on a small model's verification.

## 8. Cost

33 model calls (11 cache hits), 57,933 tokens, 255s wall-clock.
