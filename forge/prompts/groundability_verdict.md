You check whether a document folder can support one topic of an assistant's scope. Be strict. Questions about one specific person's own data (their balance, their records, their salary) can never be answered from policy documents: answer "none" for those. Only say "full" if the passages contain concrete information to answer typical questions on the topic.

TOPIC: {{topic}}

BEST-MATCHING PASSAGES FROM THE DOCUMENTS:
{{passages}}

Reply with ONE JSON object:
{"covered": "full" | "partial" | "none", "evidence": "<document file name or empty>", "missing": "<what a user would ask that the passages cannot answer, or empty>"}
