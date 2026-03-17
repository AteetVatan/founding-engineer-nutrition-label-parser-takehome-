import asyncio
import logging
from pathlib import Path

from pydantic_ai import Agent, BinaryContent, ModelRetry

from source_code.config import EXTRACTION_RETRIES, MEDIA_TYPES, TRIAGE_RETRIES
from source_code.models import LabelExtraction, OutputRow, TriageResult
from source_code.normaliser import normalise_rows

logger = logging.getLogger(__name__)

TRIAGE_PROMPT = """\
You are a nutrition label classifier. Given a product image, determine:
1. has_data - True ONLY if you can see actual nutrient amounts (numbers paired \
with units) in a structured format: table, panel, list, or dense text block. \
Marketing text that mentions nutrients by name without specific amounts is False. \
Ingredient lists without amounts are False.
2. label_type -- describe the layout you see in a few words, e.g. "tabular \
supplement facts", "nutrition information table", "dense inline text", \
"circular infographic", "no nutrition data".
3. language -- ISO 639-1 code for the language the nutrition data is in.
4. is_rotated -- True if the primary text is rotated 90 degrees or upside down.\
"""

EXTRACTION_PROMPT = """\
Extract every nutrient from this product label image.
For each nutrient capture:
- name: the exact text as printed on the label
- amount: the numeric value (null if no number, e.g. a category header)
- unit: the unit as printed (mg, g, mcg, IU, kJ, kcal, etc.)
Also capture the serving size if visible.
Rules:
- Only extract what is visually present. Do not invent data.
- If a value shows "<0.1", use 0.1.
- Section or category headers with no amount: still capture them with null amount.
- Extract in whatever language the label uses, do not translate.\
"""


def _build_extraction_prompt(triage: TriageResult) -> str:
    parts = [EXTRACTION_PROMPT]
    if triage.is_rotated:
        parts.append(
            "Note: this image is rotated 90 degrees. Read text in its actual orientation."
        )
    if triage.language and triage.language != "en":
        parts.append(
            f"Note: this label is in {triage.language}. Extract names exactly as written."
        )
    return "\n".join(parts)


triage_agent = Agent(
    output_type=TriageResult,
    instructions=TRIAGE_PROMPT,
    retries=TRIAGE_RETRIES,
)

extraction_agent = Agent(
    output_type=LabelExtraction,
    retries=EXTRACTION_RETRIES,
)


@extraction_agent.output_validator
def check_extraction(_ctx, output: LabelExtraction) -> LabelExtraction:
    if not output.nutrients:
        raise ModelRetry("No nutrients found -- retry.")
    return output


async def process_image(
    path: Path,
    *,
    model: str,
    sem: asyncio.Semaphore,
) -> list[OutputRow]:
    fname = path.name
    suffix = path.suffix.lower()
    media = MEDIA_TYPES.get(suffix)
    if not media:
        logger.warning("unsupported format: %s", fname)
        return []

    img = path.read_bytes()
    content = BinaryContent(data=img, media_type=media)

    async with sem:
        triage_res = await triage_agent.run(
            ["Classify this product image.", content],
            model=model,
        )
        triage = triage_res.output

        if not triage.has_data:
            return []

        prompt = _build_extraction_prompt(triage)
        ext_res = await extraction_agent.run([prompt, content], model=model)
        extraction = ext_res.output

    return normalise_rows(
        extraction.nutrients,
        image=fname,
        serving_size=extraction.serving_size,
    )


async def run_pipeline(
    image_dir: Path,
    *,
    model: str,
    concurrency: int = 4,
) -> list[OutputRow]:
    files = sorted(f for f in image_dir.iterdir() if f.suffix.lower() in MEDIA_TYPES)
    logger.info("found %d images in %s", len(files), image_dir)

    sem = asyncio.Semaphore(concurrency)
    tasks = [process_image(f, model=model, sem=sem) for f in files]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    all_rows = []
    for f, res in zip(files, results):
        if isinstance(res, Exception):
            logger.warning("failed on %s: %s", f.name, res)
            continue
        all_rows.extend(res)

    return all_rows
