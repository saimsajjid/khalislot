"""Deterministic mock data generator for KhaliSlot (DevFest Pakistan '26).

Creates:
- data/merchants.json (20 Pakistani merchants)
- data/offers.json (50 offers)
- data/customers.json (40 customers)
- data/redemptions.json (300 redemptions over the last 90 days)
- data/catalog.json (perishable stock items & bookable slots for rescue campaigns)
- data/campaigns.json (starts empty [])
"""

from __future__ import annotations

import json
import random
from datetime import date, datetime, timedelta
from pathlib import Path

SEED = 2026
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
TODAY = date(2026, 12, 19)


MERCHANTS = [
    {"id": "M01", "name": "Chai & Crumb Bakery", "category": "cafe", "city": "Lahore", "area": "Gulberg"},
    {"id": "M02", "name": "GlowHaus Salon & Spa", "category": "salon", "city": "Lahore", "area": "DHA Phase 5"},
    {"id": "M03", "name": "Koyla & Spice BBQ", "category": "restaurant", "city": "Lahore", "area": "MM Alam Road"},
    {"id": "M04", "name": "Roast Theory Coffee", "category": "cafe", "city": "Lahore", "area": "Model Town"},
    {"id": "M05", "name": "Tandoor Terrace", "category": "restaurant", "city": "Lahore", "area": "Johar Town"},
    {"id": "M06", "name": "IronPeak Fitness Club", "category": "fitness", "city": "Lahore", "area": "DHA Phase 6"},
    {"id": "M07", "name": "Velvet Thread Boutique", "category": "retail", "city": "Lahore", "area": "Gulberg"},
    {"id": "M08", "name": "Noor Beauty Lounge", "category": "salon", "city": "Karachi", "area": "Clifton"},
    {"id": "M09", "name": "Buns & Brisket", "category": "restaurant", "city": "Karachi", "area": "DHA Phase 6"},
    {"id": "M10", "name": "Karachi Bakehouse", "category": "cafe", "city": "Karachi", "area": "Bahadurabad"},
    {"id": "M11", "name": "Khaas Craft Studio", "category": "retail", "city": "Karachi", "area": "Zamzama"},
    {"id": "M12", "name": "Pulse Studio Gym", "category": "fitness", "city": "Karachi", "area": "PECHS"},
    {"id": "M13", "name": "Desi Hearth Kitchen", "category": "restaurant", "city": "Islamabad", "area": "F-6 Markaz"},
    {"id": "M14", "name": "Margalla Brew Bar", "category": "cafe", "city": "Islamabad", "area": "F-7 Markaz"},
    {"id": "M15", "name": "Aura Men's Grooming", "category": "salon", "city": "Islamabad", "area": "F-10 Markaz"},
    {"id": "M16", "name": "FlexZone Pilates", "category": "fitness", "city": "Islamabad", "area": "E-7"},
    {"id": "M17", "name": "Zari Loom Retail", "category": "retail", "city": "Islamabad", "area": "Blue Area"},
    {"id": "M18", "name": "Chaska Pizza Lab", "category": "restaurant", "city": "Lahore", "area": "Bahria Town"},
    {"id": "M19", "name": "Saffron Patisserie", "category": "cafe", "city": "Lahore", "area": "Cantt"},
    {"id": "M20", "name": "Serene Skin Clinic", "category": "salon", "city": "Lahore", "area": "Gulberg"},
]

AREAS_BY_CITY = {
    "Lahore": ["Gulberg", "DHA Phase 5", "DHA Phase 6", "MM Alam Road", "Model Town", "Johar Town", "Cantt", "Bahria Town"],
    "Karachi": ["Clifton", "DHA Phase 6", "Bahadurabad", "Zamzama", "PECHS"],
    "Islamabad": ["F-6 Markaz", "F-7 Markaz", "F-10 Markaz", "E-7", "Blue Area"],
}

FIRST_NAMES = [
    "Ayesha", "Bilal", "Zainab", "Hamza", "Fatima", "Usman", "Hira", "Saad",
    "Mahnoor", "Ali", "Sana", "Fawad", "Areeba", "Taha", "Nimra", "Hassan",
    "Eman", "Omar", "Kiran", "Danish", "Iqra", "Salman", "Laiba", "Ahsan",
    "Maryam", "Farhan", "Sadia", "Junaid", "Anam", "Rehan", "Amna", "Waleed",
    "Hania", "Zeeshan", "Rida", "Kamran", "Mehwish", "Nabeel", "Bushra", "Arsalan",
]

