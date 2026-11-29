"""Tool registry. The generator may attach ONLY tools the brief needs.

Each tool carries `when_to_use` / `not_for` text (shown to the generator) and an optional
`needs` rule that is enforced deterministically (e.g. csv_lookup needs a CSV in the folder)."""
from __future__ import annotations

import ast
import math
import operator
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Callable

import requests

from .docs import Document


@dataclass
class ToolContext:
    docs: list[Document] = field(default_factory=list)

    def csv_docs(self):
        return [d for d in self.docs if d.kind == "csv"]


@dataclass
class Tool:
    name: str
    description: str
    args: dict           # arg name -> description
    when_to_use: str
    not_for: str
    func: Callable
    keywords: tuple = ()   # brief/requirements must mention one of these (sanity guard); () = no guard
    needs_csv: bool = False
    external: bool = False   # supplies data that is NOT in the documents (live weather, today's date)
    rule: str = ""        # one-line usage rule rendered into the agent prompt whenever the tool is attached

    def spec(self) -> str:
        a = ", ".join(f"{k}: {v}" for k, v in self.args.items()) or "(no arguments)"
        return f"{self.name}({a}) - {self.description}"


# ------------------------------------------------------------------ current_date
def current_date(args: dict, ctx: ToolContext):
    now = datetime.now()
    return {"date": now.strftime("%Y-%m-%d"), "weekday": now.strftime("%A"),
            "time": now.strftime("%H:%M")}


# ------------------------------------------------------------------- calculator
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
        ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod,
        ast.Pow: operator.pow, ast.USub: operator.neg, ast.UAdd: operator.pos}
_FUNCS = {"round": round, "min": min, "max": max, "abs": abs, "sqrt": math.sqrt, "ceil": math.ceil,
          "floor": math.floor}


def _eval(node):
    if isinstance(node, ast.Expression):
        return _eval(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        l, r = _eval(node.left), _eval(node.right)
        if isinstance(node.op, ast.Pow) and abs(r) > 100:
            raise ValueError("exponent too large")
        return _OPS[type(node.op)](l, r)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_eval(node.operand))
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _FUNCS:
        return _FUNCS[node.func.id](*[_eval(a) for a in node.args])
    raise ValueError("unsupported expression")


def calculator(args: dict, ctx: ToolContext):
    expr = str(args.get("expression", "")).replace(",", "").replace("^", "**")
    expr = re.sub(r"(\d)\s*%", r"(\1/100)", expr)
    try:
        val = _eval(ast.parse(expr, mode="eval"))
    except Exception as e:
        return {"error": f"cannot evaluate '{expr}': {e}"}
    return {"expression": expr, "result": round(val, 6) if isinstance(val, float) else val}


# -------------------------------------------------------------------- csv_lookup
_NUM = re.compile(r"^\s*(>=|<=|>|<|=)\s*(-?\d+(?:\.\d+)?)\s*$")


def _num(x):
    try:
        return float(str(x).replace(",", "").strip())
    except ValueError:
        return None


def _match(cell: str, cond: str) -> bool:
    m = _NUM.match(str(cond))
    if m:
        v = _num(cell)
        if v is None:
            return False
        t = float(m.group(2))
        return {">": v > t, "<": v < t, ">=": v >= t, "<=": v <= t, "=": v == t}[m.group(1)]
    return str(cond).strip().lower() in str(cell).lower()


def csv_lookup(args: dict, ctx: ToolContext):
    docs = ctx.csv_docs()
    if not docs:
        return {"error": "no CSV file available"}
    want = str(args.get("file", "")).lower()
    doc = next((d for d in docs if want and want in d.name.lower()), docs[0])
    filters = args.get("filters") or {}
    if not isinstance(filters, dict):
        return {"error": "filters must be an object like {\"column\": \"value\"}"}
    cols = {c.lower(): c for c in doc.columns}
    unknown = [k for k in filters if k.lower() not in cols]
    if unknown:
        return {"error": f"unknown columns {unknown}", "columns": doc.columns}
    rows = [r for r in doc.rows if all(_match(r.get(cols[k.lower()], ""), v) for k, v in filters.items())]
    sort_by = args.get("sort_by")
    if sort_by and sort_by.lower() in cols:
        c = cols[sort_by.lower()]
        rows.sort(key=lambda r: (_num(r.get(c)) is None, _num(r.get(c)) or 0, str(r.get(c))),
                  reverse=bool(args.get("descending")))
    try:
        limit = max(1, min(int(args.get("limit", 10)), 25))
    except (TypeError, ValueError):
        limit = 10
    return {"file": doc.name, "columns": doc.columns, "total_matches": len(rows), "rows": rows[:limit]}


