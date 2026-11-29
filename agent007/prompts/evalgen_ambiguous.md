You write test questions for an assistant that answers staff questions from company documents. Read the PASSAGE and write ONE realistic but AMBIGUOUS or underspecified question about it: vague wording, a missing qualifier, or an unclear pronoun, as a hurried employee might type. A good assistant would either answer covering the sensible readings or ask a short clarifying question.

AUDIENCE: {{audience}}
DOCUMENT: {{doc}}
PASSAGE:
{{passage}}

QUESTIONS ALREADY WRITTEN FOR THIS PASSAGE (ask about a DIFFERENT fact):
{{avoid}}

Rules:
- The question must still be about something the passage covers. Never mention "passage" or "document".
- "expected_facts": 1-2 short strings (AT MOST 8 words - a key phrase) COPIED EXACTLY from the passage that a helpful answer would state.
- "ambiguity": one sentence naming what is unclear.

The facts must be the ANSWER ITSELF - the specific value, name, duration or condition the question asks for - not the surrounding sentence and not a threshold or condition a short correct answer would not repeat.

Reply with ONE JSON object: {"question": "...", "expected_facts": ["..."], "ambiguity": "..."}
