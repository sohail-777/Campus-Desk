"""Run the 25 questions with both retrieval methods and write eval/evaluation.xlsx.

python evaluate.py           run the test
python evaluate.py summary   recompute the table after you correct verdicts in the sheet
"""
import csv, platform, sys, threading, time
from pathlib import Path

import psutil
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font

import rag

QUESTIONS = Path("eval/questions.csv")
OUT = Path("eval/evaluation.xlsx")
COLS = ["id", "type", "question", "expected", "gold_page", "answer", "pages_used",
        "seconds", "correct", "made_up", "review_note"]


def read_questions():
    rows = list(csv.DictReader(QUESTIONS.open(encoding="utf-8-sig")))
    empty = [r["id"] for r in rows if not r["question"].strip()
             or (r["type"] != "unanswerable" and not (r["expected"].strip() and r["gold_page"].strip()))]
    count = {t: sum(r["type"] == t for r in rows) for t in ("easy", "hard", "unanswerable")}
    if empty or count != {"easy": 10, "hard": 10, "unanswerable": 5}:
        raise SystemExit(f"Finish eval/questions.csv first. Incomplete ids: {empty}. Counts: {count}")
    return rows


def grade(row, answer, passages):
    """First-pass grade. 'expected' is key facts separated by ; (all must appear; | separates accepted wordings). Review by hand."""
    refused = rag.REFUSAL.lower().rstrip(".") in answer.lower()
    if row["type"] == "unanswerable":
        return int(refused), int(not refused)
    if refused:
        return 0, 0
    norm = lambda s: " " + " ".join(rag.re.findall(r"[a-z0-9]+", s.lower())) + " "
    body = rag.re.sub(r"\(p\.?\s*\d+\)", "", answer)
    correct = int(all(any(norm(a) in norm(body) for a in k.split("|")) for k in row["expected"].split(";")))
    context = " ".join(p["text"] for p in passages) + " " + row["question"]
    invented = set(rag.re.findall(r"\d+", body)) - set(rag.re.findall(r"\d+", context))
    return correct, int(bool(invented))


class PeakMemory(threading.Thread):
    """Peak resident memory of this program plus all Ollama processes, sampled 5x a second."""
    def __init__(self):
        super().__init__(daemon=True)
        self.peak, self.done = 0, False

    def run(self):
        me = psutil.Process().pid
        while not self.done:
            total = 0
            for p in psutil.process_iter(["pid", "name", "memory_info"]):
                name = (p.info["name"] or "").lower()
                if p.info["memory_info"] and (p.info["pid"] == me or "ollama" in name or "llama" in name):
                    total += p.info["memory_info"].rss
            self.peak = max(self.peak, total)
            time.sleep(0.2)


def run(method, questions, sheet):
    for m in (rag.MODEL, rag.EMBED):  # unload, so each run's memory is measured cleanly
        try:
            rag.post("/api/generate", {"model": m, "keep_alive": 0})
        except Exception:
            pass
    time.sleep(3)
    memory = PeakMemory()
    memory.start()
    index = rag.Index(method)
    index.ask("warm up")  # model load time is not counted in response time
    sheet.append(COLS)
    for row in questions:
        r = index.ask(row["question"])
        correct, made_up = grade(row, r["answer"], r["passages"])
        sheet.append([row["id"], row["type"], row["question"], row["expected"], row["gold_page"],
                      rag.re.sub(r"[\x00-\x08\x0b-\x1f]", " ", r["answer"]), ", ".join(str(p["page"]) for p in r["passages"]),
                      round(r["seconds"], 2), correct, made_up, ""])
        for cell in sheet[sheet.max_row]:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
            if cell.data_type == "f":
                cell.data_type = "s"  # model output must never run as a formula
        print(method, row["id"], "OK" if correct else "WRONG", f"{r['seconds']:.1f}s")
    for letter, width in zip("ABCDEFGHIJK", (5, 13, 40, 24, 9, 60, 14, 9, 8, 8, 30)):
        sheet.column_dimensions[letter].width = width
    for cell in sheet[1]:
        cell.font = Font(bold=True)
    sheet.freeze_panes = "A2"
    memory.done = True
    memory.join()
    return round(memory.peak / 1024 ** 3, 2)


def add_summary(book):
    s = book["summary"]
    lines = [("Metric", "Before: bm25", "After: hybrid"),
             ("Accuracy (all 25)", "=AVERAGE({s}!I2:I26)", "0%"),
             ("Accuracy, easy", '=AVERAGEIF({s}!B2:B26,"easy",{s}!I2:I26)', "0%"),
             ("Accuracy, hard", '=AVERAGEIF({s}!B2:B26,"hard",{s}!I2:I26)', "0%"),
             ("Correct refusals (5)", '=SUMIF({s}!B2:B26,"unanswerable",{s}!I2:I26)', "0"),
             ("Made something up (of 25)", "=SUM({s}!J2:J26)", "0"),
             ("Average response time, s", "=AVERAGE({s}!H2:H26)", "0.00")]
    s.append(lines[0])
    for r, (label, formula, fmt) in enumerate(lines[1:], 2):
        s.append([label, formula.format(s="bm25"), formula.format(s="hybrid")])
        for cell in s[r][1:]:
            cell.number_format = fmt
    for letter in "ABC":
        s.column_dimensions[letter].width = 30


def summary():
    book = load_workbook(OUT)
    for name in ("bm25", "hybrid"):
        rows = [dict(zip(COLS, r)) for r in book[name].iter_rows(min_row=2, values_only=True)]
        ok = [float(r["correct"]) for r in rows]
        print(f"{name}: accuracy {sum(ok) / len(ok):.0%}, made up {sum(float(r['made_up']) for r in rows):.0f}, "
              f"avg {sum(float(r['seconds']) for r in rows) / len(rows):.2f}s")
    worst = sorted((r for r in rows if r["made_up"] or not r["correct"]),
                   key=lambda r: (-float(r["made_up"]), float(r["correct"])))[:3]
    print("\nThree worst failures (hybrid):")
    for r in worst:
        print(f"  Q{r['id']}: {r['question']}\n    got: {r['answer']}\n    gold page {r['gold_page']}, used {r['pages_used']}")


def main():
    if sys.argv[1:] == ["summary"]:
        return summary()
    if OUT.exists():
        raise SystemExit(f"{OUT} exists and may hold your hand review. Rename it, then run again.")
    questions = read_questions()
    book = Workbook()
    book.active.title = "summary"
    peaks = {m: run(m, questions, book.create_sheet(m)) for m in ("bm25", "hybrid")}
    add_summary(book)
    s = book["summary"]
    s.append(["Peak memory, GB", peaks["bm25"], peaks["hybrid"]])
    s.append(["Model", rag.MODEL, rag.MODEL])
    s.append(["Machine", f"{platform.system()} {platform.machine()}, "
              f"{psutil.virtual_memory().total / 1024 ** 3:.0f} GB RAM, {psutil.cpu_count()} threads"])
    s.append(["Grading", "Automatic first pass; check columns I and J by hand against the PDF"])
    book.save(OUT)
    print(f"Saved {OUT}")
    summary()


if __name__ == "__main__":
    main()
