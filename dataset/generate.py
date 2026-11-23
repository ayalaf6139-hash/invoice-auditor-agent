import json
import random
import sys
from pathlib import Path

from bidi import get_display
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
OUT = HERE / "images"
FONT_HE = HERE / "fonts" / "PlaypenSansHebrew-Hebrew.ttf"
FONT_LAT = HERE / "fonts" / "PlaypenSansHebrew-Latin.ttf"
VAT = 18

PRODUCTS = [
    ("שעוני QQ ילדים", 38),
    ("קסיו F-91W", 55),
    ("קסיו A158WEA", 89),
    ("G-Shock GA-2100", 420),
    ("רצועת עור חומה", 25),
    ("רצועת מתכת", 45),
    ("סוללה CR2032", 6.5),
    ("החלפת סוללה", 15),
    ("שעון קיר עגול", 79),
    ("שעון מעורר", 32),
    ("תיבת מתנה", 12),
    ("קסיו Edifice", 350),
]

SCENARIOS = (
    ["clean"] * 6
    + ["line_math"] * 5
    + ["subtotal"] * 3
    + ["duplicate"] * 2
    + ["vat"] * 2
    + ["line_math+grand_total"] * 2
)


def is_hebrew(ch: str) -> bool:
    return "֐" <= ch <= "׿"


class Hand:
    def __init__(self, size: int, rnd: random.Random):
        self.he = ImageFont.truetype(str(FONT_HE), size)
        self.lat = ImageFont.truetype(str(FONT_LAT), size)
        self.rnd = rnd

    def font(self, ch: str):
        return self.he if is_hebrew(ch) else self.lat

    def width(self, text: str) -> float:
        return sum(self.font(c).getlength(c) for c in get_display(text))

    def write_right(self, draw: ImageDraw.ImageDraw, x_right: float, y: float, text: str, ink):
        visual = get_display(text)
        x = x_right - self.width(text)
        for ch in visual:
            jitter = self.rnd.uniform(-1.6, 1.6)
            draw.text((x, y + jitter), ch, font=self.font(ch), fill=ink)
            x += self.font(ch).getlength(ch) + self.rnd.uniform(-0.4, 0.6)


def num_text(value: float) -> str:
    return f"{value:.2f}".rstrip("0").rstrip(".")


def wrong_value(correct: float, rnd: random.Random) -> float:
    options = [
        round(correct / 10) * 10 - 10 if correct > 20 else correct + 10,
        correct + rnd.choice([-1, 1]) * rnd.choice([2, 5, 10]),
        float(str(int(correct))[::-1]) if correct >= 10 and str(int(correct)) != str(int(correct))[::-1] and correct == int(correct) else correct + 9,
    ]
    value = round(rnd.choice(options), 2)
    return value if abs(value - correct) > 0.01 and value > 0 else round(correct + 10, 2)


def make_invoice(idx: int, scenario: str, rnd: random.Random) -> dict:
    n_rows = rnd.randint(2, 5)
    chosen = rnd.sample(PRODUCTS, n_rows)
    items = []
    for name, price in chosen:
        qty = rnd.choice([1, 1, 2, 2, 3, 4, 5, 6, 10, 12])
        items.append({"qty": qty, "product": name, "unit_price": price, "line_total": round(qty * price, 2), "unclear": False})

    issues = []
    if scenario == "duplicate":
        dup_from = rnd.randrange(len(items))
        items.append(dict(items[dup_from]))
        issues.append({"type": "duplicate", "row": len(items)})

    if scenario.startswith("line_math"):
        row = rnd.randrange(len(items))
        items[row]["line_total"] = wrong_value(items[row]["line_total"], rnd)
        issues.append({"type": "line_math", "row": row + 1})

    written_sum = round(sum(it["line_total"] for it in items), 2)
    correct_sum = round(sum(it["qty"] * it["unit_price"] for it in items), 2)
    subtotal = written_sum
    if scenario == "subtotal":
        subtotal = wrong_value(written_sum, rnd)
        issues.append({"type": "subtotal", "row": None})

    with_vat = scenario == "vat" or rnd.random() < 0.5
    vat = round(subtotal * VAT / 100, 2) if with_vat else None
    if scenario == "vat":
        vat = wrong_value(vat, rnd)
        issues.append({"type": "vat", "row": None})

    grand = round(subtotal + (vat or 0), 2)
    if scenario == "line_math+grand_total":
        grand = wrong_value(grand, rnd)
        issues.append({"type": "grand_total", "row": None})

    correct_total = round(correct_sum * (1 + VAT / 100), 2) if with_vat else correct_sum
    return {
        "id": f"inv_{idx:02d}",
        "scenario": scenario,
        "business": "Friedman Watches",
        "invoice_number": str(1040 + idx),
        "date": f"{rnd.randint(1, 28)}/{rnd.randint(1, 12)}/26",
        "items": items,
        "subtotal": subtotal,
        "discount": None,
        "vat_rate": VAT if with_vat else None,
        "vat": vat,
        "grand_total": grand,
        "expected_issues": issues,
        "correct_total": round(correct_total, 2),
    }


