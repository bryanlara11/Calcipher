# Chat handoff: CalCipher manuscript, Gemini answers, RAGAS (updated 2026-12-01)

Read this first in a new chat. It records what was done, what is pending, and the decisions the
user already made, so nothing needs to be asked again.

## Deliverables and where they live

- Google Doc (shared with teammate): https://docs.google.com/document/d/1rl5ubV_zVcm9a-LmWlKFjNoX6utrTrBkcimcOjl8JmE/edit
  Edited only through the Google Docs connector (no Drive connector: the doc cannot be recreated,
  only edited). The user must add Insert > Table of contents and Insert > Page numbers by hand.
- PDF: `CalCipher_Manuscript.pdf` (repo root). Source: `CalCipher_Manuscript_source.html`.
- Build tools: `docs/manuscript-tools/build_paper.py` (HTML -> A4 PDF in the style of
  `Lara_Manuscript.pdf`: `python docs/manuscript-tools/build_paper.py CalCipher_Manuscript_source.html CalCipher_Manuscript.pdf`),
  `to_gdoc.py` (HTML -> Google Docs batchUpdate requests: text, then styles; tables are added
  afterwards with the google-workspace skill's `docs_index.py new-table`), `figure1.py` (unused now).
- Reference documents: `Lara_Manuscript.pdf` (style model), `LARA_SAHAGON - Proposal Document (1).pdf`.

## User preferences (already decided; do not re-ask)

- Paper must be concise, student level, not thesis level. Required section titles and order:
  Abstract / Project Summary, 1 Introduction and Problem Definition, 2 Related Work / Background,
  3 Dataset and Data Preparation, 4 Methodology, 5 Implementation, 6 Experimental Setup,
  7 Results, 8 Analysis and Error Analysis, 9 Limitations and Future Work, 10 Conclusion, References (APA 7).
- Write in Bryan's own voice (profile: `~/.claude/skills/humanizer/voice/profile.md`,
  sample Google Doc 1Uoy2xShNxZwngzW1XMu7l_d3Ez0b67JcGvU4bGGX4n4). Use "we" (two authors:
  Bryan Melvin A. Lara, Deshny Anielle P. Sahagon, UP Manila). No em/en dashes in prose.
- Never invent data, metrics, citations or experiments.
- It is a language model class: the system must actually use an LLM (now Gemini writes replies).
- Chat replies: alphabetical order is fine unless the user asks for a ranking; never drop request
  words like "breakfast"; price/budget questions say "Prices are coming soon"; missing values are
  stated plainly ("not available"), never as field names like "protein_g".

## Code changes made in this session (not committed)

- Gemini writes chat replies from the retrieved records (`backend/app/services/generator.py`
  `GroundedGenerator.write`), wired in `hybrid_rag.py` (catalog search and single-dish questions).
  Every number must come from a record, a limit, a count or the user's message, and replies with
  field names are rejected; otherwise the template answer is used. Price questions never go to Gemini.
- Records reach Gemini under plain labels ("protein (g)", "not available", "price": "coming soon").
- `InspectorTrace.writer_item_ids` lists the records given to Gemini.
- Config: `GEMINI_KEY` accepted as alias of `GEMINI_API_KEY` (key is in `backend/.env`); default
  model `gemini-3.5-flash-lite` (2.5-flash is unavailable to new keys; 3.5-flash allows 20 free
  requests/day). JSON-mode schema bug fixed in `llm.py` (`response_json_schema`).
- "big mac" no longer read as "biggest meal" (`food_matching.search_order`, size words before a dish name).
- Descriptor words are never dropped; aliases added (breakfast -> silog, tapa, tocino, longganisa,
  pancake, pandesal, a.m.; grilled -> inasal, bbq, inihaw; vegetarian -> plant based, veggie);
  "lunch"/"dinner" no longer filter.
- Price/budget wording: "Prices are coming soon, so items without a price can't appear in budget searches yet."
- Tests added in `backend/tests/test_chat_ranking.py` and `test_meal_conversation.py`.

## Evaluation (RAGAS) and its records

