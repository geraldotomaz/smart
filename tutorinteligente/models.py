import unicodedata

from django.conf import settings
from django.db import models


def normalizar(texto):
    """Minúsculas e sem acentos, para comparar palavras-chave."""
    texto = unicodedata.normalize("NFKD", texto.lower())
    return "".join(c for c in texto if not unicodedata.combining(c))


class Estudante_Estado(models.Model):
    """Estado de aprendizagem do aluno: Neutro, Aprendendo ou Nao_Aprendendo."""

    NEUTRO = "Neutro"
    APRENDENDO = "Aprendendo"
    NAO_APRENDENDO = "Nao_Aprendendo"

    nome = models.CharField(max_length=20, unique=True, verbose_name="Nome")
    descricao = models.TextField(blank=True, verbose_name="Descrição")

    class Meta:
        db_table = "sti_estudante_estado"
        verbose_name = "Estado do estudante"
        verbose_name_plural = "Estados do estudante"
        ordering = ["nome"]

    def __str__(self):
        return self.nome


class Estudante(models.Model):
    """Modelo do aluno (Módulo Aluno). Em 2013 era ligado ao id do Facebook."""

    MEDIO = "Medio"
    SUPERIOR = "Superior"
    ESCOLARIDADES = [(MEDIO, "Ensino médio"), (SUPERIOR, "Ensino superior")]

    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="estudante"
    )
    nome = models.CharField(max_length=150, verbose_name="Nome")
    escolaridade = models.CharField(
        max_length=100, choices=ESCOLARIDADES, default=MEDIO, verbose_name="Escolaridade"
    )
    qi = models.IntegerField(default=0, verbose_name="QI")
    estado = models.ForeignKey(
        Estudante_Estado,
        on_delete=models.PROTECT,
        db_column="fk_id_estudante_estado",
        verbose_name="Estado do estudante",
    )

    class Meta:
        db_table = "sti_estudante"
        verbose_name = "Estudante"
        verbose_name_plural = "Estudantes"
        ordering = ["nome"]

    def __str__(self):
        return self.nome


class Objeto_Ensino(models.Model):
    """Conteúdo da base de conhecimento (Módulo Domínio).

    nivel 1 = ensino médio, nivel 2 = ensino superior.
    """

    titulo = models.CharField(max_length=255, verbose_name="Título")
    introducao = models.TextField(blank=True, verbose_name="Introdução")
    conteudo = models.TextField(blank=True, verbose_name="Conteúdo")
    tags = models.TextField(blank=True, verbose_name="Tags")
    nivel = models.PositiveSmallIntegerField(default=1, verbose_name="Nível")
    fonte = models.URLField(max_length=500, blank=True, verbose_name="Fonte")

    class Meta:
        db_table = "bdc_objeto_de_ensino"
        verbose_name = "Objeto de ensino"
        verbose_name_plural = "Objetos de ensino"
        ordering = ["titulo"]

    def __str__(self):
        return self.titulo

    def save(self, *args, **kwargs):
        self.tags = normalizar(self.tags)
        super().save(*args, **kwargs)