LAST_NAMES = [
    "Khan", "Ahmed", "Malik", "Sheikh", "Butt", "Raza", "Siddiqui", "Hussain",
    "Tariq", "Qureshi", "Chaudhry", "Abbasi", "Nawaz", "Mirza", "Farooq", "Zafar",
]

INTEREST_POOL = [
    "desserts", "brownies", "coffee", "chai", "bbq", "burgers", "biryani",
    "pizza", "salon", "skincare", "haircut", "grooming", "fitness", "pilates",
    "brunch", "ethnic wear", "street food", "pastries",
]

OFFER_TEMPLATES = {
    "cafe": [
        ("Buy 1 Get 1 Fudge Brownie Box", "bogo", 50, 900),
        ("30% Off Artisan Coffee & Pastry", "percent_off", 30, 800),
        ("Free Iced Latte with Brunch Platter", "free_item", 550, 1500),
    ],
    "restaurant": [
        ("Buy 1 Get 1 Main Course", "bogo", 50, 2200),
        ("25% Off Family Platter", "percent_off", 25, 3000),
        ("Free Mint Margarita Pitcher", "free_item", 650, 2500),
    ],
    "salon": [
        ("Buy 1 Get 1 Blow-Dry & Styling", "bogo", 50, 2500),
        ("30% Off Hydra Facial Slot", "percent_off", 30, 4500),
        ("Free Beard Trim with Executive Haircut", "free_item", 700, 1800),
    ],
    "retail": [
        ("20% Off Pret Collection", "percent_off", 20, 4000),
        ("Buy 1 Get 1 Summer Stole", "bogo", 50, 2800),
        ("Free Gift Wrapping & Tote", "free_item", 800, 5000),
    ],
    "fitness": [
        ("Buy 1 Get 1 Day Pass", "bogo", 50, 1500),
        ("25% Off Personal Training Pack", "percent_off", 25, 6000),
        ("Free Protein Shake with Trial Class", "free_item", 600, 1800),
    ],
}

VALID_DAY_OPTIONS = [
    ["Mon", "Tue", "Wed", "Thu"],
    ["Mon", "Tue", "Wed", "Thu", "Fri"],
    ["Fri", "Sat", "Sun"],
    ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
]

TIERS = ["classic", "gold", "platinum"]

