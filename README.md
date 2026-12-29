# Campus Desk: document answers that stay on your laptop

Ask questions about a 40+ page public curriculum. Every answer shows the PDF page and passage it came from.
Model: `granite3.3:2b` (2.5B parameters, Apache 2.0). Embeddings: `nomic-embed-text`. No paid API, no cloud model.

## Run it (under 10 minutes on a normal connection)

Needs Python 3.9+, 8 GB RAM, about 3 GB free disk, and [Ollama](https://ollama.com/download) installed and open.

- **Windows:** double-click `run.bat`
- **macOS / Linux:** `sh run.sh`

The script downloads the two models, installs the Python packages and starts the app at http://127.0.0.1:8000. The curriculum text is already included. After the first run it works with Wi-Fi off.

By hand: `ollama pull granite3.3:2b`, `ollama pull nomic-embed-text`, `pip install -r requirements.txt`, `python app.py`.

## Measure it

1. Questions are in `eval/questions.csv` (10 easy, 10 hard, 5 not in the document). Check them against the document.
2. `python evaluate.py` writes `eval/evaluation.xlsx` with all answers, both runs and the summary.
3. Check each row by hand, fix columns `correct` and `made_up`, save, then run `python evaluate.py summary`.

**The one change tested:** retrieval, keyword only (BM25) against hybrid (BM25 + embeddings). Model, chunks and prompt stay the same.

**How the numbers are defined**
- Accuracy: all expected facts present. For unanswerable questions, the assistant refuses.
- Made up: it answered an unanswerable question, or stated a number that is not in the retrieved passages. The automatic check misses wrong words, so review by hand.
- Response time: retrieval plus generation, after the model has loaded.
- Memory: peak resident memory of the app and Ollama processes, sampled 5 times a second. On GPU machines, note GPU memory from `ollama ps` too.

## Files
| Path | What it is |
|---|---|
| `app.py`, `rag.py` | Assistant |
| `evaluate.py`, `find.py`, `eval/` | Test kit |
| `data/` | AICTE curriculum text and source |
| `docs/university_scores.xlsx`, `university_notes.md` | 25 universities and top five |
| `docs/results.md` | Results and three worst failures |
| `docs/reducate_fit.md` | Fit with Reducate.ai |
| `docs/curriculum_findings.md` | Inconsistencies found in the curriculum |
| `docs/pitch_script.md`, `one_page_note.md` | Video script and note |

## Limits
The included text has lost table layout in places, which can hurt credit and course-code questions. Page numbers are PDF page positions, which differ from the printed numbers.
