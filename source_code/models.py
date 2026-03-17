from pydantic import BaseModel, Field


class TriageResult(BaseModel):
    has_data: bool = Field(
        description="True only if nutrient amounts (numbers + units) are visible"
    )
    label_type: str = Field(
        description="Layout description, e.g. 'tabular panel', 'inline text'"
    )
    language: str = Field(description="ISO 639-1 code")
    is_rotated: bool = Field(
        description="True if text is rotated 90 degrees or upside down"
    )


class NutrientRow(BaseModel):
    name: str
    amount: float | None = None
    unit: str | None = None


class LabelExtraction(BaseModel):
    serving_size: str | None = None
    nutrients: list[NutrientRow]


class OutputRow(BaseModel):
    product_image: str
    nutrient_name_raw: str
    nutrient_name_standard: str
    amount: float | None
    unit: str | None
    serving_size: str | None
