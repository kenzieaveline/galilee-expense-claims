"""Generates the fictional sample receipts used to test and demo the app.
All merchants are invented. Run: python tools/make_sample_receipts.py"""
import hashlib
import json
import shutil
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent.parent / "sample_receipts"
OUT.mkdir(exist_ok=True)
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"

# (file, header lines, date text, items [(desc, amount)], currency symbol, total, fields, test case)
R = [
 ("r01_staff_lunch.png", ["KOPI & CO BISTRO", "12 Telok Ayer St, Singapore"], "25/11/2026 12:48",
  [("Nasi lemak set x2", 23.80), ("Iced kopi x2", 7.60), ("Laksa", 11.40)], "S$", 42.80,
  {"merchant": "Kopi & Co Bistro", "receipt_date": "2026-11-25", "amount": 42.80, "currency": "SGD", "category": "Meals (staff)", "has_alcohol": False, "line_items": "2x nasi lemak set, 2x iced kopi, laksa", "confidence": 0.97},
  "Clean claim: should pass straight to approval"),
 ("r02_taxi.png", ["LIONCITY TAXI PTE LTD", "Trip receipt"], "18/11/2026 08:15",
  [("Raffles Place -> Changi Business Park", 24.30), ("Peak hour surcharge", 4.20)], "S$", 28.50,
  {"merchant": "LionCity Taxi", "receipt_date": "2026-11-18", "amount": 28.50, "currency": "SGD", "category": "Local transport", "has_alcohol": False, "line_items": "Taxi trip incl. peak surcharge", "confidence": 0.95},
  "Clean claim"),
 ("r03_client_dinner.png", ["MARINA GRILL HOUSE", "8 Bayfront Walk, Singapore"], "24/11/2026 20:31",
  [("Set dinner x4", 248.00), ("Bottle red wine", 98.00), ("Service charge 10%", 34.60), ("GST 9% included", 0.00)], "S$", 380.60,
  {"merchant": "Marina Grill House", "receipt_date": "2026-11-24", "amount": 380.60, "currency": "SGD", "category": "Client entertainment", "has_alcohol": True, "line_items": "4x set dinner, bottle of red wine, service charge", "confidence": 0.94},
  "Client entertainment with wine: allowed, but attendees must be named"),
 ("r04_old_stationery.png", ["ORCHARD PAPER CO.", "Office & stationery supplies"], "18/09/2026 16:02",
  [("A4 paper 5 reams", 32.50), ("Ink cartridges", 32.40)], "S$", 64.90,
  {"merchant": "Orchard Paper Co.", "receipt_date": "2026-09-18", "amount": 64.90, "currency": "SGD", "category": "Office supplies", "has_alcohol": False, "line_items": "A4 paper, ink cartridges", "confidence": 0.96},
  "Late submission: receipt older than 30 days"),
 ("r05_hotel_phnom_penh.png", ["RIVERSIDE HOTEL PHNOM PENH", "Sisowath Quay, Phnom Penh"], "24/11/2026",
  [("Deluxe room 1 night", 285.00), ("Tax & service", 25.00)], "USD ", 310.00,
  {"merchant": "Riverside Hotel Phnom Penh", "receipt_date": "2026-11-24", "amount": 310.00, "currency": "USD", "category": "Travel - accommodation", "has_alcohol": False, "line_items": "1 night deluxe room incl. tax", "confidence": 0.93},
  "Foreign currency (USD) converted; over the per-night accommodation limit"),
 ("r06_conference.png", ["ASIA WEALTH FORUM 2026", "Delegate registration - Invoice AWF-1182"], "20/11/2026",
  [("Full delegate pass", 950.00)], "USD ", 950.00,
  {"merchant": "Asia Wealth Forum 2026", "receipt_date": "2026-11-20", "amount": 950.00, "currency": "USD", "category": "Training & conferences", "has_alcohol": False, "line_items": "Full delegate pass", "confidence": 0.98},
  "Above S$1,000 after conversion: needs a second approval"),
 ("r08_weekend_bar.png", ["HARBOUR BAR & KITCHEN", "Keppel Bay, Singapore"], "21/11/2026 22:40",
  [("Craft beer x4", 64.00), ("Fries", 14.00), ("Service + GST", 17.00)], "S$", 95.00,
  {"merchant": "Harbour Bar & Kitchen", "receipt_date": "2026-11-21", "amount": 95.00, "currency": "SGD", "category": "Meals (staff)", "has_alcohol": True, "line_items": "4x craft beer, fries", "confidence": 0.95},
  "Multiple flags: weekend, alcohol on a staff meal, over the meal limit"),
 ("r09_kl_ride.png", ["KL RIDE SDN BHD", "E-receipt"], "25/11/2026 09:05",
  [("KLCC -> Bangsar South", 38.00), ("Booking fee", 7.00)], "RM ", 45.00,
  {"merchant": "KL Ride", "receipt_date": "2026-11-25", "amount": 45.00, "currency": "MYR", "category": "Local transport", "has_alcohol": False, "line_items": "Ride KLCC to Bangsar South", "confidence": 0.92},
  "Malaysian ringgit converted; otherwise clean"),
]


def draw(fn, header, dt, items, sym, total):
    W, H = 520, 260 + 34 * len(items)
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    fb, f = ImageFont.truetype(BOLD, 22), ImageFont.truetype(FONT, 17)
    y = 24
    d.text((W / 2, y), header[0], font=fb, fill="black", anchor="mt"); y += 34
    for h in header[1:]:
        d.text((W / 2, y), h, font=f, fill="black", anchor="mt"); y += 26
    d.text((24, y), f"Date: {dt}", font=f, fill="black"); y += 30
    d.line((24, y, W - 24, y), fill="black"); y += 14
    for desc, amt in items:
        d.text((24, y), desc[:34], font=f, fill="black")
        if amt:
            d.text((W - 24, y), f"{amt:,.2f}", font=f, fill="black", anchor="ra")
        y += 34
    d.line((24, y, W - 24, y), fill="black"); y += 14
    d.text((24, y), "TOTAL", font=fb, fill="black")
    d.text((W - 24, y), f"{sym}{total:,.2f}", font=fb, fill="black", anchor="ra"); y += 40
    d.text((W / 2, y), "Thank you!", font=f, fill="black", anchor="mt")
    img.save(OUT / fn)


expected, cases = {}, []
for fn, header, dt, items, sym, total, fields, case in R:
    draw(fn, header, dt, items, sym, total)
    h = hashlib.sha256((OUT / fn).read_bytes()).hexdigest()
    expected[h] = {"file": fn, "fields": fields}
    cases.append((fn, case))

# r07 is a byte-identical resubmission of r01 -> duplicate test
shutil.copy(OUT / "r01_staff_lunch.png", OUT / "r07_lunch_resubmitted.png")
cases.insert(6, ("r07_lunch_resubmitted.png", "Exact duplicate of r01: should be blocked"))

(OUT / "expected_extractions.json").write_text(json.dumps(expected, indent=2))
(OUT / "TEST_CASES.md").write_text("# Sample receipts and what each one tests\n\nAll merchants are fictional.\n\n| File | What it tests |\n|---|---|\n"
                                   + "\n".join(f"| {a} | {b} |" for a, b in cases) + "\n")
print("made", len(cases), "receipts")
