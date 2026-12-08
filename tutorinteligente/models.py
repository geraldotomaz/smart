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

    usuario = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="estudante")
    nome = models.CharField(max_length=150, verbose_name="Nome")
    escolaridade = models.CharField(max_length=100, choices=ESCOLARIDADES, default=MEDIO, verbose_name="Escolaridade")
    qi = models.IntegerField(default=0, verbose_name="QI")
    estado = models.ForeignKey(
        Estudante_Estado,
        on_delete=models.PROTECT,
        db_column="fk_id_estudante_estado",
        verbose_name="Estado do estudante",
    )

    # Experimento A/B (tutorinteligente/experimento.py).
    NAO_RESPONDEU, ACEITOU, RECUSOU = "", "sim", "nao"
    CONSENTIMENTOS = [(NAO_RESPONDEU, "Não respondeu"), (ACEITOU, "Aceitou"), (RECUSOU, "Recusou ou saiu")]
    pesquisa_consentimento = models.CharField(
        max_length=3, choices=CONSENTIMENTOS, blank=True, default=NAO_RESPONDEU, verbose_name="Pesquisa"
    )
    pesquisa_treino = models.BooleanField(default=False, verbose_name="Permite usar para treino")
    pesquisa_respondida_em = models.DateTimeField(null=True, blank=True)
    # Código pseudônimo: liga o relatório aos testes do professor sem usar o nome.
    pesquisa_codigo = models.CharField(max_length=6, unique=True, null=True, blank=True, editable=False)
    grupo_experimento = models.CharField(max_length=20, blank=True, editable=False)
    grupo_atribuido_em = models.DateTimeField(null=True, blank=True, editable=False)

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


class Material(models.Model):
    """Arquivo enviado pelo aluno ("Meus materiais"). Só o texto é guardado, não o arquivo."""

    PDF, TXT, MD = "pdf", "txt", "md"
    TIPOS = [(PDF, "PDF"), (TXT, "Texto"), (MD, "Markdown")]

    estudante = models.ForeignKey(Estudante, on_delete=models.CASCADE, related_name="materiais")
    nome_arquivo = models.CharField(max_length=255, verbose_name="Arquivo")
    tipo = models.CharField(max_length=3, choices=TIPOS, verbose_name="Tipo")
    caracteres = models.PositiveIntegerField(default=0, verbose_name="Caracteres")
    criado_em = models.DateTimeField(auto_now_add=True, verbose_name="Enviado em")

    class Meta:
        db_table = "sti_material"
        verbose_name = "Material do aluno"
        verbose_name_plural = "Materiais do aluno"
        ordering = ["-criado_em"]

    def __str__(self):
        return self.nome_arquivo

    @property
    def unidade(self):
        """PDF tem páginas; texto é dividido em trechos."""
        return "p." if self.tipo == self.PDF else "trecho"


class PaginaMaterial(models.Model):
    """Uma página (PDF) ou trecho (texto) de um material, para busca e citação."""

    material = models.ForeignKey(Material, on_delete=models.CASCADE, related_name="paginas")
    numero = models.PositiveIntegerField()
    texto = models.TextField()
    texto_normalizado = models.TextField(editable=False)

    class Meta:
        db_table = "sti_material_pagina"
        ordering = ["material", "numero"]

    def __str__(self):
        return self.rotulo

    def save(self, *args, **kwargs):
        # Busca sem acento: "fotossintese" encontra "fotossíntese".
        self.texto_normalizado = normalizar(self.texto)
        super().save(*args, **kwargs)

    @property
    def rotulo(self):
        return f"{self.material.nome_arquivo}, {self.material.unidade} {self.numero}"

    @property
    def fonte(self):
        return f"material:{self.material_id}#{self.numero}"


class TrechoMaterial(models.Model):
    """Pedaço de uma página (cerca de 1000 caracteres): a unidade da busca.

    `contexto` é a frase que situa o trecho no documento (Contextual Retrieval);
    `tokens` guarda as palavras de contexto + texto já normalizadas, para o BM25.
    """

    pagina = models.ForeignKey(PaginaMaterial, on_delete=models.CASCADE, related_name="trechos")
    ordem = models.PositiveIntegerField()
    texto = models.TextField()
    contexto = models.TextField(blank=True)
    tokens = models.TextField(blank=True, editable=False)
    embedding = models.BinaryField(null=True, editable=False)
    modelo_embedding = models.CharField(max_length=200, blank=True, editable=False)

    class Meta:
        db_table = "sti_material_trecho"
        ordering = ["pagina", "ordem"]

    def __str__(self):
        return f"{self.pagina.rotulo} #{self.ordem}"

    def save(self, *args, **kwargs):
        from tutorinteligente.busca import tokenizar

        self.tokens = " ".join(tokenizar(self.texto_indexado))
        super().save(*args, **kwargs)

    @property
    def rotulo(self):
        return self.pagina.rotulo

    @property
    def texto_indexado(self):
        return f"{self.contexto}\n\n{self.texto}" if self.contexto else self.texto


