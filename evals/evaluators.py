NUM_FIELDS = ("qty", "unit_price", "line_total")
TOTAL_FIELDS = ("subtotal", "vat", "grand_total")


def close(a, b) -> bool:
    if a is None or b is None:
        return a is None and b is None
    return abs(float(a) - float(b)) < 0.011


def issue_keys(issues) -> set:
    return {(x["type"], x.get("row")) for x in issues or []}


def extraction_accuracy(outputs: dict, reference_outputs: dict) -> dict:
    got = outputs.get("extraction") or {}
    ref_items = reference_outputs.get("items") or []
    got_items = got.get("items") or []
    total = matched = 0
    for i, ref in enumerate(ref_items):
        it = got_items[i] if i < len(got_items) else {}
        for f in NUM_FIELDS:
            total += 1
            matched += close(it.get(f), ref.get(f))
    for f in TOTAL_FIELDS:
        if reference_outputs.get(f) is not None:
            total += 1
            matched += close(got.get(f), reference_outputs.get(f))
    extra_rows = max(0, len(got_items) - len(ref_items))
    total += extra_rows
    return {"key": "extraction_accuracy", "score": matched / total if total else 1.0}


def error_recall(outputs: dict, reference_outputs: dict) -> dict:
    expected = issue_keys(reference_outputs.get("expected_issues"))
    found = issue_keys(outputs.get("issues"))
    score = 1.0 if not expected else len(expected & found) / len(expected)
    return {"key": "error_recall", "score": score}


def no_false_alarms(outputs: dict, reference_outputs: dict) -> dict:
    expected = issue_keys(reference_outputs.get("expected_issues"))
    found = issue_keys(outputs.get("issues"))
    return {"key": "no_false_alarms", "score": 0.0 if found - expected else 1.0}


def audit_exact(outputs: dict, reference_outputs: dict) -> dict:
    expected = issue_keys(reference_outputs.get("expected_issues"))
    found = issue_keys(outputs.get("issues"))
    return {"key": "audit_exact", "score": 1.0 if expected == found else 0.0}


def correct_total(outputs: dict, reference_outputs: dict) -> dict:
    return {"key": "correct_total", "score": 1.0 if close(outputs.get("correct_total"), reference_outputs.get("correct_total")) else 0.0}


ALL = [extraction_accuracy, error_recall, no_false_alarms, audit_exact, correct_total]
