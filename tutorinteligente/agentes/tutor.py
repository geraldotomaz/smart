"""Agente Tutor: aplica as regras pedagógicas e coordena os agentes Aluno e Domínio.

Com credencial da API do Claude, a explicação é gerada pelo TutorLLM (RAG
agêntico). Sem credencial, ou se a API falhar, o Tutor entrega os objetos de
ensino do Domínio, como na versão clássica.
"""

import logging

import anthropic
from django.conf import settings

from tutorinteligente import conceitos, experimento, materiais
from tutorinteligente.agentes.aluno import Aluno
from tutorinteligente.agentes.dominio import Dominio
from tutorinteligente.models import Estudante, Estudante_Estado

logger = logging.getLogger(__name__)


class TutorIndisponivel(Exception):
    """Falha de um tutor com IA que não é da API da Anthropic (ex.: o modelo local fora do ar)."""


# Quantas trocas anteriores da conversa o tutor recebe como histórico.
TROCAS_NO_HISTORICO = 6

# Regra pedagógica: escolaridade do aluno -> nível do objeto de ensino.
NIVEL_POR_ESCOLARIDADE = {Estudante.MEDIO: 1, Estudante.SUPERIOR: 2}


class Tutor:
    def __init__(self, aluno=None, dominio=None, tutor_llm=None, classificar=None):
        self.aluno = aluno or Aluno()
        self.dominio = dominio or Dominio()
        self.tutor_llm = tutor_llm
        self.classificar = classificar  # função (pergunta, explicacao) -> Conceito; None = padrão
        self.usou_ia = False
        self.tutor_usado = ""  # claude, local ou classico: quem respondeu de fato
        self.falha_ia = False
        self.erro_ia = None
        self.trechos = []  # modo clássico: páginas dos materiais do aluno
        self.interacao = None  # registro desta pergunta no histórico do aluno
        self.conversa = None  # chat: as trocas anteriores vão ao tutor como histórico
        self.ao_evento = None  # chat: recebe o texto aos poucos (streaming)

    def acao(
        self,
        percepcao,
        usuario,
        pergunta=None,
        objetos_vistos=(),
        interacao=None,
        qi=None,
        conversa=None,
        ao_evento=None,
    ):
        self.conversa, self.ao_evento = conversa, ao_evento
        if percepcao == "estudante_entrou":
            return self.aluno.acao("informar_dados_estudante", usuario)

        if percepcao == "estudante_perguntou":
            return self.responder_pergunta_estudante(pergunta, usuario)

        if percepcao == "estudante_aprendeu":
            extra = {} if qi is None else {"qi": qi}
            return self.aluno.acao("registrar_aprendizado", usuario, interacao=interacao, **extra)

        if percepcao == "estudante_nao_aprendeu":
            # Apresenta outro conteúdo, mais simples, no lugar do que o aluno não entendeu.
            self.aluno.acao("registrar_nao_aprendizado", usuario, interacao=interacao)
            anterior = interacao.explicacao if interacao is not None else ""
            return self.responder_pergunta_estudante(
                pergunta, usuario, excluir=objetos_vistos, nao_entendeu=True, explicacao_anterior=anterior
            )

        raise ValueError(f"Percepção desconhecida: {percepcao}")

    def selecionar_nivel(self, usuario):
        """Escolhe o nível do conteúdo pela escolaridade e pelo estado do aluno."""
        estudante = self.aluno.acao("informar_dados_estudante", usuario)
        if estudante.estado.nome == Estudante_Estado.NAO_APRENDENDO:
            # O aluno não entendeu a última resposta: apresenta um conteúdo mais simples.
            return 1
        return NIVEL_POR_ESCOLARIDADE.get(estudante.escolaridade, 1)

    def responder_pergunta_estudante(self, pergunta, usuario, excluir=(), nao_entendeu=False, explicacao_anterior=""):
        if not pergunta or not pergunta.strip():
            return []
        resposta = self._responder(pergunta, usuario, excluir, nao_entendeu, explicacao_anterior)
        dados = {
            "pergunta": pergunta.strip()[:500],
            "nao_entendeu": nao_entendeu,
            "com_ia": self.usou_ia,
            "tutor": self.tutor_usado,
        }
        if self.usou_ia:
            # A mesma extração que o juiz dos evals usa (fica no corretor, que tem hash aprovado).
            from tutorinteligente.avaliacao import textos_das_fontes

            dados["explicacao"] = resposta.explicacao
            dados["fontes_texto"] = textos_das_fontes(resposta.mensagens)[:30000]
        dados["conceito"] = self._conceito(pergunta, resposta)
        dados["conversa"] = self.conversa
        dados["detalhes"] = self._detalhes(resposta)
        self.interacao = self.aluno.acao("registrar_interacao", usuario, **dados)
        return resposta

    def _detalhes(self, resposta):
        """O necessário para mostrar esta resposta de novo no chat."""
        if self.usou_ia:
            return {
                "modelo": getattr(resposta, "modelo", ""),
                "fontes": [
                    {"numero": f.numero, "titulo": f.titulo, "url": f.url, "eh_material": f.eh_material}
                    for f in resposta.fontes
                ],
                "buscas": [
                    {"rotulo": b.rotulo, "consulta": b.consulta, "resultados": b.resultados} for b in resposta.buscas
                ],
                "materiais_no_contexto": resposta.materiais_no_contexto,
                "recusada": resposta.recusada,
            }
        objetos = [o.id for o in resposta] if isinstance(resposta, (list, tuple)) else []
        return {"objetos": objetos, "trechos": self.trechos}

    def _historico(self):
        if self.conversa is None:
            return []
        anteriores = (
            self.conversa.turnos.filter(com_ia=True).exclude(explicacao="").order_by("-criado_em")[:TROCAS_NO_HISTORICO]
        )
        return [(t.pergunta, t.explicacao) for t in reversed(anteriores) if not t.detalhes.get("recusada")]

    def _conceito(self, pergunta, resposta):
        """Com IA, o classificador identifica o conceito e propõe pré-requisitos; sem IA, o grafo atual."""
        classificar = self.classificar
        if classificar is None and self.usou_ia and settings.STI_CLASSIFICAR:
            from tutorinteligente.classificador import classificar
        if classificar is not None and self.usou_ia and not resposta.recusada:
            try:  # melhor esforço: a resposta já está pronta, não pode virar erro 500
                conceito = classificar(pergunta, resposta.explicacao)
            except Exception as erro:
                logger.warning("Falha ao classificar o conceito: %r", erro)
                conceito = None
            if conceito is not None:
                return conceito
        return conceitos.identificar(pergunta)

    def _responder(self, pergunta, usuario, excluir, nao_entendeu, explicacao_anterior=""):
        nivel = self.selecionar_nivel(usuario)
        estudante = self.aluno.acao("informar_dados_estudante", usuario)
        # No A/B, o grupo do aluno decide o tutor; fora dele, o padrão é o Claude.
        grupo = experimento.grupo_do(estudante) or "claude"
        if self.tutor_llm is not None or settings.STI_LLM_ATIVO:
            try:
                tutor_llm = self.tutor_llm or experimento.criar_tutor(grupo, self.dominio)
                resposta = tutor_llm.responder(
                    estudante,
                    pergunta,
                    nivel,
                    nao_entendeu=nao_entendeu,
                    memoria=conceitos.resumo_da_memoria(estudante),
                    explicacao_anterior=explicacao_anterior,
                    historico=self._historico(),
                    ao_evento=self.ao_evento,
                )
                self.usou_ia = True
                self.tutor_usado = grupo
                return resposta
            except (anthropic.AnthropicError, TutorIndisponivel) as erro:
                # Nunca cai no tutor de outro grupo do A/B: só no modo clássico, e isso fica registrado.
                logger.warning("Tutor com IA (%s) indisponível, usando o modo clássico: %r", grupo, erro)
                self.falha_ia = True
                self.erro_ia = erro
        # Modo clássico: primeiro os materiais do próprio aluno, depois a base e a Wikipedia.
        self.tutor_usado = experimento.CLASSICO
        if not excluir:
            self.trechos = [
                {"rotulo": t.rotulo, "texto": t.texto} for t in materiais.buscar(estudante, pergunta, limite=3)
            ]
        return self.dominio.acao("enviar_objeto_ensino", pergunta, nivel, excluir=excluir)