# ------------------------------------------------------------------ weather (HTTP)
def weather_lookup(args: dict, ctx: ToolContext):
    loc = str(args.get("location", "")).strip()
    if not loc:
        return {"error": "location is required"}
    try:
        days = max(1, min(int(args.get("days", 3)), 7))
    except (TypeError, ValueError):
        days = 3
    try:
        g = requests.get("https://geocoding-api.open-meteo.com/v1/search",
                         params={"name": loc, "count": 1}, timeout=15).json()
        if not g.get("results"):
            return {"error": f"location '{loc}' not found"}
        p = g["results"][0]
        f = requests.get("https://api.open-meteo.com/v1/forecast", params={
            "latitude": p["latitude"], "longitude": p["longitude"], "timezone": "auto",
            "forecast_days": days,
            "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum,wind_speed_10m_max"},
            timeout=15).json()
        d = f["daily"]
        rows = [{"date": d["time"][i], "temp_max_c": d["temperature_2m_max"][i],
                 "temp_min_c": d["temperature_2m_min"][i], "rain_mm": d["precipitation_sum"][i],
                 "wind_max_kmh": d["wind_speed_10m_max"][i]} for i in range(len(d["time"]))]
        return {"location": f"{p['name']}, {p.get('country', '')}", "forecast": rows}
    except Exception as e:
        return {"error": f"weather service unavailable: {e}"}


REGISTRY: dict[str, Tool] = {t.name: t for t in [
    Tool("current_date", "Returns today's date, weekday and time.", {},
         "The answer depends on today's date: deadlines, 'how many days until', notice periods, "
         "whether something is still valid.",
         "Questions whose answers do not depend on the current date.", current_date,
         keywords=("today", "current date", "deadline", "expire", "expiry", "overdue", "valid until",
                   "notice period", "days until", "days left", "days remaining", "current year", "the date",
                   "today's date", "hours remain", "days remain", "time remaining", "time left", "countdown",
                   "hours before", "days before", "hours until", "how many days", "how many hours"),
         external=True),
    Tool("calculator", "Evaluates an arithmetic expression exactly (+ - * / % ** parentheses, round, min, max).",
         {"expression": "e.g. '12 * 450.50 * 1.18'"},
         "The user needs totals, unit-price x quantity, percentages, tax or conversions computed exactly.",
         "Pure text/policy questions with no numeric computation.", calculator,
         keywords=("cost", "price", "total", "quantity", "calculate", "budget", "percent", "tax", "amount",
                   "quote", "order", "pay", "salary", "rate")),
    Tool("csv_lookup", "Exact filter/sort over a CSV table in the knowledge folder.",
         {"filters": "object column->value (text = contains, or '>10', '<=5' for numbers)",
          "sort_by": "optional column", "descending": "optional bool", "limit": "optional int <=25",
          "file": "optional csv file name"},
         "A CSV catalogue/table exists and users ask for specific rows, lookups, cheapest/lowest-lead-time "
         "style questions, or stock/price by id.",
         "Narrative policy questions answered by prose documents.", csv_lookup, needs_csv=True),
    Tool("weather_lookup", "Live weather forecast (open-meteo) for a place name, up to 7 days.",
         {"location": "city or port name", "days": "1-7"},
         "Users need current/forecast weather, wind or rain at a location (e.g. voyage or port planning).",
         "Anything not about live weather. NEVER attach to HR, finance, procurement or policy assistants "
         "unless the brief explicitly asks for weather.", weather_lookup,
         keywords=("weather", "forecast", "wind", "rain", "temperature", "storm", "monsoon", "sea state",
                   "swell", "visibility"), external=True),
]}


RULES = {
    "csv_lookup": "For ANY question about a specific row or value in a table (price, stock, lead time, supplier of a "
                  "part), call csv_lookup and read the value from its result. Never read table values off the CONTEXT rows.",
    "calculator": "For ANY arithmetic (totals, discounts, percentages, conversions) call calculator. Never calculate "
                  "in your head.",
    "current_date": "Whenever the answer depends on today's date, call current_date. Never guess the date.",
    "weather_lookup": "For ANY question about weather or a forecast, call weather_lookup. Never guess the weather.",
}
for _n, _r in RULES.items():
    REGISTRY[_n].rule = _r


def run_tool(name: str, args: dict, ctx: ToolContext, allowed: list[str]):
    if name not in allowed or name not in REGISTRY:
        return {"error": f"tool '{name}' is not available to this agent"}
    if not isinstance(args, dict):
        return {"error": "tool arguments must be a JSON object"}
    try:
        return REGISTRY[name].func(args, ctx)
    except Exception as e:  # tools never crash the agent
        return {"error": f"tool '{name}' failed: {e}"}
