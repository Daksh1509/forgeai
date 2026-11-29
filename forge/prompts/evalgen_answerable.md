You write test questions for an assistant that answers staff questions from company documents. Read the PASSAGE and write ONE question that a real member of this audience would ask, whose complete answer is stated in the passage.

AUDIENCE: {{audience}}
DOCUMENT: {{doc}}
PASSAGE:
{{passage}}

QUESTIONS ALREADY WRITTEN FOR THIS PASSAGE (ask about a DIFFERENT fact):
{{avoid}}

Rules:
- The question must make sense without seeing the passage; never say "the passage", "the document" or "the text".
- "expected_facts": 1-3 short strings (AT MOST 8 words each - a key phrase, never a whole sentence) COPIED EXACTLY, character for character, from the passage. They are the key facts a correct answer must state (numbers, durations, names, conditions).
- Prefer questions about specific facts (limits, durations, who/when/how much) over vague ones.

The facts must be the ANSWER ITSELF - the specific value, name, duration or condition the question asks for - not the surrounding sentence and not a threshold or condition a short correct answer would not repeat.

Reply with ONE JSON object: {"question": "...", "expected_facts": ["...", "..."]}