CATALOG_ITEMS = [
    # M01: Chai & Crumb Bakery (Lahore, Gulberg) — Hero Perishable Demo
    {
        "id": "CAT01",
        "merchant_id": "M01",
        "name": "Fudge Brownie Box (2pc)",
        "aliases": ["brownie", "brownies", "fudge brownie", "chocolate brownie", "desert", "dessert"],
        "kind": "perishable",
        "unit_price": 600,
        "cost_floor": 320,
        "default_closing_time": "21:00",
        "category": "desserts",
        "unit_label": "boxes",
    },
    {
        "id": "CAT02",
        "merchant_id": "M01",
        "name": "Almond Croissant",
        "aliases": ["croissant", "croissants", "pastry", "pastries", "bakery"],
        "kind": "perishable",
        "unit_price": 450,
        "cost_floor": 230,
        "default_closing_time": "21:00",
        "category": "pastries",
        "unit_label": "pcs",
    },
    {
        "id": "CAT03",
        "merchant_id": "M01",
        "name": "Lotus Cheesecake Slice",
        "aliases": ["cheesecake", "cake", "lotus cake", "cake slice"],
        "kind": "perishable",
        "unit_price": 750,
        "cost_floor": 400,
        "default_closing_time": "21:00",
        "category": "desserts",
        "unit_label": "slices",
    },
    # M02: GlowHaus Salon & Spa (Lahore, DHA Phase 5) — Hero Dead-Slot Demo
    {
        "id": "CAT04",
        "merchant_id": "M02",
        "name": "Hydra Glow Facial Slot (60 min)",
        "aliases": ["facial", "hydra facial", "slot", "slots", "appointment", "skin"],
        "kind": "slot",
        "unit_price": 5500,
        "cost_floor": 3000,
        "default_closing_time": "20:00",
        "category": "skincare",
        "unit_label": "slots",
    },
    {
        "id": "CAT05",
        "merchant_id": "M02",
        "name": "Blow-Dry & Styling Slot",
        "aliases": ["blowdry", "blow-dry", "hair", "styling", "salon slot"],
        "kind": "slot",
        "unit_price": 2800,
        "cost_floor": 1500,
        "default_closing_time": "20:00",
        "category": "salon",
        "unit_label": "slots",
    },
    {
        "id": "CAT06",
        "merchant_id": "M02",
        "name": "Express Mani-Pedi Slot",
        "aliases": ["mani", "pedi", "manipedi", "nails", "manicure", "pedicure"],
        "kind": "slot",
        "unit_price": 3200,
        "cost_floor": 1700,
        "default_closing_time": "20:00",
        "category": "salon",
        "unit_label": "slots",
    },
    # M03: Koyla & Spice BBQ
    {
        "id": "CAT07",
        "merchant_id": "M03",
        "name": "Smoked Malai Boti Platter",
        "aliases": ["malai boti", "bbq", "platter", "boti", "tikka", "dinner"],
        "kind": "perishable",
        "unit_price": 1800,
        "cost_floor": 980,
        "default_closing_time": "23:30",
        "category": "bbq",
        "unit_label": "platters",
    },
    {
        "id": "CAT08",
        "merchant_id": "M03",
        "name": "Chicken Biryani Handi",
        "aliases": ["biryani", "handi", "rice", "lunch"],
        "kind": "perishable",
        "unit_price": 1200,
        "cost_floor": 640,
        "default_closing_time": "23:00",
        "category": "biryani",
        "unit_label": "handis",
    },
    # M04: Roast Theory Coffee
    {
        "id": "CAT09",
        "merchant_id": "M04",
        "name": "Cold Brew Bottle (300ml)",
        "aliases": ["coffee", "cold brew", "latte", "brew"],
        "kind": "perishable",
        "unit_price": 650,
        "cost_floor": 340,
        "default_closing_time": "22:00",
        "category": "coffee",
        "unit_label": "bottles",
    },
    {
        "id": "CAT10",
        "merchant_id": "M04",
        "name": "Blueberry Muffin",
        "aliases": ["muffin", "muffins", "pastry", "cupcake"],
        "kind": "perishable",
        "unit_price": 420,
        "cost_floor": 220,
        "default_closing_time": "22:00",
        "category": "pastries",
        "unit_label": "pcs",
    },
    # M05: Tandoor Terrace
    {
        "id": "CAT11",
        "merchant_id": "M05",
        "name": "Lunch Thali Table",
        "aliases": ["table", "tables", "lunch", "thali", "seat", "seats"],
        "kind": "slot",
        "unit_price": 2400,
        "cost_floor": 1300,
        "default_closing_time": "16:30",
        "category": "bbq",
        "unit_label": "tables",
    },
    # M06: IronPeak Fitness Club
    {
        "id": "CAT12",
        "merchant_id": "M06",
        "name": "Evening HIIT Class Spot",
        "aliases": ["hiit", "class", "gym", "workout", "fitness", "spot", "pass"],
        "kind": "slot",
        "unit_price": 1800,
        "cost_floor": 950,
        "default_closing_time": "21:00",
        "category": "fitness",
        "unit_label": "spots",
    },
    # M07: Velvet Thread Boutique
    {
        "id": "CAT13",
        "merchant_id": "M07",
        "name": "Weekend Lawn Kurta (Last Sizes)",
        "aliases": ["kurta", "pret", "dress", "shirt", "outfit", "clothes"],
        "kind": "perishable",
        "unit_price": 4800,
        "cost_floor": 2650,
        "default_closing_time": "21:30",
        "category": "ethnic wear",
        "unit_label": "pcs",
    },
    # M08: Noor Beauty Lounge (Karachi)
    {
        "id": "CAT14",
        "merchant_id": "M08",
        "name": "Keratin Express Slot",
        "aliases": ["keratin", "hair", "salon", "slot", "treatment"],
        "kind": "slot",
        "unit_price": 6500,
        "cost_floor": 3600,
        "default_closing_time": "20:00",
        "category": "salon",
        "unit_label": "slots",
    },
    # M09: Buns & Brisket (Karachi)
    {
        "id": "CAT15",
        "merchant_id": "M09",
        "name": "Smash Burger Combo",
        "aliases": ["burger", "burgers", "combo", "beef", "fries"],
        "kind": "perishable",
        "unit_price": 1450,
        "cost_floor": 780,
        "default_closing_time": "23:30",
        "category": "burgers",
        "unit_label": "combos",
    },
    # M10: Karachi Bakehouse
    {
        "id": "CAT16",
        "merchant_id": "M10",
        "name": "Fresh Cinnamon Roll Box (4pc)",
        "aliases": ["cinnamon", "roll", "rolls", "box", "bakery", "dessert"],
        "kind": "perishable",
        "unit_price": 980,
        "cost_floor": 520,
        "default_closing_time": "21:30",
        "category": "pastries",
        "unit_label": "boxes",
    },
    # M14: Margalla Brew Bar (Islamabad)
    {
        "id": "CAT17",
        "merchant_id": "M14",
        "name": "Chai & Paratha Evening Combo",
        "aliases": ["chai", "paratha", "tea", "snack", "combo"],
        "kind": "perishable",
        "unit_price": 550,
        "cost_floor": 290,
        "default_closing_time": "22:00",
        "category": "chai",
        "unit_label": "combos",
    },
    # M15: Aura Men's Grooming (Islamabad)
    {
        "id": "CAT18",
        "merchant_id": "M15",
        "name": "Executive Haircut & Beard Slot",
        "aliases": ["haircut", "beard", "grooming", "slot", "trim"],
        "kind": "slot",
        "unit_price": 2200,
        "cost_floor": 1150,
        "default_closing_time": "21:00",
        "category": "grooming",
        "unit_label": "slots",
    },
    # M18: Chaska Pizza Lab (Lahore)
    {
        "id": "CAT19",
        "merchant_id": "M18",
        "name": "Wood-Fired Margherita (Large)",
        "aliases": ["pizza", "margherita", "slice", "pie"],
        "kind": "perishable",
        "unit_price": 1950,
        "cost_floor": 1020,
        "default_closing_time": "23:30",
        "category": "pizza",
        "unit_label": "pizzas",
    },
    # M19: Saffron Patisserie (Lahore)
    {
        "id": "CAT20",
        "merchant_id": "M19",
        "name": "Assorted Cupcake Box (6pc)",
        "aliases": ["cupcake", "cupcakes", "box", "cake", "dessert", "sweet"],
        "kind": "perishable",
        "unit_price": 1400,
        "cost_floor": 750,
        "default_closing_time": "21:00",
        "category": "desserts",
        "unit_label": "boxes",
    },
    # M20: Serene Skin Clinic (Lahore)
    {
        "id": "CAT21",
        "merchant_id": "M20",
        "name": "LED Brightening Session",
        "aliases": ["skin", "led", "facial", "clinic", "slot", "session"],
        "kind": "slot",
        "unit_price": 4800,
        "cost_floor": 2600,
        "default_closing_time": "19:30",
        "category": "skincare",
        "unit_label": "slots",
    },
]


