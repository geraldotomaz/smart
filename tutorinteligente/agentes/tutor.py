"""Agente Tutor: aplica as regras pedagógicas e coordena os agentes Aluno e Domínio."""

from tutorinteligente.agentes.aluno import Aluno
from tutorinteligente.agentes.dominio import Dominio
from tutorinteligente.models import Estudante, Estudante_Estado

# Regra pedagógica: escolaridade do aluno -> nível do objeto de ensino.
NIVEL_POR_ESCOLARIDADE = {Estudante.MEDIO: 1, Estudante.SUPERIOR: 2}


class Tutor:
    def __init__(self, aluno=None, dominio=None):
        self.aluno = aluno or Aluno()
        self.dominio = dominio or Dominio()

    def acao(self, percepcao, usuario, pergunta=None, objetos_vistos=()):
        if percepcao == "estudante_entrou":
            return self.aluno.acao("informar_dados_estudante", usuario)

        if percepcao == "estudante_perguntou":
            return self.responder_pergunta_estudante(pergunta, usuario)

        if percepcao == "estudante_aprendeu":
            return self.aluno.acao("registrar_aprendizado", usuario)

        if percepcao == "estudante_nao_aprendeu":
            # Apresenta outro conteúdo, mais simples, no lugar do que o aluno não entendeu.
            self.aluno.acao("registrar_nao_aprendizado", usuario)
            return self.responder_pergunta_estudante(pergunta, usuario, excluir=objetos_vistos)

        raise ValueError(f"Percepção desconhecida: {percepcao}")

    def selecionar_nivel(self, usuario):
        """Escolhe o nível do conteúdo pela escolaridade e pelo estado do aluno."""
        estudante = self.aluno.acao("informar_dados_estudante", usuario)
        if estudante.estado.nome == Estudante_Estado.NAO_APRENDENDO:
            # O aluno não entendeu a última resposta: apresenta um conteúdo mais simples.
            return 1
        return NIVEL_POR_ESCOLARIDADE.get(estudante.escolaridade, 1)

    def responder_pergunta_estudante(self, pergunta, usuario, excluir=()):
        if not pergunta or not pergunta.strip():
            return []
        nivel = self.selecionar_nivel(usuario)
        return self.dominio.acao("enviar_objeto_ensino", pergunta, nivel, excluir=excluir)
