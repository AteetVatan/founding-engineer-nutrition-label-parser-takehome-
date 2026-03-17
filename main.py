import asyncio
import logging
import os
import sys

import pandas as pd
from dotenv import load_dotenv

from source_code.agents import run_pipeline
from source_code.config import IMAGE_DIR, LLM_MODEL, OUTPUT_PATHS

logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger(__name__)


def main():
    load_dotenv()
    if not os.getenv("GOOGLE_API_KEY"):
        sys.exit("GOOGLE_API_KEY not set")

    if not IMAGE_DIR.is_dir():
        sys.exit(f"image directory not found: {IMAGE_DIR}")

    rows = asyncio.run(run_pipeline(IMAGE_DIR, model=LLM_MODEL))

    if not rows:
        log.warning("no nutrition data extracted from any image")
        return

    df = pd.DataFrame([r.model_dump() for r in rows])
    for p in OUTPUT_PATHS:
        p.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(p, index=False)
        log.info("wrote %d rows to %s", len(df), p)

    # TODO: IU -> µg conversion depends on the specific vitamin, punting for now



if __name__ == "__main__":
    main()