def build_offers(rng: random.Random) -> list[dict]:
    offers: list[dict] = []
    idx = 1
    # First 40 offers: 2 per merchant
    for m in MERCHANTS:
        templates = OFFER_TEMPLATES[m["category"]]
        chosen = rng.sample(templates, 2)
        for title, otype, val, min_bill in chosen:
            offers.append(
                {
                    "id": f"O{idx:02d}",
                    "merchant_id": m["id"],
                    "title": title,
                    "type": otype,
                    "value": val,
                    "membership_tier": rng.choice(TIERS),
                    "valid_days": rng.choice(VALID_DAY_OPTIONS),
                    "min_bill": min_bill,
                }
            )
            idx += 1
    # Remaining 10 offers across first 10 merchants
    for m in MERCHANTS[:10]:
        title, otype, val, min_bill = OFFER_TEMPLATES[m["category"]][2]
        offers.append(
            {
                "id": f"O{idx:02d}",
                "merchant_id": m["id"],
                "title": f"{title} (Happy Hour)",
                "type": otype,
                "value": val,
                "membership_tier": rng.choice(["classic", "gold"]),
                "valid_days": ["Mon", "Tue", "Wed", "Thu"],
                "min_bill": max(600, min_bill - 200),
            }
        )
        idx += 1
    return offers


