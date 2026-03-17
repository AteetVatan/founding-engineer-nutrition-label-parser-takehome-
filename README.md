# Nutrition Label Parser

Extracts structured nutrition data from product label images using PydanticAI + Gemini vision.

Point it at a folder of label photos, get a normalised CSV.

```mermaid
flowchart TD
    A[Image folder] --> B[Triage Agent]
    B -- has_data = false --> Skip
    B -- has_data = true --> D[Extraction Agent]
    D -- "NutrientRow[]" --> E[Normaliser]
    E --> F[CSV]
```

## What I built

The system runs as a two-agent pipeline. Triage first, then extract, normalise, and write to CSV.

The triage agent looks at each image and classifies it. Does it actually contain nutrition data? What language is it in? Is it rotated? This step runs first for a good reason. Roughly 40% of the sample images turned out to be marketing panels or front-of-package shots with zero nutrient amounts. Without triage, the extraction agent hallucinates nutrients from marketing copy. I tested this early and the results were bad.

The extraction agent receives the image along with any context from triage [rotation hints, language]. It returns structured NutrientRow objects through PydanticAI's output_type, which forces the LLM to return validated, typed data. An output validator auto-rejects and retries if the extraction comes back empty.

Normalisation is pure Python. A dict maps raw names to canonical keys ["Ascorbic Acid" becomes vitamin_c] and raw units to standard abbreviations ["milligrams" becomes mg]. No LLM involved. Unknown nutrients fall back to a slugified version of the raw name, so the pipeline never drops data even for nutrients I did not anticipate.

The pipeline is async with asyncio.gather() and a semaphore of 4, so it would handle 100+ images without code changes.

### Why PydanticAI

I chose PydanticAI over raw API calls or heavier frameworks [LangChain, etc.] for three specific reasons.

**Typed output with `output_type`.** Setting `output_type=LabelExtraction` on the agent means the LLM is forced to return data that matches my Pydantic model. If the response does not conform, PydanticAI retries automatically. I never parse JSON strings or write validation boilerplate. The model definition *is* the contract.

**Output validators with auto-retry.** The `@extraction_agent.output_validator` decorator lets me add domain-level checks on top of schema validation. If the LLM returns an empty nutrients list, the validator raises `ModelRetry` and the agent re-prompts. This is built into the framework, not something I had to rig up with try/except loops.

**Native image input.** PydanticAI's `BinaryContent` handles image bytes and media type in a single object. I pass it directly into `agent.run()` alongside text prompts. No base64 encoding, no manual multimodal message formatting.

The result is that each agent is about 5 lines of setup. The framework handles retries, validation, and multimodal input. I write the prompts and the Pydantic models, and PydanticAI does the plumbing.

### Running it

```bash
uv sync
# set GOOGLE_API_KEY in .env
python -m source_code.main
```

Output lands in `output/nutrition_data.csv` and `sample_output/nutrition_data.csv`.

### File structure

```
source_code/
├── models.py       # Pydantic models [TriageResult, NutrientRow, LabelExtraction, OutputRow]
├── normaliser.py   # Deterministic nutrient/unit maps + slug fallback
├── agents.py       # PydanticAI agents + async pipeline
└── main.py         # Entry point, CSV writing
tests/
└── test_normaliser.py
```

Four files. `models.py` and `normaliser.py` are pure logic, no LLM imports, no IO. `agents.py` talks to the LLM and orchestrates. `main.py` wires it all together. Dependencies flow inward only.

## Where the right answer is not obvious

### 1. Marketing images that mention nutrients

Product 02 says "all eight essential B vitamins" in marketing prose. Product 05 mentions "Vitamin C" in health claims. Neither has actual amounts. Sending these straight to extraction causes the agent to hallucinate plausible-looking data ["Vitamin B1: 1.1mg"] from the marketing text. The triage prompt is explicit. `has_data=True` only if there are **numbers paired with units** in a structured format. Marketing prose = False, even if it names nutrients. We lose some information [we know the product *contains* B vitamins] but avoid inventing numbers.

### 2. Section headers in nutrition tables

Product 09 has rows like "Organic Sprouted Greens" and "Synergistic Adaptogens". Category headers with no amount or unit. I capture them from the LLM [to avoid losing information during extraction] but filter them during normalisation. If both `amount` and `unit` are `None`, the row is dropped. Keeps the CSV clean for data consumers. The tradeoff is losing the grouping context.

### 3. `<0.1 g` and similar threshold values

Product 11 has `<0.1 g` saturated fat, `<5 mg` cholesterol. My model stores `amount` as `float | None`, so there is no way to represent "less than". I store `0.1` and `5.0` respectively, losing the qualifier. In production I would store the raw string alongside the parsed float. Calling it out here because the data is technically wrong.

### 4. Non-tabular layouts

Product 11 is a circular infographic with nutrients scattered around concentric rings. Product 07 is dense paragraph text on a pouch back. I decided **not** to build separate extraction logic for each layout type. One universal extraction prompt handles all formats. Gemini's vision model is surprisingly good at spatial reasoning. If a specific layout consistently fails, I would add a targeted prompt variant, but that has not been necessary.

## What I decided not to build

**Verifier agent.** A third agent to cross-check extracted data against the original image. I cut it. For 13 images it would triple the LLM calls for marginal accuracy gain. The extraction agent with output validation already catches most issues. Worth adding in production where false data is costly.

**Per-label-type prompt routing.** Early versions had different extraction prompts for "supplement facts" vs "nutrition info" vs "inline text". The universal prompt works just as well and is simpler to maintain.

**IU to µg conversion.** IU [International Units] do not convert to micrograms at a fixed rate. The conversion factor depends on the specific vitamin [Vitamin D: 1 IU = 0.025 µg, Vitamin A: 1 IU = 0.3 µg retinol]. Doing this right requires knowing which vitamin an IU refers to. Doable but adds complexity I could not justify in the time.

**Per-100g columns.** Some labels show amounts "per serving" and "per 100g". I only capture per-serving. Handling both means the extraction model needs to distinguish columns and the CSV schema needs extra fields. Punted.

## The hardest part

The genuinely hard problem was the triage boundary. What counts as "has nutrition data"?

Product 02 says "a premium formula providing a comprehensive complex of all eight essential B vitamins." A factual claim about the product's contents. But there is no table, no milligram amounts, no structured data to extract. Set the threshold too low [any mention of a nutrient = data] and the extraction agent hallucinates amounts from prose. Set it too high [only formal "Supplement Facts" panels count] and I miss product 07's dense inline text, which has real nutrient amounts buried in a paragraph.

I landed on **numbers paired with units in any structured format** = has data. Pure prose describing ingredients by name without quantities = no data. This is what the triage prompt enforces. It correctly handles all 13 sample images, but I can imagine edge cases that would break it. A label that says "contains 200% of your daily Vitamin C" without giving the absolute amount. Is that extractable data? Probably not in the current schema, but it is a real ambiguity.

The triage-first architecture exists specifically for this problem. Without it, you are asking the extraction agent to simultaneously figure out "is there data here?" and "what is the data?" When the answer to the first question is "no," the agent makes up an answer to the second. Separating the two decisions into two agents made each one much more reliable.

## What I would do next

- Verifier agent to cross-check extractions against the source image
- IU to µg conversion table keyed by vitamin type
- Capture both per-serving and per-100g columns
- Product deduplication via image similarity or barcode matching
- Handle labels that show "% Daily Value" or "% NRV" as extractable data
- Broader language support beyond English/German