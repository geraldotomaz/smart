"""Experimento A/B: qual tutor ajuda o aluno a aprender mais.

- Só participa quem aceita o termo (views.pesquisa). Quem não aceita, ou sai,
  usa o tutor padrão (Claude) e não entra no relatório.
- O grupo é sorteado uma vez, ao aceitar, e nunca muda. O sorteio usa blocos
  embaralhados por escolaridade: os grupos ficam equilibrados e a ordem não é
  previsível (depende da SECRET_KEY).
- Cada Interacao registra o tutor que de fato respondeu (campo `tutor`). Se o
  tutor do grupo falhar, a resposta vem do modo clássico, nunca do outro grupo.
- O aluno não sabe em que grupo está: a tela não mostra o nome do modelo.

Ligar: STI_AB_ATIVO=1, STI_AB_GRUPOS=claude,local e STI_AB_RESPONSAVEL (quem
conduz a pesquisa e como falar com essa pessoa).
"""

import hashlib
import random
import secrets

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import transaction
from django.utils import timezone

from tutorinteligente.models import Conversa, Estudante

# Tutor com IA de cada grupo: caminho da classe com o método responder(), como o TutorLLM.
# O tutor local (modelo aberto treinado no projeto llm-learning) ainda não tem
# adaptador: enquanto for None, o grupo "local" não pode ser ligado.
TUTORES = {
    "claude": "tutorinteligente.agentes.tutor_llm.TutorLLM",
    "local": None,
}
CLASSICO = "classico"
TAMANHO_BLOCO_POR_GRUPO = 2


def ativo():
    return settings.STI_AB_ATIVO


def grupos():
    return list(settings.STI_AB_GRUPOS)


def validar():
    """Chamado ao iniciar o Django (apps.py): configuração inválida não sobe."""
    if not ativo():
        return
    if not settings.STI_LLM_ATIVO:
        raise ImproperlyConfigured("STI_AB_ATIVO exige o tutor com IA ligado (STI_LLM).")
    if len(set(grupos())) < 2:
        raise ImproperlyConfigured("STI_AB_GRUPOS precisa de pelo menos dois grupos diferentes.")
    for grupo in grupos():
        if grupo not in TUTORES:
            raise ImproperlyConfigured(f"Grupo desconhecido em STI_AB_GRUPOS: {grupo!r}.")
        if TUTORES[grupo] is None:
            raise ImproperlyConfigured(
                f"O grupo {grupo!r} ainda não tem tutor implementado (adaptador do modelo local)."
            )
    if not settings.STI_AB_RESPONSAVEL:
        raise ImproperlyConfigured("STI_AB_RESPONSAVEL: informe quem conduz a pesquisa e o contato.")


def criar_tutor(grupo, dominio):
    from django.utils.module_loading import import_string

    caminho = TUTORES[grupo]
    if caminho is None:
        raise ImproperlyConfigured(f"O grupo {grupo!r} não tem tutor implementado.")
    return import_string(caminho)(dominio=dominio)


def participa(estudante):
    return ativo() and estudante.pesquisa_consentimento == Estudante.ACEITOU and bool(estudante.grupo_experimento)


def grupo_do(estudante):
    """Grupo do aluno no experimento, ou None se ele não participa."""
    return estudante.grupo_experimento if participa(estudante) else None


def _sortear(estrato, posicao, lista):
    """Grupo na posição `posicao` dos blocos embaralhados do estrato."""
    tamanho = TAMANHO_BLOCO_POR_GRUPO * len(lista)
    bloco, indice = divmod(posicao, tamanho)
    semente = hashlib.sha256(f"{settings.SECRET_KEY}|ab|{estrato}|{bloco}".encode()).hexdigest()
    sequencia = [g for g in lista for _ in range(TAMANHO_BLOCO_POR_GRUPO)]
    random.Random(semente).shuffle(sequencia)
    return sequencia[indice]


def aceitar(estudante, permite_treino):
    """Registra o aceite e, na primeira vez, sorteia o grupo e abre uma conversa nova."""
    with transaction.atomic():
        estudante = Estudante.objects.select_for_update().get(pk=estudante.pk)
        estudante.pesquisa_consentimento = Estudante.ACEITOU
        estudante.pesquisa_treino = permite_treino
        estudante.pesquisa_respondida_em = timezone.now()
        if not estudante.pesquisa_codigo:
            estudante.pesquisa_codigo = _novo_codigo()
        if not estudante.grupo_experimento:
            # Trava os já sorteados do estrato para que dois aceites simultâneos não peguem a mesma posição.
            ja_sorteados = list(
                Estudante.objects.select_for_update()
                .filter(escolaridade=estudante.escolaridade)
                .exclude(grupo_experimento="")
                .values_list("pk", flat=True)
            )
            estudante.grupo_experimento = _sortear(estudante.escolaridade, len(ja_sorteados), grupos())
            estudante.grupo_atribuido_em = timezone.now()
            # O tutor do grupo não deve receber, como histórico, respostas dadas por outro tutor.
            Conversa.objects.create(estudante=estudante)
        estudante.save()
    return estudante


def recusar(estudante):
    """Recusa ou saída: volta ao tutor padrão e sai do relatório. O grupo fica guardado (nunca é ressorteado)."""
    estudante.pesquisa_consentimento = Estudante.RECUSOU
    estudante.pesquisa_treino = False
    estudante.pesquisa_respondida_em = timezone.now()
    estudante.save(update_fields=["pesquisa_consentimento", "pesquisa_treino", "pesquisa_respondida_em"])
    if estudante.grupo_experimento:
        Conversa.objects.create(estudante=estudante)
    return estudante


def _novo_codigo():
    alfabeto = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # sem 0/O e 1/I, para copiar no papel
    while True:
        codigo = "".join(secrets.choice(alfabeto) for _ in range(6))
        if not Estudante.objects.filter(pesquisa_codigo=codigo).exists():
            return codigo
