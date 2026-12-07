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
            return self.registrar_feedback(usuario, aprendeu=True)

        if percepcao == "registrar_nao_aprendizado":
            return self.registrar_feedback(usuario, aprendeu=False)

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

    def registrar_feedback(self, usuario, aprendeu):
        estudante = self.procurar_dados_estudante(usuario)
        nome_estado = Estudante_Estado.APRENDENDO if aprendeu else Estudante_Estado.NAO_APRENDENDO
        estudante.estado, _ = Estudante_Estado.objects.get_or_create(nome=nome_estado)
        if aprendeu:
            estudante.qi += QI_POR_APRENDIZADO
        estudante.save()
        return estudante
