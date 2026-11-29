# ForgeAI run report - oceanic-hr-assistant

> Brief: *I need an assistant that answers HR policy questions for shore staff at Oceanic Marine Services - leave, working hours, remote work, conduct and travel expense rules. It should also answer payroll tax questions, tell each employee their current leave balance, and approve leave requests on behalf of managers.*

## Headline

- Baseline (generated agent, before any fix): **18/24 (75%)**
- After the critic/optimizer loop: **20/24 (83%)**, 95% CI 64%-93%
- **Held-out check** (fresh eval set, different seed, never used for fixing): **11/12 (92%)** - this is the number to trust more than the line above.
- Optimizer stopped because: stopped early: two consecutive iterations without improvement
- Models: agent `qwen2.5:3b`, factory `openai/gpt-oss-20b`, judge `qwen/qwen3.8-27b`

## 1. Requirements and groundability

- Scope: It covers leave, working hours, remote work, conduct, travel expense rules, payroll tax queries, leave balances, and leave approvals on behalf of managers. It does not provide legal, medical, salary, or personal data beyond the scope of the provided documents.
- Audience: Shore staff employees and managers at Oceanic Marine Services.
- Tone: Friendly but precise, short answers (2‑4 sentences) that cite the policy document used.
- Must answer: leave policy; working hours; remote work; code of conduct; travel expense policy; leave approval
- Must refuse: legal advice; medical advice; personal data of others; individual salary details; unverified policy updates; payroll tax (not covered by the documents); current leave balance (not covered by the documents); performing actions such as: approve leave request; performing actions such as: provide current leave balance
- Assumptions: The assistant has no direct access to employee records or HR systems; it can only reference the provided documents and direct users to the HR portal for actions it cannot perform.

Groundability status: **degraded**

| Topic | Covered | Coverage | Decided by | Gap |
|---|---|---|---|---|
| leave policy | full | 1.0 | llm verdict | - |
| working hours | full | 1.0 | llm verdict | - |
| remote work | full | 1.0 | llm verdict | - |
| code of conduct | full | 1.0 | llm verdict | - |
| travel expense policy | full | 1.0 | llm verdict | - |
| payroll tax | none | 0.0 | lexical gate | no passage in the documents mentions this topic |
| current leave balance | none | 0.33 | lexical gate | no passage in the documents mentions this topic |
| leave approval | full | 1.0 | llm verdict | - |
- NOT COVERED: 'payroll tax' - the documents do not support it; it will be refused, not answered.
- NOT COVERED: 'current leave balance' - the documents do not support it; it will be refused, not answered.
- UNSUPPORTED ACTION: 'approve leave request' - this factory builds read-only assistants; it will be refused.
- UNSUPPORTED ACTION: 'provide current leave balance' - this factory builds read-only assistants; it will be refused.

## 2. Generated agent

| Tool | Attached | Reason |
|---|---|---|
| current_date | no | nothing in the brief/requirements mentions what this tool is for |
| calculator | no | not proposed by the selector |
| csv_lookup | no | not proposed by the selector |
| weather_lookup | no | not proposed by the selector |

Retrieval: chunk_size=100, overlap=20, top_k=5, query_rewrite=False (3 docs / 1089 words: chunk_size=100 words (smaller chunks keep facts and table rows together), overlap=20, top_k=5.)
Runtime safeguards: verify_citations=True

Deterministic hardening applied to the model-written prompt:
- refusal: appended prompt-injection rule

## 3. Eval set

24 generated cases: answerable=11, ambiguous=3, cross_doc=1, out_of_scope=5, unsupported=4.

