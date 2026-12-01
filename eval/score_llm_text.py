"""Faithfulness of the text Gemini wrote, without the notes CalCipher's code appends.

CalCipher adds deterministic notes after Gemini's reply ("Source values are pending review.",
"N matching items don't list protein, so they aren't ranked.", "No menu names mention ...").
They come from database flags and SQL counts, not from the record text given to the judge, so
RAGAS marks them unsupported. This script strips those notes and scores only Gemini's text.
Run with the eval virtual environment after score_ragas.py.
Output: eval/results/ragas_llm_text.json
"""

from __future__ import annotations

import asyncio
import json
import re
import statistics
from pathlib import Path

from score_ragas import JUDGE_MODEL, gemini_key

EVAL_DIR = Path(__file__).resolve().parent
NOTES = [
    re.compile(r"^No menu names mention .*?so these results match your other words\.\s*", re.S),
    re.compile(r"\s*\d+ matching items? (?:don’t|doesn’t) list \w+, so (?:they aren’t|it isn’t) ranked\."),
    re.compile(r"\s*Source values are pending review\."),
]


def gemini_text(answer: str) -> str:
    for pattern in NOTES:
        answer = pattern.sub("", answer)
    return answer.strip()


async def main() -> None:
    from google import genai
    from ragas.llms import llm_factory
    from ragas.metrics.collections import Faithfulness

    client = genai.Client(api_key=gemini_key())
    metric = Faithfulness(llm=llm_factory(JUDGE_MODEL, provider="google", client=client))
    rows = json.loads((EVAL_DIR / "results" / "answers.json").read_text(encoding="utf-8"))
    written = [r for r in rows if r["generator_used"] == "llm" and r["contexts"]
               and not r["answer"].startswith("Suggested match")]
    out = []
    for row in written:
        text = gemini_text(row["answer"])
        score = None
        for attempt in range(6):
            try:
                score = float((await metric.ascore(user_input=row["question"], response=text,
                                                   retrieved_contexts=row["contexts"])).value)
                break
            except Exception as exc:
                print(f"  {row['id']} retry ({type(exc).__name__})")
                await asyncio.sleep(30)
        out.append({"id": row["id"], "category": row["category"], "faithfulness_llm_text": score, "text": text})
        print(row["id"], score)
        await asyncio.sleep(4)
    values = [o["faithfulness_llm_text"] for o in out if o["faithfulness_llm_text"] is not None]
    summary = {"judge_model": JUDGE_MODEL, "answers": len(written), "scored": len(values),
               "mean": round(statistics.mean(values), 3), "min": min(values), "max": max(values),
               "perfect": sum(v == 1.0 for v in values)}
    (EVAL_DIR / "results" / "ragas_llm_text.json").write_text(
        json.dumps({"summary": summary, "rows": out}, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    asyncio.run(main())
