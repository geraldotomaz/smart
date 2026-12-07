"""Grafo de pré-requisitos e memória do aluno por conceito (fase 4).

O grafo é compartilhado: um professor o edita no admin e a IA propõe conceitos
e pré-requisitos a partir das perguntas. Por isso tudo o que entra é limpo
(nome curto, só letras), e arestas que criariam ciclo são recusadas.
"""

import re

from django.db import IntegrityError, transaction
from django.db.models import F

from tutorinteligente.models import Conceito, ConhecimentoAluno, PreRequisito, normalizar

MAX_PALAVRAS = 6


def limpar_nome(nome):
    """Nome de conceito aceitável ou None: minúsculas, letras/espaços/hífen, até 60 caracteres."""
    nome = re.sub(r"[^\w\s-]|\d|_", " ", (nome or "").lower())
    nome = re.sub(r"\s+", " ", nome).strip(" -")
    if not nome or len(nome) < 3 or len(nome) > 60 or len(nome.split()) > MAX_PALAVRAS:
        return None
    return nome


def obter_ou_criar(nome):
    nome = limpar_nome(nome)
    if nome is None:
        return None
    chave = normalizar(nome)
    conceito = Conceito.objects.filter(chave=chave).first()
    if conceito is not None:
        return conceito
    try:
        with transaction.atomic():
            return Conceito.objects.create(nome=nome)
    except IntegrityError:  # outra requisição criou o mesmo conceito ao mesmo tempo
        return Conceito.objects.get(chave=chave)


def depende_de(conceito, alvo):
    """True se `conceito` já depende (direta ou indiretamente) de `alvo`."""
    vistos, fila = set(), [conceito.id]
    while fila:
        atual = fila.pop()
        if atual == alvo.id:
            return True
        if atual in vistos:
            continue
        vistos.add(atual)
        fila.extend(PreRequisito.objects.filter(conceito_id=atual).values_list("requisito_id", flat=True))
    return False


def adicionar_prerequisito(conceito, requisito, origem="professor"):
    """Liga requisito -> conceito. Recusa laço e ciclo. Devolve True se a aresta existe ao final."""
    if conceito is None or requisito is None or conceito.id == requisito.id:
        return False
    if depende_de(requisito, conceito):  # o requisito já depende do conceito: viraria ciclo
        return False
    PreRequisito.objects.get_or_create(conceito=conceito, requisito=requisito, defaults={"origem": origem})
    return True


def identificar(pergunta):
    """Modo clássico: o conceito cujo nome aparece inteiro na pergunta (o mais longo)."""
    palavras = " ".join(re.findall(r"\w+", normalizar(pergunta or "")))
    texto = f" {palavras} "
    achados = [c for c in Conceito.objects.all() if f" {c.chave} " in texto]
    return max(achados, key=lambda c: len(c.chave), default=None)


def atualizar(estudante, conceito, aprendi=0, nao_aprendi=0, acertos=0, questoes=0):
    if conceito is None:
        return None
    conhecimento, _ = ConhecimentoAluno.objects.get_or_create(estudante=estudante, conceito=conceito)
    ConhecimentoAluno.objects.filter(id=conhecimento.id).update(
        aprendi=F("aprendi") + aprendi,
        nao_aprendi=F("nao_aprendi") + nao_aprendi,
        acertos=F("acertos") + acertos,
        questoes=F("questoes") + questoes,
    )
    conhecimento.refresh_from_db()
    return conhecimento


def prerequisitos_para_rever(estudante, conceito):
    """Pré-requisitos diretos que o aluno ainda não domina (dificuldades primeiro)."""
    if conceito is None:
        return []
    situacao = {c.conceito_id: c.situacao for c in estudante.conhecimentos.all()}
    requisitos = [r for r in conceito.prerequisitos.all() if situacao.get(r.id) != "domina"]
    return sorted(requisitos, key=lambda r: situacao.get(r.id) != "dificuldade")


def resumo_da_memoria(estudante, limite=8):
    """Uma linha para o tutor: o que o aluno domina e onde tem dificuldade."""
    conhecimentos = list(estudante.conhecimentos.select_related("conceito")[:40])
    domina = [c.conceito.nome for c in conhecimentos if c.situacao == "domina"][:limite]
    dificuldade = [c.conceito.nome for c in conhecimentos if c.situacao == "dificuldade"][:limite]
    partes = []
    if domina:
        partes.append("já domina: " + ", ".join(domina))
    if dificuldade:
        partes.append("tem dificuldade com: " + ", ".join(dificuldade))
    return "; ".join(partes)
