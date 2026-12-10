"""Eval of search in the materials (free, no API): python manage.py eval_search

For each question in evals/search/cases.json, checks whether the right chunk comes 1st (recall@1) and in the top
3 (recall@3), comparing:
- keywords: the phase 2 search (counts the words present);
- BM25; semantic (local embeddings); hybrid (BM25 + semantic, RRF).

Corpus: evals/search/*.md|txt and the materials in evals/tutor/materials/.
With --context, it first generates the context sentences with Claude Haiku (costs cents) and keeps them in
evals/search/contexts.json; later runs reuse the file at no cost.
"""

import json
from pathlib import Path
from types import SimpleNamespace

import anthropic
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from tutor import context, embeddings, materials, search
from tutor.agents.domain import keywords
from tutor.models import normalize

BASE = Path(settings.BASE_DIR) / "evals"
CONTEXTS = BASE / "search" / "contexts.json"


def _spaces(text):
    return " ".join(text.split())


class Command(BaseCommand):
    help = "Measures recall@1 and recall@3 of search in the materials (no cost)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--context",
            action="store_true",
            help="Uses context sentences (generates them with Claude Haiku if they don't exist yet; costs).",
        )

    def handle(self, *args, **options):
        files = sorted(
            f
            for f in [
                *(BASE / "search").glob("*.md"),
                *(BASE / "search").glob("*.txt"),
                *(BASE / "tutor" / "materials").iterdir(),
            ]
            if not f.name.startswith("README")
        )
        chunks = []
        for path in files:
            for page in materials._text_chunks(path.read_bytes()):
                for text in search.split_into_chunks(page):
                    chunks.append(
                        SimpleNamespace(
                            id=f"{path.name}#{len(chunks)}",
                            file=path.name,
                            page=page,
                            text=text,
                            context="",
                            embedding=None,
                            embedding_model="",
                        )
                    )
        cases = json.loads((BASE / "search" / "cases.json").read_text())

        if options["context"]:
            self._contexts(chunks)
        for c in chunks:
            c.indexed_text = f"{c.context}\n\n{c.text}" if c.context else c.text
            c.tokens = " ".join(search.tokenize(c.indexed_text))
        vectors = embeddings.embed_passages([c.indexed_text for c in chunks])
        if vectors:
            for c, v in zip(chunks, vectors, strict=True):
                c.embedding, c.embedding_model = v, settings.SMART_EMBEDDINGS_MODEL

        right = {}
        for case in cases:
            target = [i for i, c in enumerate(chunks) if _spaces(case["chunk"]) in _spaces(c.text)]
            if len(target) != 1:
                raise CommandError(f"{case['id']}: the expected chunk appears in {len(target)} chunks of the corpus.")
            right[case["id"]] = target[0]

        methods = {
            "keywords (phase 2)": lambda q: self._keywords(chunks, q),
            "BM25": lambda q: search.rank(chunks, q, 3, "bm25"),
        }
        if vectors:
            methods["semantic"] = lambda q: search.rank(chunks, q, 3, "semantic")
            methods["hybrid"] = lambda q: search.rank(chunks, q, 3, "hybrid")
        else:
            self.stdout.write("Embeddings unavailable: measuring keywords and BM25 only.")

        label = " + context" if options["context"] else ""
        self.stdout.write(
            f"{len(chunks)} chunks, {len(cases)} questions{label} "
            f"| model: {settings.SMART_EMBEDDINGS_MODEL if vectors else '-'}\n"
        )
        self.stdout.write(f"{'method':<26}{'recall@1':>9}{'recall@3':>9}  paraphrase@3  keyword@3   misses (@3)")
        for name, method in methods.items():
            r1 = r3 = 0
            by_kind, misses = {}, []
            for case in cases:
                ranking = method(case["question"])[:3]
                hit = right[case["id"]] in ranking
                r1 += bool(ranking) and ranking[0] == right[case["id"]]
                r3 += hit
                by_kind.setdefault(case["kind"], []).append(hit)
                if not hit:
                    misses.append(case["id"])
            n = len(cases)
            kind = {k: f"{sum(v)}/{len(v)}" for k, v in by_kind.items()}
            self.stdout.write(
                f"{name:<26}{r1 / n:>9.0%}{r3 / n:>9.0%}  {kind.get('paraphrase', '-'):>12}"
                f"  {kind.get('keyword', '-'):>9}   {', '.join(misses) or '-'}"
            )

    @staticmethod
    def _keywords(chunks, query):
        """The phase 2 search: counts how many of the question's words appear in the chunk."""
        terms = [normalize(t) for t in keywords(query)]
        if not terms:
            return []
        texts = [normalize(c.text) for c in chunks]

        def score(i):
            return sum(t in texts[i] for t in terms), sum(texts[i].count(t) for t in terms)

        minimum = max(1, (len(terms) + 1) // 2)
        return sorted((i for i in range(len(chunks)) if score(i)[0] >= minimum), key=score, reverse=True)

    def _contexts(self, chunks):
        saved = json.loads(CONTEXTS.read_text()) if CONTEXTS.exists() else {}
        missing = [c for c in chunks if _spaces(c.text) not in saved]
        if missing:
            client, usage = (
                anthropic.Anthropic(timeout=60, max_retries=3),
                {
                    "input_tokens": 0,
                    "output_tokens": 0,
                    "cache_read_input_tokens": 0,
                    "cache_creation_input_tokens": 0,
                    "calls": 0,
                    "failures": 0,
                },
            )
            for path in {c.file for c in missing}:
                doc = [c for c in chunks if c.file == path]
                document = "\n\n".join(dict.fromkeys(c.page for c in doc))
                pending = [c for c in doc if c in missing]
                for c in pending:
                    saved[_spaces(c.text)] = context._one(client, document, c, usage)
            CONTEXTS.write_text(json.dumps(saved, ensure_ascii=False, indent=2))
            self.stdout.write(
                f"Contexts generated: {usage['calls']} calls, {usage['failures']} failures, "
                f"cache read {usage['cache_read_input_tokens']} tokens"
            )
        for c in chunks:
            c.context = saved.get(_spaces(c.text), "")
