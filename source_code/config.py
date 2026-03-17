from pathlib import Path

LLM_MODEL = "google-gla:gemini-2.5-flash"
LLM_CONCURRENCY = 4
TRIAGE_RETRIES = 2
EXTRACTION_RETRIES = 3

IMAGE_DIR = Path("Sample_images")
OUTPUT_PATHS = [
    Path("output/nutrition_data.csv"),
    Path("sample_output/nutrition_data.csv"),
]

MEDIA_TYPES: dict[str, str] = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}