class Conceito(models.Model):
    """Nó do grafo de pré-requisitos ("limite" vem antes de "derivada").

    O grafo é compartilhado por todos os alunos. Professores editam no admin;
    a IA também propõe conceitos e pré-requisitos (origem "ia").
    """

    nome = models.CharField(max_length=60, verbose_name="Nome")
    chave = models.CharField(max_length=60, unique=True, editable=False)  # nome sem acento, para comparar
    prerequisitos = models.ManyToManyField(
        "self",
        through="PreRequisito",
        through_fields=("conceito", "requisito"),
        symmetrical=False,
        related_name="dependentes",
        blank=True,
        verbose_name="Pré-requisitos",
    )

    class Meta:
        db_table = "sti_conceito"
        ordering = ["nome"]

    def __str__(self):
        return self.nome

    def save(self, *args, **kwargs):
        self.chave = normalizar(self.nome)
        super().save(*args, **kwargs)


class PreRequisito(models.Model):
    ORIGENS = [("professor", "Professor"), ("ia", "IA")]

    conceito = models.ForeignKey(Conceito, on_delete=models.CASCADE, related_name="arestas_requisito")
    requisito = models.ForeignKey(Conceito, on_delete=models.CASCADE, related_name="arestas_dependente")
    origem = models.CharField(max_length=10, choices=ORIGENS, default="professor")

    class Meta:
        db_table = "sti_prerequisito"
        unique_together = [("conceito", "requisito")]
        verbose_name = "Pré-requisito"

    def __str__(self):
        return f"{self.requisito} -> {self.conceito}"


class Conversa(models.Model):
    """Sequência de perguntas no chat; o tutor recebe as últimas trocas como histórico."""

    estudante = models.ForeignKey(Estudante, on_delete=models.CASCADE, related_name="conversas")
    criada_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "sti_conversa"
        ordering = ["-criada_em"]

    def __str__(self):
        return f"Conversa {self.id} de {self.estudante}"


class Interacao(models.Model):
    """Histórico: cada pergunta do aluno, a resposta e o que ele achou dela."""

    APRENDI, NAO_APRENDI = "aprendi", "nao_aprendi"
    RESULTADOS = [(APRENDI, "Aprendi"), (NAO_APRENDI, "Não aprendi")]

    estudante = models.ForeignKey(Estudante, on_delete=models.CASCADE, related_name="interacoes")
    pergunta = models.CharField(max_length=500)
    com_ia = models.BooleanField(default=False)  # um modelo de linguagem (Claude ou local) respondeu
    tutor = models.CharField(max_length=20, blank=True)  # quem respondeu: claude, local ou classico
    nao_entendeu = models.BooleanField(default=False)
    explicacao = models.TextField(blank=True)
    fontes_texto = models.TextField(blank=True)  # textos usados pelo tutor, para gerar a avaliação
    conceito = models.ForeignKey(Conceito, null=True, blank=True, on_delete=models.SET_NULL)
    resultado = models.CharField(max_length=12, choices=RESULTADOS, blank=True)
    conversa = models.ForeignKey(Conversa, null=True, blank=True, on_delete=models.CASCADE, related_name="turnos")
    # Para mostrar a resposta de novo no chat: fontes, buscas, objetos do modo clássico...
    detalhes = models.JSONField(default=dict, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "sti_interacao"
        ordering = ["-criado_em"]

    def __str__(self):
        return self.pergunta


class ConhecimentoAluno(models.Model):
    """Memória do aluno sobre um conceito: o que ele domina e onde tem dificuldade."""

    estudante = models.ForeignKey(Estudante, on_delete=models.CASCADE, related_name="conhecimentos")
    conceito = models.ForeignKey(Conceito, on_delete=models.CASCADE)
    aprendi = models.PositiveIntegerField(default=0)
    nao_aprendi = models.PositiveIntegerField(default=0)
    acertos = models.PositiveIntegerField(default=0)
    questoes = models.PositiveIntegerField(default=0)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "sti_conhecimento_aluno"
        unique_together = [("estudante", "conceito")]
        ordering = ["-atualizado_em"]

    def __str__(self):
        return f"{self.estudante}: {self.conceito} ({self.situacao})"

    @property
    def situacao(self):
        """'domina', 'dificuldade' ou 'estudando'."""
        if self.questoes:
            taxa = self.acertos / self.questoes
            if taxa >= 0.7:
                return "domina"
            if taxa < 0.5:
                return "dificuldade"
            return "estudando"
        if self.nao_aprendi > self.aprendi:
            return "dificuldade"
        return "estudando"


class Avaliacao(models.Model):
    """Perguntas de múltipla escolha geradas depois do 'Aprendi'. As respostas certas ficam só aqui."""

    interacao = models.OneToOneField(Interacao, on_delete=models.CASCADE, related_name="avaliacao")
    perguntas = models.JSONField()
    # "explicacao" (padrão) ou "fontes" (experimento A/B: independe do texto do tutor).
    gerada_de = models.CharField(max_length=10, default="explicacao")
    respostas = models.JSONField(null=True, blank=True)
    acertos = models.PositiveIntegerField(default=0)
    qi_ganho = models.IntegerField(default=0)
    criada_em = models.DateTimeField(auto_now_add=True)
    respondida_em = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "sti_avaliacao"

    def __str__(self):
        return f"Avaliação de {self.interacao}"
