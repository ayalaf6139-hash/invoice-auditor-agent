import argparse
import sys
import uuid

from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command

from auditor.graph import build_graph

NUMERIC = {"qty", "unit_price", "line_total", "subtotal", "discount", "vat", "grand_total"}


def ask(prompt: str) -> str:
    try:
        return input(prompt).strip()
    except EOFError:
        return ""


def collect_decision(payload: dict) -> dict:
    print("\n=== נדרש אישור מנהל ===")
    print(payload["question"])
    for msg in payload["issues"]:
        print("  ✗", msg)
    print("\nשורות שנקראו:")
    for i, it in enumerate(payload["items"], start=1):
        print(f"  {i}. {it.get('product')} | כמות {it.get('qty')} | מחיר {it.get('unit_price')} | סה\"כ {it.get('line_total')}")
    choice = ask("\n[a] לאשר  [e] לתקן ערך  [r] לדחות > ").lower()
    if choice == "e":
        edits = []
        while True:
            field = ask("שדה לתיקון (qty / unit_price / line_total / product / subtotal / vat / grand_total), Enter לסיום > ")
            if not field:
                break
            row = None
            if field in {"qty", "unit_price", "line_total", "product"}:
                row = int(ask("מספר שורה > ") or 0)
            raw = ask("ערך נכון > ")
            value = float(raw) if field in NUMERIC else raw
            edits.append({"field": field, "row": row, "value": value})
        return {"action": "edit", "edits": edits}
    if choice == "r":
        return {"action": "reject", "note": ask("סיבת הדחייה > ")}
    return {"action": "approve", "note": ask("הערה (אפשר להשאיר ריק) > ")}


def main() -> None:
    parser = argparse.ArgumentParser(description="Invoice Auditor Agent")
    parser.add_argument("image", help="path to an invoice image")
    parser.add_argument("--version", choices=["v1", "v2"], default="v2")
    parser.add_argument("--max-attempts", type=int, default=2)
    args = parser.parse_args()

    graph = build_graph(checkpointer=MemorySaver())
    config = {"configurable": {"thread_id": str(uuid.uuid4())}, "run_name": "invoice_auditor", "tags": [args.version]}
    state = {"image_path": args.image, "prompt_version": args.version, "max_attempts": args.max_attempts, "auto_approve": False}

    result = graph.invoke(state, config)
    while "__interrupt__" in result:
        decision = collect_decision(result["__interrupt__"][0].value)
        result = graph.invoke(Command(resume=decision), config)

    print("\n" + result["report"])


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
