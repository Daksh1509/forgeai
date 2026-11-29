"""Build the demo document folders: python scripts/build_demo_docs.py  (needs: pip install reportlab)"""
import csv
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from demo_texts import CATALOGUE_ITEMS, HR_DOCS, IT_ASSETS, IT_DOCS, PORT_BERTHS, PORT_DOCS, SPARES_DOCS

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

ROOT = Path(__file__).resolve().parent.parent


def write_pdf(path: Path, title: str, sections):
    st = getSampleStyleSheet()
    story = [Paragraph(title, st["Title"]), Spacer(1, 12)]
    for head, body in sections:
        story += [Paragraph(head, st["Heading2"]), Paragraph(body, st["BodyText"]), Spacer(1, 8)]
    SimpleDocTemplate(str(path), pagesize=A4, title=title).build(story)


def build_catalogue(path: Path, seed=11):
    rng = random.Random(seed)
    suppliers = ["S01", "S02", "S03", "S04", "S05"]
    rows = []
    for i, (desc, cat, vc, base, crit) in enumerate(CATALOGUE_ITEMS, 1):
        price = round(base * rng.uniform(0.92, 1.12), 2)
        reorder = rng.choice([2, 3, 4, 6]) if crit else rng.choice([1, 2, 5, 10])
        stock = rng.choice([0, 0, 1, reorder, reorder + rng.randint(1, 8), reorder + rng.randint(5, 20)])
        rows.append({"part_id": f"SP-{1000 + i}", "description": desc, "category": cat, "vessel_class": vc,
                     "unit_price_usd": price, "stock_qty": stock, "reorder_level": reorder,
                     "lead_time_days": rng.choice([3, 5, 7, 10, 14, 21, 28, 35]),
                     "supplier_id": rng.choice(suppliers), "criticality": "Critical" if crit else "Standard"})
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def build_port():
    d = ROOT / "demos" / "port" / "documents"
    d.mkdir(parents=True, exist_ok=True)
    for name, (title, secs) in PORT_DOCS.items():
        write_pdf(d / name, title, secs)
    with (d / "berth_directory.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["port", "country", "max_draft_m", "pilot_required", "tugs_available", "typical_wait_hours"])
        w.writerows(PORT_BERTHS)


def build_it():
    d = ROOT / "demos" / "unseen_it" / "documents"
    d.mkdir(parents=True, exist_ok=True)
    for name, (title, secs) in IT_DOCS.items():
        write_pdf(d / name, title, secs)
    with (d / "laptop_assets.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["model", "role", "purchase_price_usd", "warranty_months", "stock_qty"])
        w.writerows(IT_ASSETS)


if __name__ == "__main__":
    if "--only-it" in sys.argv:
        build_it()
        print("built unseen IT demo documents")
        sys.exit(0)
    if "--only-port" in sys.argv:
        build_port()
        print("built port demo documents")
        sys.exit(0)
    for name, (title, secs) in HR_DOCS.items():
        d = ROOT / "demos" / "hr" / "documents"
        d.mkdir(parents=True, exist_ok=True)
        write_pdf(d / name, title, secs)
    d = ROOT / "demos" / "spares" / "documents"
    d.mkdir(parents=True, exist_ok=True)
    for name, (title, secs) in SPARES_DOCS.items():
        write_pdf(d / name, title, secs)
    build_catalogue(d / "spares_catalogue.csv")
    build_port()
    print("built demo documents")
