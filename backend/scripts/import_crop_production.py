
import argparse
import csv
import sys
from pathlib import Path

# Add the backend folder to Python's import path
BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models import Dataset, CropProductionRecord

CSV_PATH = Path(
    r"D:\USERDATA\Downloads\DES-District-Data-For-2024-25.csv"
)

SOURCE = "DES agricultural statistics 2024-25 (crop production)"

REQUIRED_COLUMNS = [
    "State",
    "District",
    "Crop",
    "Season",
    "Area-2024-25",
    "Production-2024-25",
    "Yield-2024-25",
]


def parse_number(value):
    value = (value or "").strip()

    if not value:
        return None

    try:
        return float(value.replace(",", ""))
    except ValueError as exc:
        raise ValueError(f"Invalid numeric value: {value}") from exc


def load_kerala_records():
    if not CSV_PATH.exists():
        raise FileNotFoundError(f"CSV file not found: {CSV_PATH}")

    records = []

    with CSV_PATH.open(
        "r", encoding="utf-8-sig", newline=""
    ) as file:
        reader = csv.DictReader(file)

        missing = [
            column for column in REQUIRED_COLUMNS
            if column not in (reader.fieldnames or [])
        ]

        if missing:
            raise ValueError(f"Missing CSV columns: {missing}")

        for line_number, row in enumerate(reader, start=2):
            state = (row["State"] or "").strip()

            if state.casefold() != "kerala":
                continue

            district = (row["District"] or "").strip()
            crop = (row["Crop"] or "").strip()
            season = (row["Season"] or "").strip()

            if not district or not crop or not season:
                raise ValueError(
                    f"Missing district, crop or season at CSV line "
                    f"{line_number}"
                )

            try:
                record = {
                    "state": state,
                    "district": district,
                    "crop": crop,
                    "season": season,
                    "area": parse_number(row["Area-2024-25"]),
                    "production": parse_number(
                        row["Production-2024-25"]
                    ),
                    "yield_value": parse_number(
                        row["Yield-2024-25"]
                    ),
                    "original_payload": dict(row),
                }
            except ValueError as exc:
                raise ValueError(
                    f"Error at CSV line {line_number}: {exc}"
                ) from exc

            records.append(record)

    if not records:
        raise ValueError("No Kerala records found in the CSV.")

    return records


def main():
    parser = argparse.ArgumentParser(
        description="Import Kerala crop production statistics."
    )
    parser.add_argument(
        "--commit",
        action="store_true",
        help="Save the records to the database. Without this, only preview.",
    )
    args = parser.parse_args()

    records = load_kerala_records()

    districts = sorted({r["district"] for r in records})
    crops = sorted({r["crop"] for r in records})
    seasons = sorted({r["season"] for r in records})

    print("\nKERALA CROP PRODUCTION DATA PREVIEW")
    print("-----------------------------------")
    print(f"Source file: {CSV_PATH.name}")
    print(f"Kerala records: {len(records)}")
    print(f"Unique districts: {len(districts)}")
    print(f"Unique crops: {len(crops)}")
    print(f"Seasons/categories: {', '.join(seasons)}")
    print(f"Districts: {', '.join(districts)}")
    print(f"Crops: {', '.join(crops)}")

    print("\nFirst five Kerala records:")
    for record in records[:5]:
        print(
            f"{record['district']} | {record['crop']} | "
            f"{record['season']} | "
            f"Area={record['area']} | "
            f"Production={record['production']} | "
            f"Yield={record['yield_value']}"
        )

    if not args.commit:
        print("\nPREVIEW ONLY: Nothing has been saved to the database.")
        print("After checking the preview, use --commit to import.")
        return

    with SessionLocal() as db:
        existing = db.scalar(
            select(Dataset).where(
                Dataset.filename == CSV_PATH.name,
                Dataset.source == SOURCE,
            )
        )

        if existing:
            print(
                "\nImport stopped: this source file is already "
                f"registered as dataset ID {existing.id}."
            )
            print("No duplicate records were inserted.")
            return

        try:
            dataset = Dataset(
                filename=CSV_PATH.name,
                source=SOURCE,
                row_count=len(records),
                status="imported",
            )

            db.add(dataset)
            db.flush()

            production_records = [
                CropProductionRecord(
                    dataset_id=dataset.id,
                    **record,
                )
                for record in records
            ]

            db.add_all(production_records)
            db.commit()

            print("\nIMPORT SUCCESSFUL")
            print(f"Dataset ID: {dataset.id}")
            print(f"Records imported: {len(production_records)}")

        except Exception:
            db.rollback()
            raise


if __name__ == "__main__":
    main()

