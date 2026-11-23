import re
from typing import Optional

TOLERANCE = 0.011


def r2(value: float) -> float:
    return round(value + 0.0, 2)


def same(a: float, b: float) -> bool:
    return abs(r2(a) - r2(b)) < TOLERANCE


def norm_product(name: str) -> str:
    return re.sub(r"[\s\-_.\"']", "", (name or "").lower())


def issue(kind: str, row: Optional[int], written, expected, message: str) -> dict:
    return {"type": kind, "row": row, "written": written, "expected": expected, "message": message}


def problem_rows(extraction: dict) -> tuple[list[int], list[str]]:
    rows, problems = [], []
    items = extraction.get("items") or []
    if not items:
        return [0], ["no line items were found"]
    for i, it in enumerate(items, start=1):
        missing = [f for f in ("qty", "unit_price", "line_total") if it.get(f) is None]
        if missing:
            rows.append(i)
            problems.append(f"line {i} is missing {', '.join(missing)}")
        elif it.get("unclear"):
            rows.append(i)
            problems.append(f"line {i} was marked unclear")
    return rows, problems


def audit_invoice(extraction: dict, vat_rate: float = 18.0) -> dict:
    items = extraction.get("items") or []
    issues = []
    written_sum = 0.0
    correct_sum = 0.0

    for i, it in enumerate(items, start=1):
        qty, price, total = it.get("qty"), it.get("unit_price"), it.get("line_total")
        correct = r2(qty * price) if qty is not None and price is not None else None
        if correct is not None and total is not None and not same(correct, total):
            issues.append(issue("line_math", i, total, correct, f"שורה {i}: {qty:g} × {price:g} = {correct:g}, ולא {total:g}"))
        written_sum += total if total is not None else (correct or 0)
        correct_sum += correct if correct is not None else (total or 0)

    seen = {}
    for i, it in enumerate(items, start=1):
        key = (norm_product(it.get("product", "")), it.get("qty"), it.get("unit_price"))
        if not key[0]:
            continue
        if key in seen:
            issues.append(issue("duplicate", i, it.get("product"), None, f"שורה {i} זהה לשורה {seen[key]} ({it.get('product')}) — ייתכן חיוב כפול"))
        else:
            seen[key] = i

    written_sum, correct_sum = r2(written_sum), r2(correct_sum)
    discount = extraction.get("discount") or 0.0
    subtotal = extraction.get("subtotal")
    if subtotal is not None and not same(subtotal, written_sum):
        issues.append(issue("subtotal", None, subtotal, written_sum, f"סכום השורות שנכתבו הוא {written_sum:g}, אבל נכתב סה\"כ {subtotal:g}"))

    base_written = r2((subtotal if subtotal is not None else written_sum) - discount)
    rate = extraction.get("vat_rate") or vat_rate
    vat = extraction.get("vat")
    if vat is not None:
        expected_vat = r2(base_written * rate / 100)
        if not same(vat, expected_vat):
            issues.append(issue("vat", None, vat, expected_vat, f"מע\"מ {rate:g}% על {base_written:g} הוא {expected_vat:g}, ולא {vat:g}"))

    grand = extraction.get("grand_total")
    if grand is not None:
        expected_grand = r2(base_written + (vat or 0))
        if not same(grand, expected_grand):
            issues.append(issue("grand_total", None, grand, expected_grand, f"הסה\"כ לתשלום לפי הסכומים שנכתבו הוא {expected_grand:g}, ולא {grand:g}"))

    correct_base = r2(correct_sum - discount)
    correct_total = r2(correct_base + (correct_base * rate / 100 if vat is not None else 0))
    return {"issues": issues, "correct_subtotal": correct_sum, "correct_total": correct_total}