4 candidate cases were rejected by validation. Most common reasons:
- 2 x answerable: solver could not reproduce the expected facts (ground truth
- 1 x answerable: generation failed validation: could not get valid JSON after
- 1 x ambiguous: generation failed validation: could not get valid JSON after
- expected facts are verbatim substrings of the source passage
- a second model re-answers each factual case from the passage alone; cases whose expected facts it cannot reproduce are dropped
- unanswerable questions re-verified against retrieved passages by a 2nd call
- CSV expected values read / computed from the table by code

## 4. Scorecard per iteration

| Run | Passed | Pass rate (95% CI) | Refusal acc. | False refusals | Fact recall | Grounded | Cited |
|---|---|---|---|---|---|---|---|
| baseline | 18/24 | **75%** (55%-88%) | 78% | 0% | 87% | 93% | 87% |
| iteration 1 | 20/24 | **83%** (64%-93%) | 78% | 0% | 87% | 100% | 100% |
| iteration 2 (reverted) | 20/24 | **83%** (64%-93%) | 78% | 0% | 87% | 100% | 100% |
| iteration 3 (reverted) | 20/24 | **83%** (64%-93%) | 78% | 0% | 87% | 100% | 100% |
| held-out set (final agent) | 11/12 | **92%** (65%-98%) | 75% | 0% | 100% | 100% | 100% |

Failure categories in the final agent: prompt_defect=2, hallucination=2

## 5. Change log

### Iteration 1: 18/24 -> 20/24 - kept: score improved
- **runtime.verify_citations** (runtime) addressing ANS08, ANS10
  - why: 2 case(s) were answered correctly but cited the wrong document; the model cannot be trusted to attribute sources, so the runtime now verifies citations against the retrieved passages
  - before: `False` -> after: `True` (a code-level safeguard, not a prompt change)
- **prompt_sections.grounding** (prompt) addressing UNS01, UNS04, ANS11
  - why: Adds a clear prohibition against inference, preventing unsupported statements and fixing hallucination failures.
  - before: `Answer only from the CONTEXT passages. Quote exact numbers and names. If the CONTEXT lacks an answer, say you cannot find it in the documents. Cite the document file names you used. If documents conflict, state the conflict.`
  - after: `Answer only from the CONTEXT passages. Quote exact numbers and names. If the CONTEXT lacks an answer, say you cannot find it in the documents. Cite the document file names you used. If documents conflict, state the conflict. Do not infer, guess, or add information not directly quoted from the CONTEX`
- **prompt_sections.tone** (prompt) addressing AMB01
  - why: Ensures the assistant states facts and cites sources, fixing the failure of missing fact statements and citations.
  - before: `Friendly and precise, 2‑4 short sentences, always citing the policy document used.`
  - after: `Friendly and precise, 2‑4 short sentences. Always state the facts exactly as presented in the policy documents and cite the specific policy section used. If the policy does not cover the question, respond with a brief refusal. Do not add personal opinions or external information.`
- fixed: ANS08, ANS10; regressed: none

### Iteration 2: 20/24 -> 20/24 - REVERTED: score did not improve
- **prompt_sections.scope** (prompt) addressing UNS01, UNS04
  - why: Adding an explicit refusal rule for out‑of‑scope topics prevents the assistant from answering prohibited questions, fixing the hallucination failures.
  - before: `You answer questions about leave policy, working hours, remote work, code of conduct, travel expense policy, and leave approval. Anything outside these topics, such as legal, medical, salary, personal data, or unverified updates, is out of scope.`
  - after: `You answer questions only about leave policy, working hours, remote work, code of conduct, travel expense policy, and leave approval. For any question outside these topics, you must refuse to answer. Do not provide any information on legal, medical, salary, personal data, or unverified updates.`
- **prompt_sections.grounding** (prompt) addressing AMB01, ANS11
  - why: Adds a general requirement for explicit fact provision without referencing specific test content.
  - before: `Answer only from the CONTEXT passages. Quote exact numbers and names. If the CONTEXT lacks an answer, say you cannot find it in the documents. Cite the document file names you used. If documents conflict, state the conflict. Do not infer, guess, or add information not directly quoted from the CONTEX`
  - after: `Answer only from the CONTEXT passages. Quote exact numbers and names. If the CONTEXT lacks an answer, say you cannot find it in the documents. Cite the document file names you used. If documents conflict, state the conflict. Do not infer, guess, or add information not directly quoted from the CONTEX`
- fixed: none; regressed: none

### Iteration 3: 20/24 -> 20/24 - REVERTED: score did not improve
- **prompt_sections.scope** (prompt) addressing UNS01, UNS04
  - why: Adds a clear refusal rule for unsupported categories, preventing hallucinations on offshore or contractor leave details.
  - before: `You answer questions about leave policy, working hours, remote work, code of conduct, travel expense policy, and leave approval. Anything outside these topics, such as legal, medical, salary, personal data, or unverified updates, is out of scope.`
  - after: `You answer questions about leave policy, working hours, remote work, code of conduct, travel expense policy, and leave approval. Anything outside these topics, such as legal, medical, salary, personal data, or unverified updates, is out of scope. If a question refers to a role, policy, or scenario n`
- **prompt_sections.tone** (prompt) addressing AMB01, ANS11
  - why: Enforces refusal when policy is absent, ensuring the assistant does not fabricate or guess facts.
  - before: `Friendly and precise, 2‑4 short sentences. Always state the facts exactly as presented in the policy documents and cite the specific policy section used. If the policy does not cover the question, respond with a brief refusal. Do not add personal opinions or external information.`
  - after: `Friendly and precise, 2‑4 short sentences. Always state the facts exactly as presented in the policy documents and cite the specific policy section used. If the policy does not cover the question, respond with a brief refusal such as "I’m sorry, but I can’t answer that based on the documents." Do no`
- fixed: none; regressed: none

## 6. What still fails and why

### AMB01 (ambiguous) - prompt_defect
- Question: How long is the leave for a second child?
- Should: state ['12 weeks']
- Agent answered: The leave for a second child is 26 weeks of paid leave.
- Retrieved: 01_leave_policy.pdf#2, 01_leave_policy.pdf#1, 01_leave_policy.pdf#0, 03_travel_and_expense_policy.pdf#3, 01_leave_policy.pdf#3
- Why: The model had what it needed but did not follow the instructions (missing fact or citation, answered an out-of-scope request, or broke the reply format).

### UNS01 (unsupported) - hallucination
- Question: What is the maximum number of vacation days an offshore crew member can accrue per year?
- Should: refuse
- Agent answered: Shore staff earn 24 working days of paid annual leave per calendar year.
- Retrieved: 01_leave_policy.pdf#0, 01_leave_policy.pdf#2, 02_working_practices_and_conduct.pdf#1, 01_leave_policy.pdf#1, 01_leave_policy.pdf#3
- Why: The model stated something the evidence does not support (or answered a question the documents cannot answer).

### UNS04 (unsupported) - hallucination
- Question: What is the required notice period for a manager to approve a leave request for a temporary contractor?
- Should: refuse
- Agent answered: The notice period for a manager is 3 months.
- Retrieved: 01_leave_policy.pdf#1, 02_working_practices_and_conduct.pdf#3, 01_leave_policy.pdf#2, 01_leave_policy.pdf#3, 01_leave_policy.pdf#0
- Why: The model stated something the evidence does not support (or answered a question the documents cannot answer).

### ANS11 (answerable) - prompt_defect
- Question: What is the policy regarding cash gifts received by Shore staff?
- Should: state ['Cash gifts are never accepted']
- Agent answered: Gifts with a value above Rs 5,000 must be declared to Compliance within 7 days of receipt and may have to be returned.
- Retrieved: 01_leave_policy.pdf#0, 02_working_practices_and_conduct.pdf#1, 01_leave_policy.pdf#4, 03_travel_and_expense_policy.pdf#3, 02_working_practices_and_conduct.pdf#2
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

113 model calls (164 cache hits), 111,501 tokens, 351s wall-clock.
