from source_code.models import NutrientRow
from source_code.normaliser import normalise_rows, normalise_unit


def test_unit_normalisation():
    assert normalise_unit("milligrams") == "mg"
    assert normalise_unit("mcg") == "µg"
    assert normalise_unit("IU") == "IU"
    assert normalise_unit(None) is None


def test_section_headers_filtered():
    rows = [
        NutrientRow(name="Organic Sprouted Greens", amount=None, unit=None),
        NutrientRow(name="Iron", amount=0.8, unit="mg"),
        NutrientRow(name="Calcium", amount=30, unit="mg"),
    ]
    out = normalise_rows(rows, image="test.png", serving_size="1 scoop")
    assert len(out) == 2
    assert out[0].nutrient_name_standard == "iron"
    assert out[1].nutrient_name_standard == "calcium"
    assert all(r.serving_size == "1 scoop" for r in out)
