import pytest

from source_code.models import NutrientRow
from source_code.normaliser import _slugify, normalise_rows, normalise_unit


@pytest.mark.parametrize("raw, expected", [
    ("milligrams", "mg"),
    ("mcg", "µg"),
    ("IU", "IU"),
    ("calories", "kcal"),
    ("  MG ", "mg"),
    ("oz", "oz"),
    (None, None),
])
def test_normalise_unit(raw, expected):
    assert normalise_unit(raw) == expected


def test_slugify():
    assert _slugify("Vitamin B12") == "vitamin_b12"
    assert _slugify("Total Fat (g)") == "total_fat_g"
    assert _slugify("--Iron--") == "iron"


def test_headers_filtered():
    rows = [
        NutrientRow(name="Minerals", amount=None, unit=None),
        NutrientRow(name="Iron", amount=0.8, unit="mg"),
        NutrientRow(name="Calcium", amount=30, unit="mg"),
    ]
    out = normalise_rows(rows, image="test.png", serving_size="1 scoop")
    assert len(out) == 2
    assert out[0].nutrient_name_standard == "iron"
    assert all(r.serving_size == "1 scoop" for r in out)


def test_unit_normalised_in_output():
    rows = [NutrientRow(name="Calcium", amount=500.0, unit="milligrams")]
    out = normalise_rows(rows, image="x.png", serving_size=None)
    assert out[0].unit == "mg"
    assert out[0].nutrient_name_raw == "Calcium"
    assert out[0].product_image == "x.png"
