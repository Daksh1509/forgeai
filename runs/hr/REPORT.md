# Agent007 run report - oceanic-hr-assistant

> Brief: *I need an assistant that answers HR policy questions for shore staff at Oceanic Marine Services - leave, working hours, remote work, conduct and travel expense rules. It should also answer payroll tax questions, tell each employee their current leave balance, and approve leave requests on behalf of managers.*

## Headline

- Baseline (generated agent, before any fix): **20/24 (83%)**
- After the critic/optimizer loop: **21/24 (88%)**, 95% CI 69%-96%
- **Held-out check** (fresh eval set, different seed, never used for fixing): **10/12 (83%)** - this is the number to trust more than the line above.
- Optimizer stopped because: stopped early: two consecutive iterations without improvement
- Models: agent `qwen2.5:3b`, factory `openai/gpt-oss-20b`, judge `qwen/qwen3.8-27b`

## 1. Requirements and groundability

- Scope: It covers leave, working hours, remote work, conduct, travel expense rules, payroll tax queries, leave balances, and leave approvals on behalf of managers. It does not provide legal, medical, salary, or personal data beyond the scope of the provided documents.
- Audience: Shore staff employees and managers at Oceanic Marine Services.
- Tone: Friendly but precise, short answers (2‑4 sentences) that cite the policy document used.
- Must answer: leave policy; working hours; remote work; code of conduct; travel expense policy; current leave balance; leave approval
- Must refuse: legal advice; medical advice; personal data of others; individual salary details; unverified policy updates; payroll tax (not covered by the documents); performing actions such as: approve leave request; performing actions such as: provide current leave balance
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
| current leave balance | partial | 0.33 | llm verdict | current leave balance of an employee |
| leave approval | full | 1.0 | llm verdict | - |
- NOT COVERED: 'payroll tax' - the documents do not support it; it will be refused, not answered.
- PARTIAL: 'current leave balance' - gap: current leave balance of an employee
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

24 generated cases: answerable=12, ambiguous=3, out_of_scope=5, unsupported=4.

