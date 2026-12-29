"""Local question answering over one PDF. Talks only to Ollama on this machine."""
import hashlib, json, math, os, re, time
from collections import Counter
from pathlib import Path

import requests
from pypdf import PdfReader

OLLAMA = "http://127.0.0.1:11434"
MODEL = os.environ.get("QA_MODEL", "granite3.3:2b")
EMBED = os.environ.get("QA_EMBED", "nomic-embed-text")
PDF = Path(os.environ.get("QA_PDF", "data/document.txt"))
REFUSAL = "Not found in the document."
CHUNK_WORDS, OVERLAP, TOP_K = 180, 40, 4

session = requests.Session()
session.trust_env = False  # never route document text through a system proxy

PROMPT = """You answer questions using ONLY the passages below.
Rules:
- If the passages do not contain the answer, reply exactly: {refusal}
- Otherwise answer in at most 3 sentences and end with the page, like (p. 12).
- Do not use outside knowledge.

Passages:
{context}

Question: {question}
Answer:"""

STOP = set("a an the of in on for to is are was were be what which who how many much does do and or with by at as this that it".split())


def tokens(text):
    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in STOP]


def post(path, body, timeout=600):
    r = session.post(OLLAMA + path, json=body, timeout=timeout)
    r.raise_for_status()
    return r.json()


def load_chunks(pdf=PDF, min_pages=40):
    """Chunk page by page so every chunk has exactly one page number (PDF page, 1-based)."""
    if pdf.suffix == ".txt":  # pre-extracted text, pages separated by form feeds
        texts = pdf.read_text(encoding="utf-8").split("\f")
    else:
        texts = [page.extract_text() or "" for page in PdfReader(str(pdf)).pages]
    if len(texts) < min_pages:
        raise SystemExit(f"{pdf} has {len(texts)} pages; the brief needs at least {min_pages}.")
    chunks = []
    for page_no, text in enumerate(texts, 1):
        words = text.split()
        for start in range(0, len(words), CHUNK_WORDS - OVERLAP):
            chunks.append({"page": page_no, "text": " ".join(words[start:start + CHUNK_WORDS])})
            if start + CHUNK_WORDS >= len(words):
                break
    if not chunks:
        raise SystemExit("No text in this PDF. It is probably a scan; use a text PDF.")
    return chunks


class Index:
    def __init__(self, method="bm25"):
        if method not in ("bm25", "hybrid"):
            raise SystemExit("method must be bm25 or hybrid")
        self.method = method
        self.chunks = load_chunks()
        self.tf = [Counter(tokens(c["text"])) for c in self.chunks]
        self.avg = sum(sum(t.values()) for t in self.tf) / len(self.tf)
        self.df = Counter(w for t in self.tf for w in t)
        if method == "hybrid":
            self.vectors = self._vectors()

    def _vectors(self):
        key = hashlib.sha256((EMBED + json.dumps(self.chunks)).encode()).hexdigest()[:16]
        cache = Path("data") / f"vectors-{key}.json"
        if cache.exists():
            return json.loads(cache.read_text())
        out = []
        for i in range(0, len(self.chunks), 16):
            batch = ["search_document: " + c["text"] for c in self.chunks[i:i + 16]]
            out += post("/api/embed", {"model": EMBED, "input": batch})["embeddings"]
        cache.write_text(json.dumps(out))
        return out

    def bm25(self, question):
        n, scores = len(self.chunks), []
        for tf in self.tf:
            length, s = sum(tf.values()), 0.0
            for w in set(tokens(question)):
                if tf[w]:
                    idf = math.log(1 + (n - self.df[w] + 0.5) / (self.df[w] + 0.5))
                    s += idf * tf[w] * 2.5 / (tf[w] + 1.5 * (0.25 + 0.75 * length / self.avg))
            scores.append(s)
        return scores

    def search(self, question, k=TOP_K):
        keyword = self.bm25(question)
        ranked = sorted(range(len(keyword)), key=lambda i: -keyword[i])
        if self.method == "hybrid":
            q = post("/api/embed", {"model": EMBED, "input": "search_query: " + question})["embeddings"][0]
            norm = lambda v: math.sqrt(sum(x * x for x in v)) or 1.0
            sims = [sum(a * b for a, b in zip(q, v)) / (norm(q) * norm(v)) for v in self.vectors]
            dense = sorted(range(len(sims)), key=lambda i: -sims[i])
            fused = Counter()
            for order in (ranked, dense):  # reciprocal rank fusion
                for rank, i in enumerate(order):
                    fused[i] += 1 / (60 + rank)
            ranked = [i for i, _ in fused.most_common()]
        return [self.chunks[i] for i in ranked[:k]]

    def ask(self, question):
        start = time.perf_counter()
        passages = self.search(question)
        context = "\n\n".join(f"[page {p['page']}] {p['text']}" for p in passages)
        reply = post("/api/generate", {
            "model": MODEL, "stream": False,
            "prompt": PROMPT.format(refusal=REFUSAL, context=context, question=question),
            "options": {"temperature": 0, "seed": 7, "num_ctx": 4096, "num_predict": 200},
        })["response"].strip()
        return {"answer": reply, "passages": passages, "seconds": time.perf_counter() - start}
