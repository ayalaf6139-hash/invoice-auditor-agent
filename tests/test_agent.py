import copy
import json
import uuid

from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command

from auditor.audit import audit_invoice
from auditor.config import ROOT
from auditor.graph import build_graph
from evals.evaluators import ALL

LABELS = {x["id"]: x for x in json.loads((ROOT / "dataset" / "labels.json").read_text(encoding="utf-8"))}


def label_extraction(label: dict) -> dict:
    keys = ("business", "invoice_number", "date", "items", "subtotal", "discount", "vat_rate", "vat", "grand_total")
    return copy.deepcopy({k: label[k] for k in keys})


def faithful_reader(label: dict):
    def read(path, version, hint=None):
        return label_extraction(label)

    return read


def correcting_reader(label: dict):
    def read(path, version, hint=None):
        data = label_extraction(label)
        for it in data["items"]:
            it["line_total"] = round(it["qty"] * it["unit_price"], 2)
        return data

    return read


def test_audit_finds_exactly_the_injected_issues():
    for label in LABELS.values():
        found = {(x["type"], x["row"]) for x in audit_invoice(label_extraction(label))["issues"]}
        expected = {(x["type"], x["row"]) for x in label["expected_issues"]}
        assert found == expected, label["id"]
        assert abs(audit_invoice(label_extraction(label))["correct_total"] - label["correct_total"]) < 0.011, label["id"]


def test_user_example_3_times_38():
    data = {"items": [{"qty": 3, "product": "שעוני QQ ילדים", "unit_price": 38, "line_total": 100}]}
    issues = audit_invoice(data)["issues"]
    assert issues[0]["type"] == "line_math" and issues[0]["expected"] == 114


def test_reread_loop_runs_until_lines_are_clear():
    label = LABELS["inv_05"]
    calls = []

    def reader(path, version, hint=None):
        calls.append(hint)
        data = label_extraction(label)
        if len(calls) == 1:
            data["items"][0]["unclear"] = True
            data["items"][0]["line_total"] = None
        return data

    out = build_graph(reader).invoke({"image_path": "x", "prompt_version": "v2", "max_attempts": 2, "auto_approve": True})
    assert len(calls) == 2 and calls[1] and "1" in calls[1]
    assert {(x["type"], x["row"]) for x in out["issues"]} == {("line_math", 1)}


def test_interrupt_edit_then_approve():
    label = LABELS["inv_08"]
    real_total = label["items"][0]["line_total"]

    def misreader(path, version, hint=None):
        data = label_extraction(label)
        data["items"][0]["line_total"] = real_total + 50
        return data

    graph = build_graph(misreader, checkpointer=MemorySaver())
    cfg = {"configurable": {"thread_id": str(uuid.uuid4())}}
    first = graph.invoke({"image_path": "x", "prompt_version": "v2", "max_attempts": 2, "auto_approve": False}, cfg)
    assert "__interrupt__" in first
    second = graph.invoke(Command(resume={"action": "edit", "edits": [{"field": "line_total", "row": 1, "value": real_total}]}), cfg)
    assert "__interrupt__" not in second
    assert second["status"] == "clean" and not second["issues"]


def test_interrupt_reject():
    label = LABELS["inv_05"]
    graph = build_graph(faithful_reader(label), checkpointer=MemorySaver())
    cfg = {"configurable": {"thread_id": str(uuid.uuid4())}}
    graph.invoke({"image_path": "x", "auto_approve": False}, cfg)
    out = graph.invoke(Command(resume={"action": "reject", "note": "לבדוק מול הספק"}), cfg)
    assert out["status"] == "rejected" and "לבדוק מול הספק" in out["report"]


def test_evaluators_punish_a_reader_that_fixes_numbers():
    label = LABELS["inv_05"]
    ref = {k: label[k] for k in ("items", "subtotal", "vat", "grand_total", "expected_issues", "correct_total")}
    good = build_graph(faithful_reader(label)).invoke({"image_path": "x", "auto_approve": True})
    bad = build_graph(correcting_reader(label)).invoke({"image_path": "x", "auto_approve": True})
    score = lambda st: {e(st, ref)["key"]: e(st, ref)["score"] for e in ALL}
    g, b = score(good), score(bad)
    assert g["audit_exact"] == 1.0 and g["error_recall"] == 1.0
    assert b["error_recall"] < 1.0 and b["extraction_accuracy"] < 1.0