def render(inv: dict, path: Path, rnd: random.Random) -> None:
    w, h = 1100, 1450
    paper = Image.new("RGB", (w, h), (252, 250, 243))
    d = ImageDraw.Draw(paper)
    for y in range(230, h - 60, 62):
        d.line([(40, y), (w - 40, y)], fill=(196, 214, 236), width=2)
    d.line([(w - 110, 0), (w - 110, h)], fill=(230, 170, 170), width=2)

    ink = rnd.choice([(28, 40, 110), (20, 30, 80), (35, 35, 45)])
    big, mid = Hand(54, rnd), Hand(40, rnd)
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)

    big.write_right(ld, w - 140, 60, inv["business"], ink)
    mid.write_right(ld, w - 140, 140, f"חשבונית מס' {inv['invoice_number']}", ink)
    mid.write_right(ld, 420, 140, f"תאריך {inv['date']}", ink)

    cols = {"qty": w - 140, "product": w - 260, "unit_price": 400, "line_total": 200}
    y = 185
    for key, label in (("qty", "כמות"), ("product", "פריט"), ("unit_price", "מחיר"), ("line_total", "סה\"כ")):
        mid.write_right(ld, cols[key], y, label, ink)

    y = 245
    for it in inv["items"]:
        dy = rnd.uniform(-4, 4)
        mid.write_right(ld, cols["qty"] + rnd.uniform(-6, 6), y + dy, num_text(it["qty"]), ink)
        mid.write_right(ld, cols["product"] + rnd.uniform(-6, 6), y + dy, it["product"], ink)
        mid.write_right(ld, cols["unit_price"] + rnd.uniform(-6, 6), y + dy, num_text(it["unit_price"]), ink)
        mid.write_right(ld, cols["line_total"] + rnd.uniform(-6, 6), y + dy, num_text(it["line_total"]), ink)
        y += 62

    y += 40
    ld.line([(120, y - 12), (520, y - 12)], fill=ink, width=3)
    rows = [("סה\"כ", inv["subtotal"])]
    if inv["vat"] is not None:
        rows.append((f"מע\"מ {VAT}%", inv["vat"]))
        rows.append(("לתשלום", inv["grand_total"]))
    elif abs(inv["grand_total"] - inv["subtotal"]) > 0.01:
        rows.append(("לתשלום", inv["grand_total"]))
    for label, value in rows:
        mid.write_right(ld, 560, y, label, ink)
        mid.write_right(ld, cols["line_total"], y, num_text(value), ink)
        y += 62

    layer = layer.rotate(rnd.uniform(-1.2, 1.2), resample=Image.BICUBIC, center=(w / 2, h / 2))
    paper.paste(layer, (0, 0), layer)
    paper = paper.rotate(rnd.uniform(-2.5, 2.5), resample=Image.BICUBIC, expand=True, fillcolor=(90, 80, 70))
    paper = paper.filter(ImageFilter.GaussianBlur(rnd.uniform(0.3, 0.9)))
    paper.save(path, "JPEG", quality=82)


def main(seed: int = 7) -> None:
    rnd = random.Random(seed)
    OUT.mkdir(parents=True, exist_ok=True)
    scenarios = SCENARIOS[:]
    rnd.shuffle(scenarios)
    labels = []
    for i, scenario in enumerate(scenarios, start=1):
        inv = make_invoice(i, scenario, rnd)
        image_file = f"dataset/images/{inv['id']}.jpg"
        render(inv, HERE.parent / image_file, rnd)
        inv["image_file"] = image_file
        labels.append(inv)
    (HERE / "labels.json").write_text(json.dumps(labels, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"נוצרו {len(labels)} חשבוניות ב-{OUT}")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 7)
