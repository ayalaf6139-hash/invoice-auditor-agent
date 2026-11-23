PROMPT_V1 = """Read this invoice image and extract the business name, invoice number, date, the line items (quantity, product, unit price, line total), the subtotal, VAT and the grand total."""

PROMPT_V2 = """You are reading a photo of a HANDWRITTEN invoice from a small watch shop. Text is usually Hebrew, written right to left. Product names may mix Hebrew, English letters and digits.

Columns from right to left: quantity, product, unit price, line total.

Transcribe exactly what is WRITTEN on the paper.
CRITICAL: never correct, recalculate, round or complete any number. If a written line total, subtotal, VAT or grand total is mathematically wrong, return the wrong value exactly as written. A separate program checks the arithmetic, so a silently corrected number hides a real mistake.
If the same line appears twice, return it twice.
Use null for anything that is not written.
Set "unclear" to true for any line where some handwriting was hard to read."""

REREAD_HINT = """A previous reading of this invoice had problems in these lines (1-based): {rows}.
Problems: {problems}.
Look again carefully at those lines and return the full invoice again, following all the rules above."""


def prompt_for(version: str) -> str:
    return PROMPT_V1 if version == "v1" else PROMPT_V2
