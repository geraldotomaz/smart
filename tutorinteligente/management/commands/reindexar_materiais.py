"""Prepara a busca dos materiais: python manage.py reindexar_materiais [--contexto]

- Baixa o modelo de embeddings (na primeira vez) e calcula os vetores que
  faltam ou que foram feitos com outro modelo (ex.: depois de trocar
  STI_EMBEDDINGS_MODELO).
- Divide em trechos as páginas que ainda não têm trechos.
- Com --contexto, gera a frase de contexto (Claude Haiku) dos trechos sem
  contexto. Isso chama a API e custa.
"""

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db.models import Q

from tutorinteligente import busca, contexto, embeddings
from tutorinteligente.models import Material, PaginaMaterial, TrechoMaterial

PRECOS_HAIKU = {
    "input_tokens": 0.10,
    "output_tokens": 0.50,
    "cache_read_input_tokens": 0.01,
    "cache_creation_input_tokens": 0.125,
}  # US$ por milhão de tokens (prompt até 100 mil tokens)


class Command(BaseCommand):
    help = "Calcula trechos, embeddings e (com --contexto) contextos dos materiais."

    def add_arguments(self, parser):
        parser.add_argument("--contexto", action="store_true", help="Gera contexto com o Claude Haiku (custa).")

    def handle(self, *args, **opcoes):
        novas = 0
        for pagina in PaginaMaterial.objects.filter(trechos__isnull=True):
            for ordem, texto in enumerate(busca.dividir_em_trechos(pagina.texto), start=1):
                TrechoMaterial.objects.create(pagina=pagina, ordem=ordem, texto=texto)
                novas += 1
        self.stdout.write(f"Trechos criados: {novas}")

        if opcoes["contexto"]:
            sem = Material.objects.filter(paginas__trechos__contexto="").distinct()
            for material in sem:
                uso = contexto.contextualizar(material)
                custo = sum(uso[k] * p for k, p in PRECOS_HAIKU.items()) / 1e6
                self.stdout.write(
                    f"Contexto de {material}: {uso['chamadas']} chamadas, {uso['falhas']} falhas, "
                    f"cache lido {uso['cache_read_input_tokens']} tokens, ~US$ {custo:.4f}"
                )

        if not embeddings.disponivel():
            self.stdout.write("Busca semântica indisponível (instale requirements-busca.txt); seguindo só com BM25.")
            return
        pendentes = list(
            TrechoMaterial.objects.filter(
                Q(embedding__isnull=True) | ~Q(modelo_embedding=settings.STI_EMBEDDINGS_MODELO)
            )
        )
        if opcoes["contexto"]:  # o contexto muda o texto indexado: recalcula tudo
            pendentes = list(TrechoMaterial.objects.all())
        for inicio in range(0, len(pendentes), 256):
            embeddings.indexar(pendentes[inicio : inicio + 256])
        self.stdout.write(f"Embeddings calculados: {len(pendentes)} ({settings.STI_EMBEDDINGS_MODELO})")
