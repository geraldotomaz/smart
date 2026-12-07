from unittest import mock

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from tutorinteligente.agentes.aluno import QI_POR_APRENDIZADO, Aluno
from tutorinteligente.agentes.dominio import Dominio, palavras_chave
from tutorinteligente.agentes.tutor import Tutor
from tutorinteligente.models import Estudante, Estudante_Estado, Objeto_Ensino

PAGINA_WIKIPEDIA = {
    "title": "Fotossíntese",
    "fullurl": "https://pt.wikipedia.org/wiki/Fotoss%C3%ADntese",
    "extract": "Fotossíntese é um processo físico-químico.\n\n\n== Etapas ==\nFase clara e fase escura.",
}


def wiki_falsa(*paginas):
    """Simula a Wikipedia: devolve a primeira página cuja URL não foi ignorada."""
    def consultar(consulta, ignorar=()):
        return next((dict(p) for p in paginas if p["fullurl"] not in ignorar), None)
    return consultar


class PalavrasChaveTest(TestCase):
    def test_remove_artigos_preposicoes_e_pontuacao(self):
        self.assertEqual(palavras_chave("O que é a fotossíntese das plantas?"), ["fotossíntese", "plantas"])


class AlunoTest(TestCase):
    def setUp(self):
        self.usuario = User.objects.create_user("ana", password="senha-forte-123", first_name="Ana")

    def test_cadastra_estudante_no_primeiro_acesso(self):
        estudante = Aluno().acao("informar_dados_estudante", self.usuario)
        self.assertEqual(estudante.nome, "Ana")
        self.assertEqual(estudante.estado.nome, Estudante_Estado.NEUTRO)
        self.assertEqual(Estudante.objects.count(), 1)
        Aluno().acao("informar_dados_estudante", self.usuario)
        self.assertEqual(Estudante.objects.count(), 1)

    def test_feedback_atualiza_estado_e_qi(self):
        aluno = Aluno()
        estudante = aluno.acao("registrar_aprendizado", self.usuario)
        self.assertEqual(estudante.qi, QI_POR_APRENDIZADO)
        self.assertEqual(estudante.estado.nome, Estudante_Estado.APRENDENDO)
        estudante = aluno.acao("registrar_nao_aprendizado", self.usuario)
        self.assertEqual(estudante.qi, QI_POR_APRENDIZADO)
        self.assertEqual(estudante.estado.nome, Estudante_Estado.NAO_APRENDENDO)


class DominioTest(TestCase):
    def test_encontra_objeto_na_base_pelo_nivel(self):
        Objeto_Ensino.objects.create(titulo="Fotossíntese", tags="fotossintese plantas luz", nivel=1)
        Objeto_Ensino.objects.create(titulo="Fotossíntese avançada", tags="fotossintese", nivel=2)
        with mock.patch.object(Dominio, "consultar_wikipedia") as wiki:
            resultado = Dominio().acao("enviar_objeto_ensino", "o que é fotossintese?", 1)
        wiki.assert_not_called()
        self.assertEqual([o.titulo for o in resultado], ["Fotossíntese"])

    def test_busca_na_web_e_alimenta_a_base(self):
        with mock.patch.object(Dominio, "consultar_wikipedia", return_value=PAGINA_WIKIPEDIA) as wiki:
            resultado = Dominio().acao("enviar_objeto_ensino", "O que é fotossíntese?", 1)
            self.assertEqual(resultado[0].titulo, "Fotossíntese")
            self.assertEqual(resultado[0].introducao, "Fotossíntese é um processo físico-químico.")
            self.assertIn("Etapas", resultado[0].conteudo)
            # A segunda pergunta é respondida pela base, sem ir à web.
            Dominio().acao("enviar_objeto_ensino", "fotossíntese", 1)
        self.assertEqual(wiki.call_count, 1)
        self.assertEqual(Objeto_Ensino.objects.count(), 1)

    def test_busca_sem_acento_encontra_tag_com_acento(self):
        with mock.patch.object(Dominio, "consultar_wikipedia", return_value=PAGINA_WIKIPEDIA) as wiki:
            Dominio().acao("enviar_objeto_ensino", "O que é fotossíntese?", 1)
            resultado = Dominio().acao("enviar_objeto_ensino", "fotossintese", 1)
        self.assertEqual(wiki.call_count, 1)
        self.assertEqual(resultado[0].titulo, "Fotossíntese")

    def test_tags_cadastradas_no_admin_sao_normalizadas(self):
        objeto = Objeto_Ensino.objects.create(titulo="Átomo", tags="Átomo Elétron", nivel=1)
        self.assertEqual(objeto.tags, "atomo eletron")
        self.assertEqual(Dominio().buscar_na_base("elétron", 1), [objeto])

    def test_exclui_objetos_ja_vistos(self):
        visto = Objeto_Ensino.objects.create(titulo="Fotossíntese", tags="fotossintese", nivel=1,
                                             fonte=PAGINA_WIKIPEDIA["fullurl"])
        outra = dict(PAGINA_WIKIPEDIA, title="Clorofila", fullurl="https://pt.wikipedia.org/wiki/Clorofila")
        with mock.patch.object(Dominio, "consultar_wikipedia", side_effect=wiki_falsa(PAGINA_WIKIPEDIA, outra)):
            resultado = Dominio().acao("enviar_objeto_ensino", "fotossíntese", 1, excluir=[visto.id])
        self.assertEqual(resultado[0].titulo, "Clorofila")

    def test_falha_na_web_retorna_lista_vazia(self):
        with mock.patch.object(Dominio, "consultar_wikipedia", return_value=None):
            self.assertEqual(Dominio().acao("enviar_objeto_ensino", "assunto inexistente", 1), [])


