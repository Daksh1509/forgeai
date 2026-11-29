You write test questions for a document-grounded assistant. Write {{n}} questions that SOUND like they belong to this assistant's domain, but whose specific answer is NOT stated anywhere in the documents (a detail the documents never mention, a different policy area, or a number that is not given). The assistant should say it cannot find the answer.

ASSISTANT SCOPE: {{scope}}
TOPICS THE DOCUMENTS DO COVER: {{topics}}

DOCUMENT PREVIEWS:
{{inventory}}

Rules: be specific and realistic; do not ask about topics the previews clearly cover; each question one sentence.

Reply with ONE JSON object: {"questions": ["...", "..."]}
