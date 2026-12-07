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
from django.db.models import Q

from tutorinteligente.models import Material, PaginaMaterial, normalizar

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
            PaginaMaterial.objects.create(material=material, numero=numero, texto=texto)
    return material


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


def buscar(estudante, consulta, limite=MAX_RESULTADOS):
    """Páginas dos materiais do aluno que mais contêm as palavras da consulta."""
    from tutorinteligente.agentes.dominio import palavras_chave

    termos = [normalizar(t) for t in palavras_chave(consulta)]
    if not termos:
        return []
    filtro = Q()
    for termo in termos:
        filtro |= Q(texto_normalizado__icontains=termo)
    candidatas = paginas_do_aluno(estudante).filter(filtro)

    def relevancia(pagina):
        presentes = sum(t in pagina.texto_normalizado for t in termos)
        ocorrencias = sum(pagina.texto_normalizado.count(t) for t in termos)
        return presentes, ocorrencias

    minimo = max(1, (len(termos) + 1) // 2)
    ranqueadas = sorted((p for p in candidatas if relevancia(p)[0] >= minimo), key=relevancia, reverse=True)
    return ranqueadas[:limite]


def trecho_em_volta(pagina, consulta, tamanho=600):
    """Pedaço da página em volta da primeira palavra encontrada (para o modo clássico)."""
    from tutorinteligente.agentes.dominio import palavras_chave

    posicoes = [pagina.texto_normalizado.find(normalizar(t)) for t in palavras_chave(consulta)]
    posicoes = [p for p in posicoes if p >= 0]
    inicio = max(0, min(posicoes) - tamanho // 3) if posicoes else 0
    trecho = pagina.texto[inicio:inicio + tamanho]
    return ("…" if inicio else "") + trecho + ("…" if inicio + tamanho < len(pagina.texto) else "")
