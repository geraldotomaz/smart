import json
import logging
import queue
import threading

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, connections, transaction
from django.http import HttpResponseBadRequest, StreamingHttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.utils import timezone
from django.views.decorators.http import require_POST

from tutorinteligente import conceitos, experimento, quiz
from tutorinteligente.agentes.aluno import QI_POR_APRENDIZADO
from tutorinteligente.agentes.tutor import Tutor
from tutorinteligente.forms import CadastroForm
from tutorinteligente.materiais import MaterialInvalido, salvar_material
from tutorinteligente.models import Avaliacao, Conversa, Interacao, Material, Objeto_Ensino

logger = logging.getLogger(__name__)


# Ambiente (Agente Interface): o aluno faz perguntas e recebe objetos de ensino.
@login_required
def ambiente(request):
    if settings.STI_LLM_ATIVO:
        return _chat(request)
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


# Chat (fase 5): com IA, o ambiente vira uma conversa com histórico.
def _conversa_atual(estudante, criar=False):
    conversa = estudante.conversas.first()
    if conversa is None and criar:
        conversa = Conversa.objects.create(estudante=estudante)
    return conversa


def _preparar(turno, ultimo=False):
    """Anexa o que o template precisa (objetos do modo clássico, se é o último turno)."""
    ids = turno.detalhes.get("objetos") or []
    por_id = {o.id: o for o in Objeto_Ensino.objects.filter(id__in=ids)}
    turno.objetos_lista = [por_id[i] for i in ids if i in por_id]
    turno.ultimo = ultimo
    return turno


def _chat(request, tutor=None):
    tutor = tutor or Tutor()
    estudante = tutor.acao("estudante_entrou", request.user)
    if request.method == "POST" and request.resolver_match.url_name == "ambiente":
        pergunta = request.POST.get("pergunta", "").strip()
        if pergunta:
            tutor.acao("estudante_perguntou", request.user, pergunta, conversa=_conversa_atual(estudante, criar=True))
            _avisar_falha_ia(request, tutor)
    conversa = _conversa_atual(estudante)
    turnos = list(conversa.turnos.select_related("avaliacao").order_by("criado_em")) if conversa else []
    for i, turno in enumerate(turnos):
        _preparar(turno, ultimo=i == len(turnos) - 1)
    return render(
        request,
        "conversa.html",
        {
            "dados_estudante": tutor.acao("estudante_entrou", request.user),
            "turnos": turnos,
            "convite_pesquisa": experimento.ativo() and not estudante.pesquisa_consentimento,
        },
    )


@login_required
@require_POST
def conversa_nova(request):
    Conversa.objects.create(estudante=Tutor().acao("estudante_entrou", request.user))
    return redirect("ambiente")


