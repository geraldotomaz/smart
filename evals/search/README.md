# Eval of search in the materials

Free and offline: `python manage.py eval_search`.

For each question in `cases.json`, it measures whether the right chunk comes 1st (recall@1) and in the top 3
(recall@3), comparing the phase 2 keyword search, BM25, semantic search and hybrid search. The corpus is
`science-handout.md` (written for the eval) plus the materials in `evals/tutor/materials/`. The questions and
texts are in Portuguese. Half of the questions are paraphrases (words different from the text) and half use the
text's words, to catch BM25 regressions.

`--context` generates the context sentences with Claude Haiku (costs cents) and keeps them in `contexts.json`;
later runs reuse the file.

Limitation: the corpus is small (a few dozen chunks). Good for catching regressions, weak for comparing similar
methods. Real student questions would make the eval more reliable.
