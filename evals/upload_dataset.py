import json
import sys

from langsmith import Client

from auditor.config import DATASET_NAME, ROOT

REF_KEYS = ("items", "subtotal", "discount", "vat_rate", "vat", "grand_total", "expected_issues", "correct_total")


def main() -> None:
    labels = json.loads((ROOT / "dataset" / "labels.json").read_text(encoding="utf-8"))
    client = Client()
    if client.has_dataset(dataset_name=DATASET_NAME):
        if "--replace" not in sys.argv:
            print(f"הדאטהסט {DATASET_NAME} כבר קיים. להחלפה: python -m evals.upload_dataset --replace")
            return
        client.delete_dataset(dataset_name=DATASET_NAME)
    dataset = client.create_dataset(
        dataset_name=DATASET_NAME,
        description="חשבוניות בכתב יד של חנות שעונים, עם טעויות חישוב וחיובים כפולים שהוכנסו בכוונה",
    )
    client.create_examples(
        dataset_id=dataset.id,
        examples=[
            {
                "inputs": {"image_file": x["image_file"]},
                "outputs": {k: x[k] for k in REF_KEYS},
                "metadata": {"id": x["id"], "scenario": x["scenario"]},
            }
            for x in labels
        ],
    )
    print(f"הועלו {len(labels)} דוגמאות לדאטהסט {DATASET_NAME}")


if __name__ == "__main__":
    main()