@login_required
@require_POST
def conversa_enviar(request):
    """Responde no chat aos poucos (Server-Sent Events).

    O tutor roda numa thread e manda o texto para uma fila conforme chega; esta
    resposta repassa a fila ao navegador. No fim, envia o turno já formatado
    pelo servidor (com citações e fontes), que substitui o texto provisório.
    """
    if not settings.STI_LLM_ATIVO:
        return HttpResponseBadRequest("O chat aos poucos precisa do tutor com IA.")
    pergunta = request.POST.get("pergunta", "").strip()[:500]
    if not pergunta:
        return HttpResponseBadRequest("Pergunta vazia.")
    nao_entendeu = request.POST.get("nao_entendeu") == "1"
    anterior = _interacao_do_aluno(request) if nao_entendeu else None
    vistos = [int(i) for i in request.POST.getlist("objeto_visto") if i.isdigit()]
    fila = queue.Queue()

    def trabalhar():
        try:
            tutor = Tutor()
            estudante = tutor.acao("estudante_entrou", request.user)
            conversa = (
                anterior.conversa if anterior and anterior.conversa_id else _conversa_atual(estudante, criar=True)
            )
            evento = lambda tipo, dados: fila.put((tipo, dados))  # noqa: E731
            if nao_entendeu:
                tutor.acao(
                    "estudante_nao_aprendeu",
                    request.user,
                    pergunta,
                    objetos_vistos=vistos,
                    interacao=anterior,
                    conversa=conversa,
                    ao_evento=evento,
                )
            else:
                tutor.acao("estudante_perguntou", request.user, pergunta, conversa=conversa, ao_evento=evento)
            html = render_to_string("_turno.html", {"turno": _preparar(tutor.interacao, ultimo=True)}, request)
            aviso = "O tutor com IA está indisponível agora. Mostrando o conteúdo da base." if tutor.falha_ia else ""
            fila.put(("fim", {"html": html, "aviso": aviso}))
        except Exception:
            logger.exception("Falha no chat")
            fila.put(("erro", {"mensagem": "Algo deu errado ao responder. Tente de novo."}))
        finally:
            connections.close_all()  # a thread tem conexões próprias com o banco
            fila.put(None)

    threading.Thread(target=trabalhar, daemon=True).start()

    def eventos():
        yield ": conectado\n\n"
        while True:
            try:
                item = fila.get(timeout=settings.STI_LLM_TIMEOUT * settings.STI_LLM_MAX_ITERACOES)
            except queue.Empty:
                yield _sse("erro", {"mensagem": "O tutor demorou demais. Tente de novo."})
                return
            if item is None:
                return
            yield _sse(*item)

    resposta = StreamingHttpResponse(eventos(), content_type="text/event-stream")
    resposta["Cache-Control"] = "no-cache"
    resposta["X-Accel-Buffering"] = "no"  # proxies como o nginx não devem segurar os eventos
    return resposta


def _sse(tipo, dados):
    return f"event: {tipo}\ndata: {json.dumps(dados, ensure_ascii=False)}\n\n"


def _avisar_falha_ia(request, tutor):
    if tutor.falha_ia:
        messages.warning(request, "O tutor com IA está indisponível agora. Mostrando o conteúdo da base.")


@login_required
@require_POST
def aprendi(request):
    interacao = _interacao_do_aluno(request)
    # Com IA: o QI vem dos acertos na avaliação. Sem IA (ou se ela falhar): +10, como em 2013.
    if interacao is not None and interacao.com_ia and settings.STI_LLM_ATIVO:
        avaliacao = Avaliacao.objects.filter(interacao=interacao).first()
        if avaliacao is None:
            try:
                perguntas = quiz.gerar(interacao)
                with transaction.atomic():
                    avaliacao = Avaliacao.objects.create(
                        interacao=interacao, perguntas=perguntas, gerada_de=quiz.origem(interacao)
                    )
            except quiz.QuizIndisponivel as erro:
                logger.warning("Avaliação indisponível: %s", erro)
            except IntegrityError:  # duplo clique: a outra requisição criou primeiro
                avaliacao = Avaliacao.objects.get(interacao=interacao)
        if avaliacao is not None:
            if interacao.resultado != Interacao.APRENDI:
                Tutor().acao("estudante_aprendeu", request.user, interacao=interacao, qi=0)
            return redirect("avaliacao", avaliacao_id=avaliacao.id)
    Tutor().acao("estudante_aprendeu", request.user, interacao=interacao)
    messages.success(request, f"Muito bem! Você ganhou {QI_POR_APRENDIZADO} pontos de QI.")
    return redirect("ambiente")


