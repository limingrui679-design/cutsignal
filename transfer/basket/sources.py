"""Rebuild a fixed, licence-attributed extract from five official downloads."""

import argparse
import csv
import hashlib
import io
import json
from decimal import Decimal
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).parent
PANEL = ROOT / "panel.json"
PROVINCES = (
    "Alberta",
    "British Columbia",
    "Manitoba",
    "New Brunswick",
    "Newfoundland and Labrador",
    "Nova Scotia",
    "Ontario",
    "Prince Edward Island",
    "Quebec",
    "Saskatchewan",
)
MONTHS = tuple(f"{2023 + i // 12}-{1 + i % 12:02d}" for i in range(46))
# Survey package, grams per package, stable food code, assumed portion mass in grams.
ITEMS = (
    ("Dried lentils, 900 grams", 900, 3392, 60),
    ("White rice, 2 kilograms", 2000, 4471, 75),
    ("White bread, 675 grams", 675, 4066, 65),
    ("Peanut butter, 1 kilogram", 1000, 3399, 30),
    ("Almonds, 200 grams", 200, 2534, 30),
    ("Frozen peas, 750 grams", 750, 2151, 125),
    ("Frozen corn, 750 grams", 750, 2391, 125),
    ("Frozen broccoli, 500 grams", 500, 2376, 125),
    ("Tofu, 350 grams", 350, 4909, 150),
    ("Ground beef, per kilogram", 1000, 2683, 125),
    ("Block cheese, 500 grams", 500, 119, 45),
    ("Yogurt, 500 grams", 500, 6961, 125),
)
CODES = (208, 203, 291, 307)
CREDITS = (
    "Adapted from Statistics Canada, Monthly average retail prices for selected products, "
    "January 2023 to October 2026. "
    "This does not constitute an endorsement by Statistics Canada of this product. "
    "Health Canada, Canadian Nutrient File (2015 and 2026). "
    "Contains information licensed under the Open Government Licence – Canada."  # noqa: RUF001
)
BASE = "https://open.canada.ca/data/dataset/1b6139bd-ed7e-4043-bc28-ff00e10f3109/resource/"
URLS = {
    "price.zip": "https://www150.statcan.gc.ca/n1/tbl/csv/18100245-eng.zip",
    "cnf15.zip": "https://www.canada.ca/content/dam/hc-sc/migration/hc-sc/fn-an/alt_formats/zip/nutrition/fiche-nutri-data/cnf-fcen-csv.zip",
    "food_name.csv": BASE + "e1ffee62-58cb-4e3e-b359-115c658388ad/download/food_name.csv",
    "nutrient_name.csv": BASE + "e0aca283-16b5-4eba-a54a-4994490a3262/download/nutrient_name.csv",
    "nutrient_amount.csv": BASE + "0ff718fc-1133-4154-80c5-3d619e6c63be/download/nutrient_amount.csv",
}


def insert(table, key, value):
    if key in table:
        raise ValueError(f"Duplicate observation {key}")
    table[key] = value


def prices(rows):
    selected = {}
    products = {i[0] for i in ITEMS}
    for r in rows:
        region, month, name = r["GEO"], r["REF_DATE"], r["Products"].strip()
        if region not in PROVINCES or month not in MONTHS or name not in products:
            continue
        key = region, month, name
        if (r["UOM"], r["SCALAR_FACTOR"]) != ("Dollars", "units") or any(
            r[k] for k in ("SYMBOL", "STATUS", "TERMINATED")
        ):
            raise ValueError(f"Unit or flag change {key}")
        value = Decimal(r["VALUE"]) * 100
        if not value.is_finite() or value <= 0 or int(value) != value:
            raise ValueError(f"Invalid price {key}")
        insert(selected, key, int(value))
    if len(selected) != len(MONTHS) * len(PROVINCES) * len(ITEMS):
        raise ValueError(f"Incomplete panel ({len(selected)} cells)")
    return [[[selected[p, m, i[0]] for i in ITEMS] for m in MONTHS] for p in PROVINCES]


