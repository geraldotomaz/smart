from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.conf import settings
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from tutorinteligente.agentes.aluno import QI_POR_APRENDIZADO
from tutorinteligente.agentes.tutor import Tutor
from tutorinteligente.forms import CadastroForm
from tutorinteligente.materiais import MaterialInvalido, salvar_material
from tutorinteligente.models import Interacao, Material


# Ambiente (Agente Interface): o aluno faz perguntas e recebe objetos de ensino.
@login_required
def ambiente(request):
    tutor = Tutor()
    contexto = {"dados_estudante": tutor.acao("estudante_entrou", request.user)}

    if request.method == "POST":
        pergunta = request.POST.get("pergunta", "").strip()
        if pergunta:
            contexto["pergunta"] = pergunta
            contexto["resposta"] = tutor.acao("estudante_perguntou", request.user, pergunta)
            contexto["trechos"] = tutor.trechos
            contexto["interacao"] = tutor.interacao
            _avisar_falha_ia(request, tutor)
    return render(request, "index.html", _com_objetos_mostrados(contexto))


def _com_objetos_mostrados(contexto):
    """Ids dos objetos de ensino exibidos, para o 'Não Aprendi' não repetir."""
    resposta = contexto.get("resposta") or []
    objetos = getattr(resposta, "objetos", resposta)
    contexto["objetos_mostrados"] = [o.id for o in objetos]
    return contexto


def _avisar_falha_ia(request, tutor):
    if tutor.falha_ia:
        messages.warning(request, "O tutor com IA está indisponível agora. Mostrando o conteúdo da base.")


@login_required
@require_POST
def aprendi(request):
    interacao = _interacao_do_aluno(request)
    if interacao is not None:
        interacao.resultado = Interacao.APRENDI
        interacao.save(update_fields=["resultado"])
    Tutor().acao("estudante_aprendeu", request.user)
    messages.success(request, f"Muito bem! Você ganhou {QI_POR_APRENDIZADO} pontos de QI.")
    return redirect("ambiente")


def _interacao_do_aluno(request):
    """A pergunta a que o feedback se refere; filtrada pelo dono."""
    id_ = request.POST.get("interacao", "")
    if not id_.isdigit():
        return None
    return Interacao.objects.filter(id=int(id_), estudante__usuario=request.user).first()


@login_required
@require_POST
def nao_aprendi(request):
    tutor = Tutor()
    pergunta = request.POST.get("pergunta", "").strip()
    vistos = [int(i) for i in request.POST.getlist("objeto_visto") if i.isdigit()]
    anterior = _interacao_do_aluno(request)
    if anterior is not None:
        anterior.resultado = Interacao.NAO_APRENDI
        anterior.save(update_fields=["resultado"])
    resposta = tutor.acao("estudante_nao_aprendeu", request.user, pergunta, objetos_vistos=vistos)
    _avisar_falha_ia(request, tutor)
    if resposta:
        messages.info(request, "Sem problema! Vamos tentar outra explicação.")
    contexto = {
        "dados_estudante": tutor.acao("estudante_entrou", request.user),
        "pergunta": pergunta,
        "resposta": resposta,
        "objetos_vistos": vistos,
        "trechos": tutor.trechos,
        "interacao": tutor.interacao,
    }
    return render(request, "index.html", _com_objetos_mostrados(contexto))


# "Meus materiais": o aluno envia arquivos que o tutor usa como primeira fonte.
@login_required
def meus_materiais(request):
    estudante = Tutor().acao("estudante_entrou", request.user)
    if request.method == "POST":
        arquivo = request.FILES.get("arquivo")
        if arquivo is None:
            messages.warning(request, "Escolha um arquivo para enviar.")
        else:
            try:
                material = salvar_material(estudante, arquivo)
            except MaterialInvalido as erro:
                messages.warning(request, str(erro))
            else:
                messages.success(
                    request, f"{material.nome_arquivo} enviado ({material.paginas.count()} "
                    f"{'páginas' if material.tipo == Material.PDF else 'trechos'})."
                )
        return redirect("meus_materiais")
    return render(request, "materiais.html", {
        "dados_estudante": estudante,
        "materiais": estudante.materiais.all(),
        "limite_arquivos": settings.STI_MATERIAIS_MAX_ARQUIVOS,
        "limite_mb": settings.STI_MATERIAL_MAX_BYTES // (1024 * 1024),
        "limite_paginas": settings.STI_MATERIAL_MAX_PAGINAS,
        "ia_ativa": settings.STI_LLM_ATIVO,
    })


@login_required
@require_POST
def apagar_material(request, material_id):
    # Filtrar pelo dono garante que um aluno não apague o material de outro.
    material = get_object_or_404(Material, id=material_id, estudante__usuario=request.user)
    nome = material.nome_arquivo
    material.delete()
    messages.success(request, f"{nome} apagado.")
    return redirect("meus_materiais")


@login_required
def desempenho(request):
    """Relatório de desempenho do aluno (um dos objetivos do TCC de 2013)."""
    estudante = Tutor().acao("estudante_entrou", request.user)
    interacoes = estudante.interacoes.select_related("conceito", "avaliacao")
    avaliacoes = [i.avaliacao for i in interacoes if hasattr(i, "avaliacao") and i.avaliacao.respondida_em]
    conhecimentos = list(estudante.conhecimentos.select_related("conceito"))
    return render(request, "desempenho.html", {
        "dados_estudante": estudante,
        "interacoes": interacoes[:50],
        "total": interacoes.count(),
        "aprendi": interacoes.filter(resultado=Interacao.APRENDI).count(),
        "nao_aprendi": interacoes.filter(resultado=Interacao.NAO_APRENDI).count(),
        "acertos": sum(a.acertos for a in avaliacoes),
        "questoes": sum(len(a.perguntas) for a in avaliacoes),
        "domina": [c for c in conhecimentos if c.situacao == "domina"],
        "dificuldades": [c for c in conhecimentos if c.situacao == "dificuldade"],
        "estudando": [c for c in conhecimentos if c.situacao == "estudando"],
    })


@login_required
@require_POST
def apagar_historico(request):
    estudante = Tutor().acao("estudante_entrou", request.user)
    estudante.interacoes.all().delete()
    estudante.conhecimentos.all().delete()
    messages.success(request, "Seu histórico e sua memória de estudos foram apagados.")
    return redirect("desempenho")


def como_funciona(request):
    return render(request, "como_funciona.html")


def sobre(request):
    return render(request, "sobre.html")


def cadastro(request):
    form = CadastroForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        usuario = form.save()
        estudante = Tutor().acao("estudante_entrou", usuario)
        estudante.escolaridade = form.cleaned_data["escolaridade"]
        estudante.save(update_fields=["escolaridade"])
        login(request, usuario)
        return redirect("ambiente")
    return render(request, "cadastro.html", {"form": form})
