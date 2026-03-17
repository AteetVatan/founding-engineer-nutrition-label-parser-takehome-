import pytest
from pydantic import ValidationError

from source_code.models import LabelExtraction, NutrientRow, OutputRow, TriageResult


def test_nutrient_row_defaults():
    row = NutrientRow(name="Vitamins")
    assert row.amount is None
    assert row.unit is None


def test_nutrient_row_requires_name():
    with pytest.raises(ValidationError):
        NutrientRow(amount=1.0, unit="g")


def test_output_row_roundtrip():
    row = OutputRow(
        product_image="x.png",
        nutrient_name_raw="Iron",
        nutrient_name_standard="iron",
        amount=0.8,
        unit="mg",
        serving_size=None,
    )
    d = row.model_dump()
    assert d["nutrient_name_standard"] == "iron"
    assert d["serving_size"] is None


def test_label_extraction_empty():
    le = LabelExtraction(nutrients=[])
    assert le.serving_size is None
    assert le.nutrients == []


def test_triage_missing_field():
    with pytest.raises(ValidationError):
        TriageResult(has_data=True)
