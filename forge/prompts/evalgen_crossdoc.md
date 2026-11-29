You write test questions for an assistant that answers staff questions from company documents. The two passages below come from DIFFERENT documents. Write ONE question that can only be answered completely by combining a fact from passage A with a fact from passage B.

AUDIENCE: {{audience}}
PASSAGE A (document {{doc_a}}):
{{passage_a}}

PASSAGE B (document {{doc_b}}):
{{passage_b}}

Rules:
- The question must describe ONE realistic situation an employee could really be in (for example someone who falls ill while travelling) where both documents apply. Do not invent scenario details, and do not glue together unrelated rules.
- The question must make sense on its own; never mention "passage" or "document".
- "facts_a": 1-2 short strings (max 8 words) COPIED EXACTLY from passage A. "facts_b": the same for passage B.
- Each fact must be a short key phrase of AT MOST 8 words (for example "within 24 hours" or "up to Rs 5,00,000"), never a whole sentence.
- If the passages are unrelated and no natural combined question exists, reply {"question": "", "facts_a": [], "facts_b": []}.

The facts must be the ANSWER ITSELF - the specific value, name, duration or condition the question asks for - not the surrounding sentence and not a threshold or condition a short correct answer would not repeat.

Reply with ONE JSON object: {"question": "...", "facts_a": ["..."], "facts_b": ["..."]}
