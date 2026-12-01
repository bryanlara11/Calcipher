"""Score CalCipher's saved answers with RAGAS, using Gemini as the judge.

Run in its own virtual environment so RAGAS's dependencies never touch the app's:

    python -m venv eval/.venv
    eval/.venv/Scripts/python -m pip install -r eval/requirements.txt
    eval/.venv/Scripts/python eval/score_ragas.py

Reads eval/results/answers.json (from collect_answers.py) and the Gemini key from backend/.env
(GEMINI_API_KEY or GEMINI_KEY). Answers with no retrieved records (out-of-scope questions)
have nothing to be faithful to, so they are listed but not scored.
Metrics: faithfulness, answer relevancy, context precision without reference.
Output: eval/results/ragas_scores.json and eval/results/ragas_summary.json
"""

from __future__ import annotations

import asyncio
import json
import math
import os
import statistics
import time
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent
JUDGE_MODEL = os.environ.get("RAGAS_JUDGE_MODEL", "gemini-3.1-flash-lite")  # not the model that wrote the answers
PRECISION_K = 5  # context precision is judged on the top 5 records to save free-tier quota
LIMIT = int(os.environ.get("RAGAS_LIMIT", "0"))  # score only the first N answerable questions (smoke test)
EMBED_MODEL = os.environ.get("RAGAS_EMBED_MODEL", "gemini-embedding-001")


def gemini_key() -> str:
    from dotenv import dotenv_values

    env = dotenv_values(EVAL_DIR.parent / "backend" / ".env")
    key = env.get("GEMINI_API_KEY") or env.get("GEMINI_KEY") or os.environ.get("GEMINI_API_KEY")
    if not key:
        raise SystemExit("No Gemini key in backend/.env")
    return key


async def main() -> None:
    from google import genai
    from ragas.embeddings import GoogleEmbeddings
    from ragas.llms import llm_factory
    from ragas.metrics.collections import AnswerRelevancy, ContextPrecisionWithoutReference, Faithfulness

    client = genai.Client(api_key=gemini_key())
    llm = llm_factory(JUDGE_MODEL, provider="google", client=client)
    embeddings = GoogleEmbeddings(client=client, model=EMBED_MODEL)
    faithfulness = Faithfulness(llm=llm)
    relevancy = AnswerRelevancy(llm=llm, embeddings=embeddings)
    precision = ContextPrecisionWithoutReference(llm=llm)

    rows = json.loads((EVAL_DIR / "results" / "answers.json").read_text(encoding="utf-8"))
    scored = []
    stop = False
    answerable = 0
    for row in rows:
        if LIMIT and row["contexts"] and answerable >= LIMIT:
            break
        answerable += bool(row["contexts"])
        entry = {k: row[k] for k in ("id", "category", "question", "generator_used")}
        entry["contexts"] = len(row["contexts"])
        if not row["contexts"]:
            entry["scored"] = False
            scored.append(entry)
            print(row["id"], "not scored (no retrieved records)")
            continue
        for name, metric, kwargs in (
            ("faithfulness", faithfulness, dict(user_input=row["question"], response=row["answer"],
                                                retrieved_contexts=row["contexts"])),
            ("answer_relevancy", relevancy, dict(user_input=row["question"], response=row["answer"])),
            ("context_precision", precision, dict(user_input=row["question"], response=row["answer"],
                                                  retrieved_contexts=row["contexts"][:PRECISION_K])),
        ):
            for attempt in range(5):
                try:
                    result = await metric.ascore(**kwargs)
                    entry[name] = round(float(result.value), 4)
                    break
                except Exception as exc:  # quota / overload: back off and retry
                    if "PerDay" in str(exc):
                        print("Daily free-tier quota reached; saving partial results.")
                        stop = True
                        break
                    wait = 30 * (attempt + 1)
                    print(f"  {row['id']} {name} failed ({type(exc).__name__}: {str(exc)[:80]}); retry in {wait}s")
                    time.sleep(wait)
            else:
                entry[name] = None
            if stop:
                break
            await asyncio.sleep(3)
        if stop:
            entry["scored"] = False
            scored.append(entry)
            break
        entry["scored"] = True
        scored.append(entry)
        print(row["id"], {k: entry.get(k) for k in ("faithfulness", "answer_relevancy", "context_precision")})

    def summary(values):
        values = [v for v in values if v is not None and not math.isnan(v)]
        return {"n": len(values), "mean": round(statistics.mean(values), 3) if values else None,
                "min": min(values) if values else None, "max": max(values) if values else None}

    done = [e for e in scored if e["scored"]]
    result = {"judge_model": JUDGE_MODEL, "embedding_model": EMBED_MODEL, "precision_top_k": PRECISION_K,
              "stopped_at_daily_quota": stop,
              "questions": len(rows), "scored": len(done),
              "metrics": {m: summary([e.get(m) for e in done])
                          for m in ("faithfulness", "answer_relevancy", "context_precision")},
              "by_category": {}}
    for cat in sorted({e["category"] for e in done}):
        group = [e for e in done if e["category"] == cat]
        result["by_category"][cat] = {m: summary([e.get(m) for e in group])
                                      for m in ("faithfulness", "answer_relevancy", "context_precision")}
    (EVAL_DIR / "results" / "ragas_scores.json").write_text(json.dumps(scored, indent=1), encoding="utf-8")
    (EVAL_DIR / "results" / "ragas_summary.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    asyncio.run(main())
