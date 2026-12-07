"""Agente Aluno: guarda e informa as características e o desempenho do aluno."""

from tutorinteligente.models import Estudante, Estudante_Estado, Interacao

QI_POR_APRENDIZADO = 10


class Aluno:
    def acao(self, percepcao, usuario, **dados):
        if percepcao == "informar_nivel_estudante":
            return self.procurar_dados_estudante(usuario).escolaridade

        if percepcao == "informar_estado_estudante":
            return self.procurar_dados_estudante(usuario).estado.nome

        if percepcao == "informar_dados_estudante":
            return self.procurar_dados_estudante(usuario)

        if percepcao == "registrar_aprendizado":
            return self.registrar_feedback(usuario, aprendeu=True, **dados)

        if percepcao == "registrar_nao_aprendizado":
            return self.registrar_feedback(usuario, aprendeu=False, **dados)

        if percepcao == "registrar_avaliacao":
            return self.registrar_avaliacao(usuario, **dados)

        if percepcao == "registrar_interacao":
            return Interacao.objects.create(estudante=self.procurar_dados_estudante(usuario), **dados)

        raise ValueError(f"Percepção desconhecida: {percepcao}")

    def procurar_dados_estudante(self, usuario):
        """Busca o modelo do aluno; cadastra um novo se ainda não existir."""
        estudante = Estudante.objects.select_related("estado").filter(usuario=usuario).first()
        if estudante is None:
            estado, _ = Estudante_Estado.objects.get_or_create(nome=Estudante_Estado.NEUTRO)
            estudante = Estudante.objects.create(
                usuario=usuario,
                nome=usuario.get_full_name() or usuario.get_username(),
                escolaridade=Estudante.MEDIO,
                qi=0,
                estado=estado,
            )
        return estudante

    def registrar_avaliacao(self, usuario, interacao, acertos, questoes, qi):
        """QI pelos acertos e memória do conceito pela nota."""
        from tutorinteligente import conceitos

        estudante = self.procurar_dados_estudante(usuario)
        estudante.qi += qi
        estudante.save(update_fields=["qi"])
        conceitos.atualizar(estudante, interacao.conceito, acertos=acertos, questoes=questoes)
        return estudante

    def registrar_feedback(self, usuario, aprendeu, interacao=None, qi=QI_POR_APRENDIZADO):
        """Atualiza estado, QI e, se a pergunta tem conceito, a memória do aluno sobre ele."""
        from tutorinteligente import conceitos

        estudante = self.procurar_dados_estudante(usuario)
        nome_estado = Estudante_Estado.APRENDENDO if aprendeu else Estudante_Estado.NAO_APRENDENDO
        estudante.estado, _ = Estudante_Estado.objects.get_or_create(nome=nome_estado)
        if aprendeu:
            estudante.qi += qi
        estudante.save()
        if interacao is not None:
            interacao.resultado = Interacao.APRENDI if aprendeu else Interacao.NAO_APRENDI
            interacao.save(update_fields=["resultado"])
            conceitos.atualizar(estudante, interacao.conceito, aprendi=int(aprendeu), nao_aprendi=int(not aprendeu))
        return estudante