- `eval/questions.json` (25 questions we wrote), `eval/collect_answers.py` (runs them through the
  real app on all 788 records with Gemini), `eval/score_ragas.py` (RAGAS 0.4.4, judge
  gemini-3.1-flash-lite, embeddings gemini-embedding-001; separate venv `eval/.venv`, requirements
  in `eval/requirements.txt`), `eval/score_llm_text.py` (faithfulness of Gemini's own text).
- Results of the 2026-12-01 run (BEFORE the fixes above) in `eval/results/`:
  faithfulness 0.801 (n=20), answer relevancy 0.769 (n=21), context precision 0.241 (judge
  artifact, not a retrieval measure), Gemini-text faithfulness 0.98 (18/20 perfect).
  These numbers are in the Google Doc and PDF.
- Free-tier quotas: gemini-3.5-flash 20 requests/day; the others unknown; quotas reset at midnight
  Pacific time.

## Status

- Done (2026-12-01): the four reply fixes and the "big mac" fix are in the code, with tests; 387 backend
  and 85 frontend tests pass. The earlier Gemini writer and RAGAS scripts were committed as 380ef99.

## Next steps: rerun RAGAS and update the paper (user agreed)

The RAGAS numbers in the Google Doc and PDF come from the run BEFORE the fixes. Rerun, then
replace them.

1. Wait for the free Gemini quota to reset: midnight Pacific time, which is 16:00 Philippine time.
   `gemini-3.5-flash-lite` (app) and `gemini-3.1-flash-lite` (judge) have separate daily quotas.
2. Keep the first run for comparison: copy `eval/results/` to `eval/results-run1-before-fixes/`
   (collect_answers.py overwrites `answers.json`).
3. If `eval/.venv` is missing, recreate it: `py -3.12 -m venv eval/.venv`, then
   `eval/.venv/Scripts/python -m pip install -r eval/requirements.txt`.
4. Collect answers (about 2 minutes, about 50 Gemini calls), from `backend/`:
   `PYTHONIOENCODING=utf-8 .venv/Scripts/python ../eval/collect_answers.py`
   Check the printed lines: each answerable question should show `llm`. If several show
   `template` because of 429 errors ("LLM answer writing failed"), wait a minute and rerun.
   Contexts now come from `inspector.writer_item_ids`, so they are exactly what Gemini saw.
5. Score (about 30 to 45 minutes, a few hundred judge calls), from `eval/`:
   `PYTHONIOENCODING=utf-8 .venv/Scripts/python -u score_ragas.py`, then
   `PYTHONIOENCODING=utf-8 .venv/Scripts/python -u score_llm_text.py`.
   `score_ragas.py` stops and saves partial results if the daily cap is hit
   (`stopped_at_daily_quota` in `ragas_summary.json`); finish the next day if so.
6. Check the questions the fixes target, in `eval/results/answers.json`:
   Q12 "lowest calorie breakfast at McDonald's" should now say McDonald's has no breakfast items
   (no records, so it is not scored); Q21 "How much is a Chickenjoy?" should start
   "Prices are coming soon."; Q14 should have no field names; Q01 to Q06 stay alphabetical by design.
   Note whether the number of scored questions changed (it was 21 of 25).
7. Update the paper in both places, keeping Bryan's voice (humanizer skill) and "we":
   - Abstract and Section 10: new faithfulness, Gemini-text faithfulness, answer relevancy;
     test counts 387 backend and 85 frontend.
   - Section 4.B steps 6 and 7: Gemini gets plain labels ("not available"), replies with field
     names are rejected, price questions always answer "Prices are coming soon".
   - Section 4.B step 5 / Section 5: request words such as "breakfast" are never dropped
     (breakfast, grilled and vegetarian match related dish names); "lunch"/"dinner" do not filter;
     "big mac" is read as a dish.
   - Section 6.A: date of the second run; contexts are the records Gemini saw.
   - Section 7: Table 3 with both runs (run 1 before fixes, run 2 after), or run 2 only with run 1
     mentioned in the text; Section 7.B test counts and the new tests.
   - Section 8: move the four problems to "found in run 1 and fixed"; report what run 2 shows.
     Alphabetical order for plain searches is kept on purpose.
   - Section 9: drop the items that are now fixed.
8. Rebuild the PDF from the edited `CalCipher_Manuscript_source.html` (command above).
9. Update the Google Doc in place with the Google Docs connector (no Drive connector, so never
   recreate it). For small edits use `replaceAllText`; for rewritten paragraphs, read the doc,
   then delete and insert by index. Read the doc before every write and pass its revisionId.
   Known pitfalls: applying the NORMAL_TEXT style clears fonts set before it in the same batch;
   table cells inherit the caption's italic, so reset them to non-italic 11 pt; a font size of
   11 pt reads back as "no size" because it equals the doc default.
10. Update this file when done.