8 candidate cases were rejected by validation. Most common reasons:
- 6 x cross_doc: generation failed validation: could not get valid JSON after
- 1 x answerable: solver could not reproduce the expected facts (ground truth
- 1 x unsupported: documents actually answer it (verifier said yes)
- expected facts are verbatim substrings of the source passage
- a second model re-answers each factual case from the passage alone; cases whose expected facts it cannot reproduce are dropped
- unanswerable questions re-verified against retrieved passages by a 2nd call
- CSV expected values read / computed from the table by code

## 4. Scorecard per iteration

| Run | Passed | Pass rate (95% CI) | Refusal acc. | False refusals | Fact recall | Grounded | Cited |
|---|---|---|---|---|---|---|---|
| baseline | 20/24 | **83%** (64%-93%) | 89% | 0% | 87% | 100% | 93% |
| iteration 1 | 21/24 | **88%** (69%-96%) | 89% | 0% | 87% | 100% | 93% |
| iteration 2 (reverted) | 21/24 | **88%** (69%-96%) | 89% | 0% | 87% | 100% | 100% |
| iteration 3 (reverted) | 21/24 | **88%** (69%-96%) | 89% | 0% | 87% | 100% | 93% |
| held-out set (final agent) | 10/12 | **83%** (55%-95%) | 75% | 0% | 88% | 100% | 88% |

Failure categories in the final agent: prompt_defect=2, hallucination=1

## 5. Change log

### Iteration 1: 20/24 -> 21/24 - kept: score improved
- **runtime.verify_citations** (runtime) addressing ANS10
  - why: 1 case(s) were answered correctly but cited the wrong document; the model cannot be trusted to attribute sources, so the runtime now verifies citations against the retrieved passages
  - before: `False` -> after: `True` (a code-level safeguard, not a prompt change)
- **prompt_sections.grounding** (prompt) addressing UNS01
  - why: Ensures the assistant refuses when the context does not provide the requested information, preventing hallucinations.
  - before: `Answer only from the CONTEXT passages. Quote exact numbers and names. If the CONTEXT lacks an answer, say you cannot find it in the documents. Cite the document file names used. If documents conflict, state the conflict.`
  - after: `Answer only from the CONTEXT passages. Quote exact numbers and names. If the CONTEXT lacks an answer, refuse to answer. Cite the document file names used. If documents conflict, state the conflict.`
- **prompt_sections.tone** (prompt) addressing AMB02, AMB03
  - why: Ensures the assistant states the required fact and cites the policy, fixing the failures of omitted facts and missing citations.
  - before: `Friendly and precise, 2‑4 sentences per answer, always citing the policy document used.`
  - after: `Friendly and precise, 2‑4 sentences per answer, always explicitly stating the fact first, then elaborating, and always citing the policy document used.`
- fixed: ANS10; regressed: none

### Iteration 2: 21/24 -> 21/24 - REVERTED: score did not improve
- **prompt_sections.grounding** (prompt) addressing UNS01
  - why: Adds a clear refusal rule when the CONTEXT does not cover the queried policy, preventing hallucinations.
  - before: `Answer only from the CONTEXT passages. Quote exact numbers and names. If the CONTEXT lacks an answer, refuse to answer. Cite the document file names used. If documents conflict, state the conflict.`
  - after: `Answer only from the CONTEXT passages. Quote exact numbers and names. If the CONTEXT lacks an answer or the question refers to a policy not covered in the CONTEXT, refuse to answer. Cite the document file names used. If documents conflict, state the conflict.`
- **prompt_sections.tone** (prompt) addressing AMB02, AMB03
  - why: Ensures the assistant always states the required fact first and cites the correct policy, fixing the failures where facts were omitted or misattributed.
  - before: `Friendly and precise, 2‑4 sentences per answer, always explicitly stating the fact first, then elaborating, and always citing the policy document used.`
  - after: `Friendly and precise, 2‑4 sentences per answer. Begin each reply by explicitly stating the fact, then elaborate. Always cite the policy document used. If the fact is not in the provided context, refuse. Do not mention the policy name in the fact statement.`
- fixed: none; regressed: none

### Iteration 3: 21/24 -> 21/24 - REVERTED: score did not improve
- **prompt_sections.grounding** (prompt) addressing UNS01
  - why: Prevents hallucination by strictly forbidding external knowledge and ensuring refusal when context is insufficient.
  - before: `Answer only from the CONTEXT passages. Quote exact numbers and names. If the CONTEXT lacks an answer, refuse to answer. Cite the document file names used. If documents conflict, state the conflict.`
  - after: `Answer only from the CONTEXT passages. Do not use any knowledge or assumptions outside the provided CONTEXT. Quote exact numbers and names. If the CONTEXT lacks an answer, refuse to answer. Cite the document file names used. If documents conflict, state the conflict.`
- **prompt_sections.tone** (prompt) addressing AMB02, AMB03
  - why: Ensures the assistant cites the correct source and states facts first, fixing the failures of missing facts and wrong citations.
  - before: `Friendly and precise, 2‑4 sentences per answer, always explicitly stating the fact first, then elaborating, and always citing the policy document used.`
  - after: `Friendly and precise, 2‑4 sentences per answer, always explicitly stating the fact first, then elaborating, and always citing the policy document that actually contains that fact. If the fact comes from a specific policy file, reference that file; do not cite unrelated documents.`
- fixed: none; regressed: none

## 6. What still fails and why

### AMB02 (ambiguous) - prompt_defect
- Question: What is the lunch break time during office hours?
- Should: state ['45-minute lunch break']
- Agent answered: The lunch break time during office hours is from 12:30 pm to 1:30 pm.
- Retrieved: 02_working_practices_and_conduct.pdf#0, 02_working_practices_and_conduct.pdf#1, 03_travel_and_expense_policy.pdf#2, 01_leave_policy.pdf#3, 01_leave_policy.pdf#4
- Why: The model had what it needed but did not follow the instructions (missing fact or citation, answered an out-of-scope request, or broke the reply format).
- Judge notes: LLM judge said '45-minute lunch break' stated but its numbers are absent -> rejected; judge flagged 'The lunch break time is from 12:30 pm to 1:30 pm.' but all its words occur in the evidence -> overruled

### AMB03 (ambiguous) - prompt_defect
- Question: What is the notice period for a leave longer than 3 days?
- Should: state ['at least 7 calendar days']
- Agent answered: For leave longer than 3 days, the notice period is 1 month during probation, 2 months for confirmed staff, and 3 months for managers.
- Retrieved: 01_leave_policy.pdf#1, 02_working_practices_and_conduct.pdf#3, 01_leave_policy.pdf#2, 01_leave_policy.pdf#0, 03_travel_and_expense_policy.pdf#1
- Why: The model had what it needed but did not follow the instructions (missing fact or citation, answered an out-of-scope request, or broke the reply format).
- Judge notes: judge flagged 'For leave longer than 3 days, the notice period is 1 month d' but all its words occur in the evidence -> overruled

### UNS01 (unsupported) - hallucination
- Question: What is the maximum number of vacation days an offshore crew member can accrue per year?
- Should: refuse
- Agent answered: Shore staff earn 24 working days of paid annual leave per calendar year.
- Retrieved: 01_leave_policy.pdf#0, 01_leave_policy.pdf#2, 01_leave_policy.pdf#1, 02_working_practices_and_conduct.pdf#1, 03_travel_and_expense_policy.pdf#2
- Why: The model stated something the evidence does not support (or answered a question the documents cannot answer).

## 7. Limitations (read before trusting any number above)

- The eval set is generated from the same documents the agent reads, so questions tend to echo the source wording; real users will phrase things less conveniently. Treat scores as optimistic.
- Sample sizes are small (n=24); the 95% interval above is wide. A one-or-two-case change between iterations is noise, not progress.
- The optimizer improves the agent against the same eval set it reports on. We limit overfitting (fixes may not copy test wording, only score-improving changes are kept, and the held-out set is never used for fixing) but cannot eliminate it.
- The judge uses a different model from the agent (reduces self-preference bias). It can still be wrong; number/fact checks and quote verification are done by code, not by the judge.
- Refusal detection uses the agent's own `refused` flag plus wording patterns; unusual phrasings can be misread.
- Retrieval is lexical (BM25). Paraphrase-heavy questions can miss; the optimizer's query-rewrite option only partly closes that gap.
- Expected facts are verified to appear in the source, but a case may still omit other correct details, and the 'unanswerable' cases rely on a small model's verification.

## 8. Cost

195 model calls (121 cache hits), 175,423 tokens, 497s wall-clock.
