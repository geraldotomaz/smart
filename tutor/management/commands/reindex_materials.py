"""Prepares material search: python manage.py reindex_materials [--context]

- Downloads the embeddings model (the first time) and computes the vectors that are missing or were made with
  another model (e.g. after changing SMART_EMBEDDINGS_MODEL).
- Splits into chunks the pages that don't have chunks yet.
- With --context, generates the context sentence (Claude Haiku) for chunks without context. This calls the API
  and costs money.
"""

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db.models import Q

from tutor import context, embeddings, search
from tutor.models import Material, MaterialChunk, MaterialPage

HAIKU_PRICES = {
    "input_tokens": 0.10,
    "output_tokens": 0.50,
    "cache_read_input_tokens": 0.01,
    "cache_creation_input_tokens": 0.125,
}  # USD per million tokens (prompt up to 100k tokens)


class Command(BaseCommand):
    help = "Computes chunks, embeddings and (with --context) contexts for the materials."

    def add_arguments(self, parser):
        parser.add_argument("--context", action="store_true", help="Generates context with Claude Haiku (costs).")

    def handle(self, *args, **options):
        new = 0
        for page in MaterialPage.objects.filter(chunks__isnull=True):
            for position, text in enumerate(search.split_into_chunks(page.text), start=1):
                MaterialChunk.objects.create(page=page, position=position, text=text)
                new += 1
        self.stdout.write(f"Chunks created: {new}")

        if options["context"]:
            missing = Material.objects.filter(pages__chunks__context="").distinct()
            for material in missing:
                usage = context.contextualize(material)
                cost = sum(usage[k] * p for k, p in HAIKU_PRICES.items()) / 1e6
                self.stdout.write(
                    f"Context for {material}: {usage['calls']} calls, {usage['failures']} failures, "
                    f"cache read {usage['cache_read_input_tokens']} tokens, ~USD {cost:.4f}"
                )

        if not embeddings.available():
            self.stdout.write("Semantic search unavailable (install requirements-search.txt); going on with BM25 only.")
            return
        pending = list(
            MaterialChunk.objects.filter(
                Q(embedding__isnull=True) | ~Q(embedding_model=settings.SMART_EMBEDDINGS_MODEL)
            )
        )
        if options["context"]:  # context changes the indexed text: recompute everything
            pending = list(MaterialChunk.objects.all())
        for start in range(0, len(pending), 256):
            embeddings.index(pending[start : start + 256])
        self.stdout.write(f"Embeddings computed: {len(pending)} ({settings.SMART_EMBEDDINGS_MODEL})")
