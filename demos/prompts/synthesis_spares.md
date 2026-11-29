# Synthesis prompt - ship-spares demo documents

Used with Claude (Anthropic) to write the two PDFs in `demos/spares/documents/`; the catalogue CSV is generated
by `scripts/build_demo_docs.py` (fixed random seed 11) from the part list in `scripts/demo_texts.py`.

> For the same fictional company, write: 1. Approved Supplier Terms for five suppliers (S01-S05) covering payment
> terms, volume-discount tiers (thresholds differ per supplier and one supplier has none), freight terms, expedite
> fee, warranty and returns; 2. a Fleet Spares Procurement Procedure covering requisition form, approval thresholds
> by purchase-order value, the three-quote rule, emergency purchases for Critical parts, delivery documents, lead-time
> interpretation and stock/reorder policy.
> Requirements: concrete figures only; the thresholds must interact (a discount can move an order across an approval
> threshold) so that correct answers need the CSV catalogue, the supplier terms, the procedure and arithmetic; do NOT
> describe any system for placing orders or tracking shipments.
> Catalogue: 50 marine spare parts across Engine / Pumps / Electrical / Deck / Safety / Hydraulics with columns
> part_id, description, category, vessel_class, unit_price_usd, stock_qty, reorder_level, lead_time_days,
> supplier_id, criticality.