def build_customers(rng: random.Random) -> list[dict]:
    customers: list[dict] = []
    # Bias half the customers to Lahore so Gulberg/DHA demos show rich segment counts
    city_weights = ["Lahore"] * 24 + ["Karachi"] * 9 + ["Islamabad"] * 7
    for i in range(40):
        city = city_weights[i]
        area = rng.choice(AREAS_BY_CITY[city])
        # Guarantee solid overlap with hero merchants
        if i < 8:
            area = "Gulberg"
        elif i < 14:
            area = "DHA Phase 5"
        interests = rng.sample(INTEREST_POOL, 3)
        if i < 12 and "desserts" not in interests:
            interests[0] = "desserts"
            interests[1] = "brownies"
        if 8 <= i < 18 and "salon" not in interests:
            interests[0] = "salon"
            interests[1] = "skincare"
        customers.append(
            {
                "id": f"C{i+1:02d}",
                "name": f"{FIRST_NAMES[i]} {rng.choice(LAST_NAMES)}",
                "city": city,
                "area": area,
                "membership_tier": rng.choices(TIERS, weights=[0.45, 0.35, 0.20])[0],
                "interests": interests,
            }
        )
    return customers


def build_redemptions(rng: random.Random, offers: list[dict], customers: list[dict]) -> list[dict]:
    offers_by_merchant: dict[str, list[dict]] = {}
    for o in offers:
        offers_by_merchant.setdefault(o["merchant_id"], []).append(o)

    merchant_by_id = {m["id"]: m for m in MERCHANTS}
    redemptions: list[dict] = []

    for i in range(300):
        # Skew 35% of redemptions toward hero merchants M01, M02, M03 so analytics look rich
        if i < 45:
            m_id = "M01"
        elif i < 80:
            m_id = "M02"
        elif i < 105:
            m_id = "M03"
        else:
            m_id = rng.choice(MERCHANTS)["id"]

        merchant = merchant_by_id[m_id]
        offer = rng.choice(offers_by_merchant[m_id])

        # Prefer customers in the same city
        same_city = [c for c in customers if c["city"] == merchant["city"]]
        cust = rng.choice(same_city if same_city and rng.random() < 0.8 else customers)

        # Create realistic mix of recent (<=30d) and lapsed (>30d) visits
        if i % 3 == 0:
            days_ago = rng.randint(31, 89)
        else:
            days_ago = rng.randint(0, 30)
        d = TODAY - timedelta(days=days_ago)

        # Slow afternoons (14:00-17:00) vs busy evenings (19:00-22:00)
        hour = rng.choices(
            [12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22],
            weights=[5, 7, 2, 2, 3, 5, 8, 12, 15, 12, 6],
        )[0]
        minute = rng.choice([0, 10, 15, 20, 30, 40, 45, 50])
        bill_amount = int(round(offer["min_bill"] * rng.uniform(1.05, 1.9), -1))

        if offer["type"] == "bogo":
            saved_amount = int(round(bill_amount * 0.35, -1))
        elif offer["type"] == "percent_off":
            saved_amount = int(round(bill_amount * (offer["value"] / 100.0), -1))
        else:
            saved_amount = int(offer["value"])

        redemptions.append(
            {
                "id": f"R{i+1:03d}",
                "customer_id": cust["id"],
                "merchant_id": m_id,
                "offer_id": offer["id"],
                "date": d.isoformat(),
                "time": f"{hour:02d}:{minute:02d}",
                "bill_amount": bill_amount,
                "saved_amount": min(saved_amount, int(bill_amount * 0.5)),
            }
        )

    redemptions.sort(key=lambda r: (r["date"], r["time"]), reverse=True)
    return redemptions


def write_json(name: str, payload: object) -> None:
    path = DATA_DIR / name
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEED)

    offers = build_offers(rng)
    customers = build_customers(rng)
    redemptions = build_redemptions(rng, offers, customers)

    write_json("merchants.json", MERCHANTS)
    write_json("offers.json", offers)
    write_json("customers.json", customers)
    write_json("redemptions.json", redemptions)
    write_json("catalog.json", CATALOG_ITEMS)
    write_json("campaigns.json", [])

    print(f"Seeded {DATA_DIR} at {datetime.now().isoformat(timespec='seconds')}:")
    print(f"  merchants.json:   {len(MERCHANTS)}")
    print(f"  offers.json:      {len(offers)}")
    print(f"  customers.json:   {len(customers)}")
    print(f"  redemptions.json: {len(redemptions)}")
    print(f"  catalog.json:     {len(CATALOG_ITEMS)}")
    print("  campaigns.json:   0")


if __name__ == "__main__":
    main()
