# Results

Fill after `python evaluate.py` and your hand review. Leave nothing estimated.

| Metric | Before: BM25 | After: hybrid |
|---|---|---|
| Accuracy (25) | | |
| Average response time (s) | | |
| Peak memory (GB) | | |
| Made something up (of 25) | | |

Machine:

## Three worst failures
| Question | What it said | Right answer and page | Why it failed | Fix next |
|---|---|---|---|---|
| | | | | |
| | | | | |
| | | | | |

To find the cause: if the gold page is not in `pages_used`, retrieval failed (try table-aware extraction or heading-based chunks). If it is there and the answer is wrong, the model failed (try a tighter prompt or a larger model under 4B).
