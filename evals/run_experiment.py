import argparse
import sys

from langsmith import Client

from auditor.config import DATASET_NAME, GEMINI_MODEL, ROOT
from auditor.graph import build_graph
from evals.evaluators import ALL

SETTINGS = {
    "v1": {"prompt_version": "v1", "max_attempts": 1, "description": "בסיס: פרומפט פשוט, בלי לולאת קריאה חוזרת"},
    "v2": {"prompt_version": "v2", "max_attempts": 2, "description": "שיפור: פרומפט שאוסר לתקן מספרים + לולאת קריאה חוזרת לשורות לא ברורות"},
}


def make_target(version: str):
    graph = build_graph()
    s = SETTINGS[version]

    def target(inputs: dict) -> dict:
        state = graph.invoke(
            {
                "image_path": str(ROOT / inputs["image_file"]),
                "prompt_version": s["prompt_version"],
                "max_attempts": s["max_attempts"],
                "auto_approve": True,
            },
            {"run_name": f"invoice_auditor_{version}", "tags": [version, "eval"]},
        )
        return {
            "extraction": state["extraction"],
            "issues": [{"type": x["type"], "row": x["row"], "message": x["message"]} for x in state["issues"]],
            "correct_total": state["correct_total"],
            "attempts": state["attempts"],
        }

    return target


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--version", choices=["v1", "v2"], required=True)
    parser.add_argument("--concurrency", type=int, default=1)
    args = parser.parse_args()
    s = SETTINGS[args.version]
    results = Client().evaluate(
        make_target(args.version),
        data=DATASET_NAME,
        evaluators=ALL,
        experiment_prefix=f"invoice-auditor-{args.version}",
        description=s["description"],
        metadata={"version": args.version, "model": GEMINI_MODEL, **{k: v for k, v in s.items() if k != "description"}},
        max_concurrency=args.concurrency,
    )
    print(results)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
