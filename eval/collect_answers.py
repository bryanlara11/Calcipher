"""Run the evaluation questions through CalCipher's real chat service and save answers + contexts.

Run from backend/ with the backend virtual environment:

    .venv/Scripts/python ../eval/collect_answers.py            (Windows)
    .venv/bin/python ../eval/collect_answers.py                (macOS/Linux)

It starts a throwaway embedded PostgreSQL (pgserver), loads the three published catalogs exactly
as deploy/start.sh does (all records pending), and asks every question in eval/questions.json
through HybridRagService.chat with Gemini enabled (GEMINI_API_KEY or GEMINI_KEY in backend/.env).
Questions are answered from the whole catalog, so no live map service is called.
Output: eval/results/answers.json
"""

from __future__ import annotations

import asyncio
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent
ROOT = EVAL_DIR.parent
BACKEND = ROOT / "backend"
CATALOGS = ["anongcaloriesnito", "kfc-official", "manual-intake"]
UPM = (14.5776, 120.9858)  # University of the Philippines Manila; unused by catalog-wide answers


def start_database() -> tuple[object, str, str]:
    import pgserver

    data_dir = tempfile.mkdtemp(prefix="calcipher-eval-pg-")
    server = pgserver.get_server(data_dir, cleanup_mode="stop")
    server.psql("CREATE DATABASE calcipher_eval;")
    url = server.get_uri("calcipher_eval").replace("postgresql://", "postgresql+psycopg://", 1)
    return server, data_dir, url


def load_catalogs(url: str, work: Path) -> None:
    env = {**os.environ, "DATABASE_URL": url, "EMBEDDER_BACKEND": "hash",
           "SEED_DEMO_ITEMS": "false", "SEED_DEMO_BRANCHES": "false"}
    py = sys.executable
    subprocess.run([py, "-m", "app.db.seed"], cwd=BACKEND, env=env, check=True)
    for name in CATALOGS:
        out = work / name / "review" / "reviewed.csv"
        subprocess.run([py, "-m", "app.services.source_review", "--candidates",
                        str(ROOT / "data" / "catalog" / f"{name}.pending.json"), "--output", str(out)],
                       cwd=BACKEND, env=env, check=True, stdout=subprocess.DEVNULL)
        subprocess.run([py, "-m", "app.ingest", "--data-dir", str(work / name), "load"],
                       cwd=BACKEND, env=env, check=True, stdout=subprocess.DEVNULL)


def context_text(item) -> str:
    """The record as the answer writer sees it, in the catalog's canonical sentence form."""
    from app.services.ingestion_ocr import build_context_string

    energy = f"{float(item.calories):g}"
    text = build_context_string(item.brand_name, item.food_item, item.serving_size, energy,
                                item.protein_g, item.carbs_g, item.fat_g, item.price_php,
                                [item.calories_min, item.calories] if item.calories_min is not None else None)
    if item.protein_g is None or item.carbs_g is None or item.fat_g is None:
        missing = [n for n, v in (("protein", item.protein_g), ("carbs", item.carbs_g), ("fat", item.fat_g)) if v is None]
        text += " Not listed in the source: " + ", ".join(missing) + "."
    if item.menu_note:
        text += f" Note: {item.menu_note}."
    return text + " No checked price."


async def ask_all(url: str) -> list[dict]:
    os.environ["DATABASE_URL"] = url
    os.environ["EMBEDDER_BACKEND"] = "hash"
    sys.path.insert(0, str(BACKEND))
    from app.config import get_settings
    from app.db.session import get_sessionmaker
    from app.main import build_rag_service
    from app.security import MacroPhysicsError
    from app.services.brand_matcher import BrandRegistry
    from app.services.hybrid_rag import WRITER_CONTEXT

    settings = get_settings()
    if not settings.llm_enabled:
        raise SystemExit("No Gemini key found (GEMINI_API_KEY or GEMINI_KEY in backend/.env).")
    questions = json.loads((EVAL_DIR / "questions.json").read_text(encoding="utf-8"))
    rows = []
    async with get_sessionmaker()() as session:
        brands = BrandRegistry(include_pending=True, include_archived=True)
        await brands.refresh(session)
        rag = build_rag_service(settings, brands, "osm")
        for q in questions:
            started = time.perf_counter()
            try:
                reply = await rag.chat(session, message=q["question"], lat=UPM[0], lng=UPM[1], default_radius_km=1.0)
            except MacroPhysicsError as exc:
                rows.append({**q, "answer": str(exc), "contexts": [], "generator_used": "rejected"})
                continue
            pool = reply.menu_matches or reply.catalog_answers or reply.catalog_matches or reply.results
            by_id = {i.item_id: i for i in pool}
            ids = reply.inspector.writer_item_ids  # exactly the records given to Gemini
            items = [by_id[i] for i in ids if i in by_id] if ids else pool[:WRITER_CONTEXT]
            rows.append({
                **q, "answer": reply.answer, "contexts": [context_text(i) for i in items],
                "match_count": reply.menu_match_count or len(items),
                "generator_used": reply.inspector.generator_used, "parser_used": reply.inspector.parser_used,
                "parser_warnings": reply.inspector.parser_warnings,
                "seconds": round(time.perf_counter() - started, 2),
            })
            print(f"{q['id']} {reply.inspector.generator_used:8} {len(items):3} ctx  {reply.answer[:90]!r}")
            await asyncio.sleep(4)  # stay under free-tier request limits
    return rows


def main() -> None:
    server, data_dir, url = start_database()
    work = Path(tempfile.mkdtemp(prefix="calcipher-eval-load-"))
    try:
        load_catalogs(url, work)
        if sys.platform == "win32":  # psycopg async needs the selector loop on Windows
            asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
        rows = asyncio.run(ask_all(url))
    finally:
        server.cleanup()
        shutil.rmtree(data_dir, ignore_errors=True)
        shutil.rmtree(work, ignore_errors=True)
    out = EVAL_DIR / "results" / "answers.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf-8")
    print("saved", out, len(rows), "answers")


if __name__ == "__main__":
    main()
