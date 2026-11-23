import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent

load_dotenv(ROOT / ".env", override=True)

try:
    import truststore

    truststore.inject_into_ssl()
except ImportError:
    pass

GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash")
VAT_RATE = float(os.getenv("VAT_RATE", "18"))
DATASET_NAME = os.getenv("LANGSMITH_DATASET", "invoice-auditor-handwritten")
