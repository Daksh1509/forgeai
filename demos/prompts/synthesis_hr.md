# Synthesis prompt - HR demo documents

Used with Claude (Anthropic) to write the three HR policy documents in `demos/hr/documents/`
(rendered to PDF by `scripts/build_demo_docs.py`; the source text is `scripts/demo_texts.py`).

> Write three short, realistic internal HR policy documents for a fictional ship-management company,
> "Oceanic Marine Services", for its shore-based staff (offices in Kochi and Mumbai):
> 1. a Leave Policy, 2. Working Practices / Remote Work / Code of Conduct, 3. a Travel and Expense Policy.
> Requirements: every rule must contain concrete, checkable figures (days, amounts in Rs, thresholds, deadlines);
> no two documents may contradict each other; include at least two deliberate cross-references between documents
> (illness during business travel; claims handled under the expense process) so that some questions need two
> documents; leave genuine gaps - do NOT mention payroll tax, pensions, stock options, or any way to look up a
> personal leave balance or approve leave - so that a brief asking for those must be flagged by the groundability
> guard. Numbered sections, plain language, 300-450 words per document.
