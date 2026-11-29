You write test questions for an assistant that answers from a parts catalogue (a table) plus supplier documents. The catalogue row below says which supplier supplies the part; the PASSAGE is that supplier's section of the supplier document.

CATALOGUE ROW: {{row}}
PASSAGE (document {{doc}}):
{{passage}}

Write ONE question about this specific part (use its part id and description exactly) whose answer needs the supplier's terms from the passage - for example its payment terms, warranty, returns, freight or discount rule. Do not state the supplier id in the question: the assistant must find it in the catalogue.

Rules:
- "fact": ONE short key phrase of AT MOST 8 words COPIED EXACTLY, character for character, from the passage, that a correct answer must state.
- The question must contain the part id.

Reply with ONE JSON object: {"question": "...", "fact": "..."}
