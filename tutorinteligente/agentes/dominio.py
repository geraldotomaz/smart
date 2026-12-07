"""Agente Domínio: guarda o conhecimento e o busca na web quando necessário.

Primeiro consulta a base de conhecimento (Objeto_Ensino). Se não houver
resposta, busca na Wikipedia em português e guarda o resultado na base, que
fica maior a cada pergunta nova, como propunha o TCC. Em 2013 a busca externa
raspava os resultados do Google; a API da Wikipedia é estável e permite esse uso.
"""

import json
import logging
import random
import re
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings
from django.db.models import Q

from tutorinteligente.models import Objeto_Ensino, normalizar

logger = logging.getLogger(__name__)

# Artigos, preposições, pronomes e palavras de pergunta descartados da busca.
STOPWORDS = set(
    """
    a o as os um uma uns umas de do da dos das d em no na nos nas num numa
    por pelo pela pelos pelas para pra pro com sem sob sobre entre ate
    e ou mas que se ao aos à às é ser são foi era sao
    eu tu ele ela nos vos eles elas me te lhe meu minha seu sua
    isso isto esse essa este esta aquele aquela qual quais quem
    como onde quando porque porquê quanto quantos quantas
    o que oque explique explica significa significado defina definicao definição
    """.split()
)

# Tamanho do conteúdo por nível: o nível superior recebe o texto mais completo.
TAMANHO_CONTEUDO = {1: 2500, 2: 8000}
MAX_RESULTADOS = 3


def palavras_chave(pergunta):
    """Extrai as palavras relevantes da pergunta, sem stopwords e pontuação."""
    stop = {normalizar(p) for p in STOPWORDS}
    palavras = re.findall(r"\w+", pergunta.lower())
    return [p for p in palavras if normalizar(p) not in stop and len(p) > 1]


class Dominio:
    def acao(self, percepcao, pergunta, nivel_objeto_ensino, excluir=()):
        """excluir: ids de objetos que o aluno já viu e não entendeu."""
        if percepcao == "enviar_objeto_ensino":
            return self.procurar_objeto_ensino(pergunta, nivel_objeto_ensino, excluir)
        raise ValueError(f"Percepção desconhecida: {percepcao}")

    def procurar_objeto_ensino(self, pergunta, nivel, excluir=()):
        objetos = self.buscar_na_base(pergunta, nivel, excluir)
        if objetos:
            return objetos
        objeto = self.buscar_na_web(pergunta, nivel, excluir)
        return [objeto] if objeto else []

    def buscar_na_base(self, pergunta, nivel, excluir=()):
        termos = palavras_chave(pergunta)
        if not termos:
            return []
        # As tags são salvas sem acento (ver Objeto_Ensino.save), então
        # "fotossintese" encontra "fotossíntese".
        filtro = Q()
        for termo in termos:
            filtro |= Q(tags__icontains=normalizar(termo)) | Q(titulo__icontains=termo)
        candidatos = Objeto_Ensino.objects.filter(filtro, nivel=nivel).exclude(id__in=excluir)

        def relevancia(objeto):
            texto = normalizar(f"{objeto.titulo} {objeto.tags}")
            return sum(normalizar(t) in texto for t in termos)

        # Exige que a maioria dos termos da pergunta apareça no objeto.
        minimo = max(1, (len(termos) + 1) // 2)
        ranqueados = sorted(
            (o for o in candidatos if relevancia(o) >= minimo), key=relevancia, reverse=True
        )
        return ranqueados[:MAX_RESULTADOS]

    def buscar_na_web(self, pergunta, nivel, excluir=()):
        termos = palavras_chave(pergunta)
        consulta = " ".join(termos) or pergunta
        fontes_vistas = set(Objeto_Ensino.objects.filter(id__in=excluir).values_list("fonte", flat=True))
        pagina = self.consultar_wikipedia(consulta, ignorar=fontes_vistas)
        if not pagina or not pagina.get("extract"):
            return None

        texto = pagina["extract"].strip()
        introducao, _, resto = texto.partition("\n\n\n==")
        conteudo = ("==" + resto) if resto else ""
        limite = TAMANHO_CONTEUDO.get(nivel, TAMANHO_CONTEUDO[1])
        if len(conteudo) > limite:
            conteudo = conteudo[:limite].rsplit(" ", 1)[0] + "…"

        titulo = pagina["title"]
        url = pagina.get("fullurl", "")
        existente = Objeto_Ensino.objects.filter(fonte=url, nivel=nivel).first() if url else None
        if existente:
            # O artigo já estava na base com outras palavras-chave: amplia as tags.
            novas = [t for t in termos if normalizar(t) not in existente.tags]
            if novas:
                existente.tags = f"{existente.tags} {' '.join(novas)}".strip()
                existente.save(update_fields=["tags"])
            return existente

        return Objeto_Ensino.objects.create(
            titulo=titulo[:255],
            introducao=introducao.strip(),
            conteudo=conteudo.strip(),
            tags=" ".join(dict.fromkeys([*termos, *palavras_chave(titulo)])),
            nivel=nivel,
            fonte=url,
        )

    def consultar_wikipedia(self, consulta, ignorar=()):
        """Devolve o artigo mais relevante (com texto) cuja URL não está em `ignorar`.

        A API só entrega o texto completo de um artigo por vez, então primeiro
        listamos os candidatos e depois baixamos o texto do escolhido.
        """
        busca = self._chamar_api(
            {
                "generator": "search",
                "gsrsearch": consulta,
                "gsrlimit": "5",
                "prop": "info",
                "inprop": "url",
            }
        )
        candidatos = sorted(busca.get("query", {}).get("pages", []), key=lambda p: p.get("index", 0))
        escolhido = next((p for p in candidatos if p.get("fullurl") not in ignorar), None)
        if escolhido is None:
            return None
        texto = self._chamar_api(
            {"pageids": str(escolhido["pageid"]), "prop": "extracts", "explaintext": "1"}
        )
        paginas = texto.get("query", {}).get("pages", [])
        escolhido["extract"] = paginas[0].get("extract", "") if paginas else ""
        return escolhido

    # Indica se a última consulta falhou por indisponibilidade (e não por falta de resultado).
    falha_wikipedia = False

    def _chamar_api(self, parametros, tentativas=4):
        parametros = {"action": "query", "format": "json", "formatversion": "2", **parametros}
        url = f"{settings.STI_WIKIPEDIA_API}?{urlencode(parametros)}"
        requisicao = Request(url, headers={"User-Agent": settings.STI_USER_AGENT})
        for tentativa in range(tentativas):
            try:
                with urlopen(requisicao, timeout=settings.STI_TIMEOUT) as resposta:
                    return json.load(resposta)
            except HTTPError as erro:
                # 429 (muitas requisições) e 5xx são passageiros: espera e tenta de novo.
                if (erro.code == 429 or erro.code >= 500) and tentativa < tentativas - 1:
                    espera = _segundos(erro.headers.get("Retry-After")) or 2 ** tentativa
                    time.sleep(min(espera, 10) + random.uniform(0, 1))
                    continue
                falha = erro
            except (URLError, TimeoutError, ValueError) as erro:
                falha = erro
            logger.warning("Falha ao consultar a Wikipedia (%s): %s", parametros, falha)
            self.falha_wikipedia = True
            return {}


def _segundos(valor):
    try:
        return float(valor)
    except (TypeError, ValueError):
        return None