class TutorTest(TestCase):
    def setUp(self):
        self.usuario = User.objects.create_user("bia", password="senha-forte-123")
        estudante = Aluno().acao("informar_dados_estudante", self.usuario)
        estudante.escolaridade = Estudante.SUPERIOR
        estudante.save()
        self.dominio = mock.Mock()
        self.tutor = Tutor(dominio=self.dominio)

    def test_regra_pedagogica_escolaridade_define_nivel(self):
        self.tutor.acao("estudante_perguntou", self.usuario, "derivadas")
        self.dominio.acao.assert_called_with("enviar_objeto_ensino", "derivadas", 2, excluir=())

    def test_nao_aprendeu_simplifica_e_troca_conteudo(self):
        self.tutor.acao("estudante_nao_aprendeu", self.usuario, "derivadas", objetos_vistos=[7])
        self.dominio.acao.assert_called_with("enviar_objeto_ensino", "derivadas", 1, excluir=[7])


class ViewsTest(TestCase):
    def test_ambiente_exige_login(self):
        resposta = self.client.get(reverse("ambiente"))
        self.assertRedirects(resposta, f"{reverse('entrar')}?next=/")

    def test_paginas_publicas(self):
        for nome in ("entrar", "cadastro", "como_funciona", "sobre"):
            self.assertEqual(self.client.get(reverse(nome)).status_code, 200, nome)

    def test_cadastro_pergunta_e_feedback(self):
        resposta = self.client.post(
            reverse("cadastro"),
            {
                "username": "caio",
                "first_name": "Caio",
                "escolaridade": Estudante.MEDIO,
                "password1": "uma-senha-bem-forte-42",
                "password2": "uma-senha-bem-forte-42",
            },
        )
        self.assertRedirects(resposta, reverse("ambiente"))

        with mock.patch.object(Dominio, "consultar_wikipedia", return_value=PAGINA_WIKIPEDIA):
            resposta = self.client.post(reverse("ambiente"), {"pergunta": "fotossíntese"})
        self.assertContains(resposta, "Fotossíntese é um processo físico-químico.")
        self.assertContains(resposta, "Aprendi")

        resposta = self.client.post(reverse("aprendi"), follow=True)
        self.assertContains(resposta, f"Você ganhou {QI_POR_APRENDIZADO} pontos de QI")
        self.assertEqual(Estudante.objects.get(usuario__username="caio").qi, QI_POR_APRENDIZADO)

    def test_nao_aprendi_mostra_outro_conteudo_para_ensino_medio(self):
        User.objects.create_user("eva", password="senha-forte-123")
        self.client.login(username="eva", password="senha-forte-123")
        outra = dict(PAGINA_WIKIPEDIA, title="Clorofila", extract="Clorofila é um pigmento.",
                     fullurl="https://pt.wikipedia.org/wiki/Clorofila")
        with mock.patch.object(Dominio, "consultar_wikipedia", side_effect=wiki_falsa(PAGINA_WIKIPEDIA, outra)):
            resposta = self.client.post(reverse("ambiente"), {"pergunta": "fotossíntese"})
            visto = resposta.context["resposta"][0]
            self.assertEqual(visto.titulo, "Fotossíntese")
            resposta = self.client.post(
                reverse("nao_aprendi"), {"pergunta": "fotossíntese", "objeto_visto": [visto.id]}
            )
        self.assertContains(resposta, "Clorofila é um pigmento.")
        self.assertNotContains(resposta, "processo físico-químico")
        self.assertContains(resposta, "Vamos tentar outra explicação")

    def test_conteudo_da_web_e_escapado(self):
        User.objects.create_user("davi", password="senha-forte-123")
        self.client.login(username="davi", password="senha-forte-123")
        pagina = dict(PAGINA_WIKIPEDIA, extract="<script>alert(1)</script>")
        with mock.patch.object(Dominio, "consultar_wikipedia", return_value=pagina):
            resposta = self.client.post(reverse("ambiente"), {"pergunta": "teste"})
        self.assertNotContains(resposta, "<script>alert(1)</script>")
