"""python find.py "elective"  -> PDF pages containing the words. Use it to write test questions."""
import sys
from rag import load_chunks

if len(sys.argv) < 2:
    raise SystemExit(__doc__)
term = " ".join(sys.argv[1:]).lower()
for c in load_chunks():
    at = c["text"].lower().find(term)
    if at >= 0:
        print(f"p.{c['page']}: ...{c['text'][max(0, at - 80):at + 160]}...")
