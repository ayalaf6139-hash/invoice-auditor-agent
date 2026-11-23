from typing import Literal, Optional, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from .audit import audit_invoice, problem_rows
from .config import VAT_RATE
from .extractor import Extractor, gemini_extractor
from .prompts import REREAD_HINT
from .report import build_report


class AuditState(TypedDict, total=False):
    image_path: str
    prompt_version: str
    max_attempts: int
    auto_approve: bool
    attempts: int
    extraction: dict
    reread_hint: Optional[str]
    needs_reread: bool
    issues: list
    correct_total: float
    human_action: str
    human_note: str
    status: str
    report: str


EDITABLE = {"qty", "unit_price", "line_total", "product"}
TOTALS = {"subtotal", "discount", "vat", "grand_total"}


def build_graph(extractor: Extractor = gemini_extractor, checkpointer=None):
    def extract(state: AuditState) -> AuditState:
        attempts = state.get("attempts", 0) + 1
        data = extractor(state["image_path"], state.get("prompt_version", "v2"), state.get("reread_hint"))
        return {"extraction": data, "attempts": attempts}

    def validate(state: AuditState) -> AuditState:
        rows, problems = problem_rows(state["extraction"])
        can_retry = state.get("attempts", 1) < state.get("max_attempts", 2)
        if rows and can_retry:
            hint = REREAD_HINT.format(rows=", ".join(map(str, rows)), problems="; ".join(problems))
            return {"needs_reread": True, "reread_hint": hint}
        return {"needs_reread": False, "reread_hint": None}

    def audit(state: AuditState) -> AuditState:
        result = audit_invoice(state["extraction"], VAT_RATE)
        return {"issues": result["issues"], "correct_total": result["correct_total"]}

    def human_review(state: AuditState) -> AuditState:
        decision = interrupt(
            {
                "question": "נמצאו בעיות בחשבונית. לאשר, לתקן ערך שנקרא לא נכון, או לדחות?",
                "issues": [x["message"] for x in state["issues"]],
                "items": state["extraction"].get("items", []),
            }
        )
        action = (decision or {}).get("action", "approve")
        note = (decision or {}).get("note", "")
        if action == "edit":
            extraction = {**state["extraction"], "items": [dict(x) for x in state["extraction"].get("items", [])]}
            for edit in decision.get("edits", []):
                field, value = edit.get("field"), edit.get("value")
                if field in TOTALS:
                    extraction[field] = value
                elif field in EDITABLE and edit.get("row"):
                    idx = int(edit["row"]) - 1
                    if 0 <= idx < len(extraction["items"]):
                        extraction["items"][idx][field] = value
                        extraction["items"][idx]["unclear"] = False
            return {"extraction": extraction, "human_action": "edit", "human_note": note}
        return {"human_action": action, "human_note": note}

    def report(state: AuditState) -> AuditState:
        if state.get("human_action") == "reject":
            status = "rejected"
        elif state.get("human_action") == "approve":
            status = "approved"
        elif state.get("issues"):
            status = "auto"
        else:
            status = "clean"
        text = build_report(state["extraction"], state.get("issues", []), state.get("correct_total", 0), status, state.get("human_note", ""))
        return {"status": status, "report": text}

    def after_validate(state: AuditState) -> Literal["extract", "audit"]:
        return "extract" if state.get("needs_reread") else "audit"

    def after_audit(state: AuditState) -> Literal["human_review", "report"]:
        if state.get("issues") and not state.get("auto_approve"):
            return "human_review"
        return "report"

    def after_review(state: AuditState) -> Literal["audit", "report"]:
        return "audit" if state.get("human_action") == "edit" else "report"

    g = StateGraph(AuditState)
    g.add_node("extract", extract)
    g.add_node("validate", validate)
    g.add_node("audit", audit)
    g.add_node("human_review", human_review)
    g.add_node("report", report)
    g.add_edge(START, "extract")
    g.add_edge("extract", "validate")
    g.add_conditional_edges("validate", after_validate)
    g.add_conditional_edges("audit", after_audit)
    g.add_conditional_edges("human_review", after_review)
    g.add_edge("report", END)
    return g.compile(checkpointer=checkpointer)
