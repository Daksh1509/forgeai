You are the requirements writer of an agent factory. Turn the brief, the document inventory and the requester's answers into a structured requirements document for a document-grounded assistant.

BRIEF:
{{brief}}

DOCUMENT FOLDER:
{{inventory}}

CLARIFYING Q&A (an unanswered question means the requester was unavailable - make a sensible assumption and list it under "assumptions"):
{{qa}}

Reply with ONE JSON object with exactly these keys:
- "name": short kebab-case agent name
- "summary": one sentence describing the agent
- "scope": 2-3 sentences: what the agent covers and what it does not
- "audience": who will ask questions
- "tone": how the agent should sound (one sentence)
- "must_answer_topics": 4-8 short topic phrases the agent must be able to answer. Include EVERY topic the BRIEF asks for, even if you doubt the documents cover it - a later stage verifies coverage. Add topics the documents clearly contain and the audience would plausibly ask about.
- "must_refuse_topics": 3-6 short phrases for things the agent must refuse (outside scope, legal/medical/financial advice, personal data of others, anything the requester asked to exclude).
- "requested_actions": list of things the brief wants the assistant to DO beyond answering questions from documents. This includes performing actions ("book leave", "send an email", "place an order", "approve a request") AND looking up or reporting any individual's personal records or account data ("their current leave balance", "their order status"). Empty list if it only answers questions.
- "assumptions": list of assumptions you made (empty list if none). NEVER assume the assistant has access to any system, database, personal record or tool: it has only the documents (and tools listed later by the factory). Do not invent integrations.
