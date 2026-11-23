def fmt(value) -> str:
    if value is None:
        return "—"
    return f"{value:,.2f}".rstrip("0").rstrip(".")


def build_report(extraction: dict, issues: list[dict], correct_total: float, status: str, note: str = "") -> str:
    lines = []
    head = " | ".join(x for x in [extraction.get("business"), extraction.get("invoice_number") and f"חשבונית {extraction['invoice_number']}", extraction.get("date")] if x)
    if head:
        lines.append(head)
    lines.append("-" * 32)
    for i, it in enumerate(extraction.get("items") or [], start=1):
        lines.append(f"{i}. {it.get('product') or 'מוצר'}: {fmt(it.get('qty'))} × {fmt(it.get('unit_price'))} = {fmt(it.get('line_total'))}")
    lines.append("-" * 32)
    for label, key in (("סה\"כ לפני מע\"מ", "subtotal"), ("הנחה", "discount"), ("מע\"מ", "vat"), ("סה\"כ לתשלום", "grand_total")):
        if extraction.get(key) is not None:
            lines.append(f"{label}: {fmt(extraction[key])}")
    lines.append("")
    if issues:
        lines.append(f"נמצאו {len(issues)} בעיות:")
        lines.extend(f"✗ {x['message']}" for x in issues)
    else:
        lines.append("✓ כל החישובים נכונים")
    lines.append(f"הסכום הנכון לתשלום: {fmt(correct_total)}")
    status_text = {"approved": "אושר", "auto": "נבדק אוטומטית", "rejected": "נדחה על ידי המנהל", "clean": "תקין"}.get(status, status)
    lines.append(f"סטטוס: {status_text}")
    if note:
        lines.append(f"הערת המנהל: {note}")
    return "\n".join(lines)
