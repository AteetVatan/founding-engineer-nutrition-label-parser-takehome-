import re

from source_code.models import NutrientRow, OutputRow

UNIT_MAP: dict[str, str] = {
    "mg": "mg",
    "milligram": "mg",
    "milligrams": "mg",
    "g": "g",
    "gram": "g",
    "grams": "g",
    "mcg": "µg",
    "µg": "µg",
    "microgram": "µg",
    "micrograms": "µg",
    "iu": "IU",
    "kcal": "kcal",
    "calories": "kcal",
    "kj": "kJ",
    "kilojoules": "kJ",
    "ml": "ml",
    "l": "L",
}


def _slugify(raw: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", raw.lower()).strip("_")


def normalise_unit(raw: str | None) -> str | None:
    if raw is None:
        return None
    return UNIT_MAP.get(raw.lower().strip(), raw.strip())


def normalise_rows(
    rows: list[NutrientRow],
    *,
    image: str,
    serving_size: str | None,
) -> list[OutputRow]:
    out: list[OutputRow] = []
    for r in rows:
        if r.amount is None and r.unit is None:
            continue
        out.append(
            OutputRow(
                product_image=image,
                nutrient_name_raw=r.name,
                nutrient_name_standard=_slugify(r.name),
                amount=r.amount,
                unit=normalise_unit(r.unit),
                serving_size=serving_size,
            )
        )
    return out