@login_required
def avaliacao(request, avaliacao_id):
    avaliacao = get_object_or_404(Avaliacao, id=avaliacao_id, interacao__estudante__usuario=request.user)
    if request.method == "POST" and avaliacao.respondida_em is None:
        escolhas = []
        for i in range(len(avaliacao.perguntas)):
            valor = request.POST.get(f"q{i}", "")
            escolhas.append(int(valor) if valor.isdigit() else None)
        acertos, _ = quiz.corrigir(avaliacao.perguntas, escolhas)
        qi = acertos * settings.STI_QI_POR_ACERTO
        with transaction.atomic():
            # Só a primeira resposta conta (evita QI em dobro com duplo clique ou "voltar").
            respondeu = Avaliacao.objects.filter(id=avaliacao.id, respondida_em__isnull=True).update(
                respostas=escolhas, acertos=acertos, qi_ganho=qi, respondida_em=timezone.now()
            )
            if respondeu:
                Tutor().aluno.acao(
                    "registrar_avaliacao",
                    request.user,
                    interacao=avaliacao.interacao,
                    acertos=acertos,
                    questoes=len(avaliacao.perguntas),
                    qi=qi,
                )
        return redirect("avaliacao", avaliacao_id=avaliacao.id)

    contexto = {
        "avaliacao": avaliacao,
        "interacao": avaliacao.interacao,
        "dados_estudante": Tutor().acao("estudante_entrou", request.user),
    }
    if avaliacao.respondida_em:
        _, contexto["detalhes"] = quiz.corrigir(avaliacao.perguntas, avaliacao.respostas)
        if avaliacao.acertos * 2 < len(avaliacao.perguntas):
            # Errou a maioria: volta ao pré-requisito que o aluno ainda não domina.
            contexto["rever"] = conceitos.prerequisitos_para_rever(
                contexto["dados_estudante"], avaliacao.interacao.conceito
            )
    return render(request, "avaliacao.html", contexto)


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
    if settings.STI_LLM_ATIVO:
        # No chat, a nova explicação entra como mais um turno da mesma conversa.
        estudante = tutor.acao("estudante_entrou", request.user)
        conversa = anterior.conversa if anterior and anterior.conversa_id else _conversa_atual(estudante, True)
        tutor.acao(
            "estudante_nao_aprendeu",
            request.user,
            pergunta,
            objetos_vistos=vistos,
            interacao=anterior,
            conversa=conversa,
        )
        _avisar_falha_ia(request, tutor)
        return _chat(request, tutor)
    resposta = tutor.acao("estudante_nao_aprendeu", request.user, pergunta, objetos_vistos=vistos, interacao=anterior)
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
                    request,
                    f"{material.nome_arquivo} enviado ({material.paginas.count()} "
                    f"{'páginas' if material.tipo == Material.PDF else 'trechos'}).",
                )
        return redirect("meus_materiais")
    return render(
        request,
        "materiais.html",
        {
            "dados_estudante": estudante,
            "materiais": estudante.materiais.all(),
            "limite_arquivos": settings.STI_MATERIAIS_MAX_ARQUIVOS,
            "limite_mb": settings.STI_MATERIAL_MAX_BYTES // (1024 * 1024),
            "limite_paginas": settings.STI_MATERIAL_MAX_PAGINAS,
            "ia_ativa": settings.STI_LLM_ATIVO,
        },
    )


@login_required
@require_POST
def apagar_material(request, material_id):
    # Filtrar pelo dono garante que um aluno não apague o material de outro.
    material = get_object_or_404(Material, id=material_id, estudante__usuario=request.user)
    nome = material.nome_arquivo
    # O texto usado nas respostas fica em Interacao.fontes_texto: apaga essas cópias também.
    Interacao.objects.filter(estudante=material.estudante, fontes_texto__contains=f"(material:{material.id}#").update(
        fontes_texto=""
    )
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
    return render(
        request,
        "desempenho.html",
        {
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
            "pesquisa_ativa": experimento.ativo(),
        },
    )


@login_required
@require_POST
def apagar_historico(request):
    estudante = Tutor().acao("estudante_entrou", request.user)
    estudante.interacoes.all().delete()
    estudante.conhecimentos.all().delete()
    messages.success(request, "Seu histórico e sua memória de estudos foram apagados.")
    return redirect("desempenho")


@login_required
def pesquisa(request):
    """Termo de consentimento do experimento A/B: aceitar, recusar ou sair."""
    if not experimento.ativo():
        return redirect("ambiente")
    estudante = Tutor().acao("estudante_entrou", request.user)
    if request.method == "POST":
        if request.POST.get("decisao") == "aceito":
            experimento.aceitar(estudante, permite_treino=request.POST.get("treino") == "sim")
            messages.success(request, "Obrigado! Você está participando da pesquisa.")
        else:
            experimento.recusar(estudante)
            messages.success(request, "Tudo certo: você não participa da pesquisa. O tutor continua igual para você.")
        return redirect("desempenho")
    return render(
        request,
        "pesquisa.html",
        {"dados_estudante": estudante, "responsavel": settings.STI_AB_RESPONSAVEL},
    )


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