def nutrients(foods, names, amounts, *, old):
    food_id, description = ("FoodCode", "FoodDescription") if old else ("Food_Code", "Food_Description_EN")
    key_name, unit = ("NutrientCode", "NutrientUnit") if old else ("Nutrient_Code", "Nutrient_Unit")
    expected = ("kCal", "g", "g", "mg") if old else ("kilocalorie", "Gram", "Gram", "Milligram")
    lookup = {}
    for r in names:
        key = int(r[key_name])
        if key in CODES:
            if r[unit] != expected[CODES.index(key)]:
                raise ValueError(f"Nutrient unit changed: {key}")
            insert(lookup, int(r["NutrientID"]) if old else key, key)
    mapping, desc, values = {}, {}, {}
    for r in foods:
        code = int(r[food_id])
        if code in {i[2] for i in ITEMS}:
            insert(mapping, int(r["FoodID"]) if old else code, code)
            insert(desc, code, r[description])
    for r in amounts:
        k = int(r["NutrientID" if old else "Nutrient_Code"])
        food = int(r["FoodID" if old else "Food_Code"])
        if k in lookup and food in mapping:
            val = Decimal(r["NutrientValue" if old else "Nutrient_Amount"])
            if not val.is_finite() or val < 0:
                raise ValueError("Invalid nutrient value")
            insert(values, (mapping[food], lookup[k]), format(val.normalize(), "f"))
    return [{"description": desc[food], "per_100g": [values[food, k] for k in CODES]} for _, _, food, _ in ITEMS]


def extract(folder):
    with ZipFile(folder / "price.zip") as z, io.TextIOWrapper(z.open("18100245.csv"), encoding="utf-8-sig") as stream:
        cents = prices(csv.DictReader(stream))
    with ZipFile(folder / "cnf15.zip") as z:

        def legacy(name):
            with io.TextIOWrapper(z.open(name + ".csv"), encoding="latin1") as f:
                yield from csv.DictReader(f)

        old = nutrients(*(legacy(n) for n in ("FOOD NAME", "NUTRIENT NAME", "NUTRIENT AMOUNT")), old=True)

    def latest(name):
        with (folder / name).open(encoding="utf-8-sig") as f:
            yield from csv.DictReader(f)

    new = nutrients(*(latest(n) for n in ("food_name.csv", "nutrient_name.csv", "nutrient_amount.csv")), old=False)
    return {
        "attribution": CREDITS,
        "sources": URLS,
        "provinces": PROVINCES,
        "months": MONTHS,
        "items": ITEMS,
        "columns": ["kcal", "protein_g", "fibre_g", "sodium_mg"],
        "2015": old,
        "2026": new,
        "package_cents": cents,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--fetch", action="store_true", help="Download to an empty directory")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.fetch:
        import subprocess

        args.input.mkdir(parents=True, exist_ok=True)
        if any(args.input.iterdir()):
            parser.error("Use an empty folder for --fetch")
        for name, url in URLS.items():
            subprocess.run(  # noqa: S603
                [  # noqa: S607
                    "curl",
                    "--fail",
                    "--location",
                    "--proto",
                    "=https",
                    "--retry",
                    "3",
                    "--max-time",
                    "180",
                    "--max-filesize",
                    "80000000",
                    "-o",
                    str(args.input / name),
                    url,
                ],
                check=True,
            )
    for name in URLS:
        print(name, hashlib.sha256((args.input / name).read_bytes()).hexdigest())
    raw = json.dumps(extract(args.input), ensure_ascii=False, separators=(",", ":")) + "\n"
    if args.check:
        if raw != PANEL.read_text(encoding="utf-8"):
            raise SystemExit("The source slice has changed. Review revisions before updating the panel.")
    else:
        PANEL.write_text(raw, encoding="utf-8")
    print("Panel digest", hashlib.sha256(raw.encode()).hexdigest())


if __name__ == "__main__":
    main()
