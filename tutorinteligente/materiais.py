"""'Meus materiais': leitura, validação e busca nos arquivos enviados pelo aluno.

Só o texto extraído é guardado (por página no PDF, por trecho no TXT/MD); o
arquivo original é descartado. Cada material pertence a um aluno e só é
buscado nas perguntas dele.
"""

import logging
import re
from pathlib import PurePath

from django.conf import settings
from django.db import transaction
from tutorinteligente import busca
from tutorinteligente.models import Material, PaginaMaterial, TrechoMaterial

logger = logging.getLogger(__name__)

EXTENSOES = {".pdf": Material.PDF, ".txt": Material.TXT, ".md": Material.MD, ".markdown": Material.MD}
TAMANHO_TRECHO = 3000  # caracteres por trecho de TXT/MD
MAX_RESULTADOS = 5


class MaterialInvalido(Exception):
    """Erro com mensagem pronta para mostrar ao aluno."""


def salvar_material(estudante, arquivo):
    """Valida, extrai o texto e grava. Levanta MaterialInvalido com o motivo."""
    if estudante.materiais.count() >= settings.STI_MATERIAIS_MAX_ARQUIVOS:
        raise MaterialInvalido(
            f"Você já tem {settings.STI_MATERIAIS_MAX_ARQUIVOS} materiais. Apague algum para enviar outro."
        )
    nome = PurePath(arquivo.name or "").name[:255] or "material"
    tipo = EXTENSOES.get(PurePath(nome).suffix.lower())
    if tipo is None:
        raise MaterialInvalido("Envie um arquivo PDF, TXT ou Markdown (.md).")
    if arquivo.size > settings.STI_MATERIAL_MAX_BYTES:
        raise MaterialInvalido(
            f"O arquivo passa de {settings.STI_MATERIAL_MAX_BYTES // (1024 * 1024)} MB. "
            "Envie só os capítulos que você está estudando."
        )

    dados = arquivo.read()
    paginas = _paginas_pdf(dados) if tipo == Material.PDF else _trechos_texto(dados)
    paginas = [p for p in paginas if p.strip()]
    total = sum(len(p) for p in paginas)
    if total > settings.STI_MATERIAL_MAX_CARACTERES:
        raise MaterialInvalido(
            "O texto do arquivo é longo demais. Envie só os capítulos que você está estudando."
        )

    with transaction.atomic():
        material = Material.objects.create(estudante=estudante, nome_arquivo=nome, tipo=tipo, caracteres=total)
        for numero, texto in enumerate(paginas, start=1):
            pagina = PaginaMaterial.objects.create(material=material, numero=numero, texto=texto)
            for ordem, trecho in enumerate(busca.dividir_em_trechos(texto), start=1):
                TrechoMaterial.objects.create(pagina=pagina, ordem=ordem, texto=trecho)
    indexar(material)
    return material


def indexar(material, contextualizar=None, client=None):
    """Contexto (Haiku, se a IA estiver ativa) e embeddings locais. Melhor esforço:
    o material já está salvo e buscável pelo BM25 mesmo se isto falhar."""
    from tutorinteligente import contexto, embeddings

    uso = None
    if settings.STI_CONTEXTUALIZAR if contextualizar is None else contextualizar:
        try:
            uso = contexto.contextualizar(material, client=client)
        except Exception as erro:
            logger.warning("Falha ao contextualizar o material %s: %r", material.id, erro)
    try:
        embeddings.indexar(list(TrechoMaterial.objects.filter(pagina__material=material)))
    except Exception as erro:
        logger.warning("Falha ao calcular embeddings do material %s: %r", material.id, erro)
    return uso


def _paginas_pdf(dados):
    if not dados.startswith(b"%PDF"):
        raise MaterialInvalido("Este arquivo não parece ser um PDF válido.")
    try:
        from io import BytesIO

        from pypdf import PdfReader

        leitor = PdfReader(BytesIO(dados))
        if leitor.is_encrypted and not leitor.decrypt(""):
            raise MaterialInvalido("Este PDF tem senha. Envie uma versão sem proteção.")
        if len(leitor.pages) > settings.STI_MATERIAL_MAX_PAGINAS:
            raise MaterialInvalido(
                f"O PDF tem mais de {settings.STI_MATERIAL_MAX_PAGINAS} páginas. "
                "Envie só os capítulos que você está estudando."
            )
        paginas = [_limpar(pagina.extract_text() or "") for pagina in leitor.pages]
    except MaterialInvalido:
        raise
    except Exception as erro:  # PDFs malformados levantam erros variados no pypdf
        logger.warning("Falha ao ler PDF: %r", erro)
        raise MaterialInvalido("Não consegui ler este PDF. Tente exportá-lo de novo ou envie em TXT.")
    if sum(len(p.strip()) for p in paginas) < 50:
        raise MaterialInvalido(
            "Não encontrei texto neste PDF. Ele parece ser digitalizado (imagem); "
            "envie uma versão com texto selecionável."
        )
    return paginas


def _trechos_texto(dados):
    for codificacao in ("utf-8-sig", "cp1252"):
        try:
            texto = dados.decode(codificacao)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise MaterialInvalido("Não consegui ler o texto deste arquivo.")
    texto = _limpar(texto)
    if not texto.strip():
        raise MaterialInvalido("O arquivo está vazio.")
    # Divide em trechos nos limites de parágrafo.
    trechos, atual = [], ""
    for paragrafo in re.split(r"\n\s*\n", texto):
        if atual and len(atual) + len(paragrafo) > TAMANHO_TRECHO:
            trechos.append(atual)
            atual = ""
        atual = f"{atual}\n\n{paragrafo}" if atual else paragrafo
    trechos.append(atual)
    return trechos


def _limpar(texto):
    texto = texto.replace("\x00", "").replace("\r\n", "\n")
    return re.sub(r"[ \t]+\n", "\n", texto).strip()


def paginas_do_aluno(estudante):
    return PaginaMaterial.objects.filter(material__estudante=estudante).select_related("material")


def total_caracteres(estudante):
    return sum(estudante.materiais.values_list("caracteres", flat=True))


def trechos_do_aluno(estudante):
    return TrechoMaterial.objects.filter(pagina__material__estudante=estudante).select_related("pagina__material")


def buscar(estudante, consulta, limite=MAX_RESULTADOS, metodo="hibrida"):
    """Trechos dos materiais do aluno mais relevantes para a consulta (busca híbrida)."""
    trechos = list(trechos_do_aluno(estudante))
    return [trechos[i] for i in busca.ranquear(trechos, consulta, limite, metodo)]
