"""Configurações do projeto Sistema Tutor Inteligente (STI)."""

import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _carregar_env(arquivo):
    """Lê variáveis de um .env local (KEY=valor). Variáveis já definidas têm prioridade."""
    if not arquivo.is_file():
        return
    for linha in arquivo.read_text().splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#") or "=" not in linha:
            continue
        chave, valor = linha.removeprefix("export ").split("=", 1)
        os.environ.setdefault(chave.strip(), valor.strip().strip("\"'"))


_carregar_env(BASE_DIR / ".env")

# Em produção defina DJANGO_SECRET_KEY, DJANGO_DEBUG=0 e DJANGO_ALLOWED_HOSTS.
CHAVE_DE_DESENVOLVIMENTO = "dev-inseguro-troque-em-producao"
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", CHAVE_DE_DESENVOLVIMENTO)
DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"
ALLOWED_HOSTS = [h for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",") if h]
if not DEBUG and SECRET_KEY == CHAVE_DE_DESENVOLVIMENTO:
    from django.core.exceptions import ImproperlyConfigured

    raise ImproperlyConfigured("Com DJANGO_DEBUG=0, defina DJANGO_SECRET_KEY (uma chave longa e aleatória).")

# Atrás de HTTPS (proxy reverso): DJANGO_HTTPS=1 e DJANGO_CSRF_TRUSTED_ORIGINS=https://seu.dominio
if os.environ.get("DJANGO_HTTPS") == "1":
    SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = True
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
CSRF_TRUSTED_ORIGINS = [o for o in os.environ.get("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",") if o]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "tutorinteligente",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",  # serve os arquivos estáticos em produção
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "sti.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "sti.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": os.environ.get("STI_BANCO", BASE_DIR / "db.sqlite3"),
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "pt-br"
TIME_ZONE = "America/Sao_Paulo"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LOGIN_URL = "entrar"
LOGIN_REDIRECT_URL = "ambiente"
LOGOUT_REDIRECT_URL = "entrar"

# Agente Domínio: fonte externa consultada quando a base de conhecimento
# não tem resposta. A Wikipedia pede um User-Agent que identifique o cliente.
STI_WIKIPEDIA_API = os.environ.get("STI_WIKIPEDIA_API", "https://pt.wikipedia.org/w/api.php")
STI_USER_AGENT = os.environ.get("STI_USER_AGENT", "TutorInteligente/2.0 (projeto educacional open source)")
STI_TIMEOUT = 10


# Tutor com IA (Claude). Fica ativo quando há credencial da API: a variável
# ANTHROPIC_API_KEY, ANTHROPIC_AUTH_TOKEN ou um login feito com `ant auth login`.
# STI_LLM=0 força o modo clássico; STI_LLM=1 força o modo com IA.
def _llm_ativo():
    escolha = os.environ.get("STI_LLM")
    if escolha in ("0", "1"):
        return escolha == "1"
    if "test" in sys.argv:  # os testes nunca chamam a API de verdade
        return False
    return bool(
        os.environ.get("ANTHROPIC_API_KEY")
        or os.environ.get("ANTHROPIC_AUTH_TOKEN")
        or (Path.home() / ".config" / "anthropic").is_dir()
    )


STI_LLM_ATIVO = _llm_ativo()
STI_LLM_MODELO = os.environ.get("STI_LLM_MODELO", "claude-opus-5-5")
STI_LLM_ESFORCO = os.environ.get("STI_LLM_ESFORCO", "medium")
STI_LLM_MAX_ITERACOES = 4
STI_LLM_TIMEOUT = 120

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "loggers": {"tutorinteligente": {"handlers": ["console"], "level": "INFO"}},
}

# "Meus materiais": limites dos arquivos enviados pelo aluno.
STI_MATERIAIS_MAX_ARQUIVOS = 10
STI_MATERIAL_MAX_BYTES = 10 * 1024 * 1024
STI_MATERIAL_MAX_PAGINAS = 300
STI_MATERIAL_MAX_CARACTERES = 400_000
# Até este total de caracteres, os materiais vão inteiros para o modelo (contexto
# longo); acima, o tutor busca as páginas relevantes com uma ferramenta.
STI_MATERIAIS_CONTEXTO = 60_000

# Fase 3: busca híbrida nos materiais (BM25 + embeddings locais + contexto).
TESTANDO = "test" in sys.argv
# Embeddings rodam no computador (fastembed, opcional: requirements-busca.txt).
# Sem fastembed, ou com STI_BUSCA_SEMANTICA=0, a busca usa só o BM25.
STI_BUSCA_SEMANTICA = not TESTANDO and os.environ.get("STI_BUSCA_SEMANTICA") != "0"
STI_EMBEDDINGS_MODELO = os.environ.get(
    "STI_EMBEDDINGS_MODELO", "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
)
STI_EMBEDDINGS_CACHE = Path(os.environ.get("STI_EMBEDDINGS_CACHE", BASE_DIR / ".cache" / "fastembed"))
STI_SIMILARIDADE_MINIMA = 0.35  # abaixo disso, o trecho não entra pela busca semântica
# Contextual Retrieval: no envio, o Claude Haiku escreve uma frase que situa cada
# trecho no documento. Só com a IA ativa; STI_CONTEXTUALIZAR=0 desliga.
STI_CONTEXTUALIZAR = STI_LLM_ATIVO and not TESTANDO and os.environ.get("STI_CONTEXTUALIZAR") != "0"
STI_CONTEXTO_MODELO = "claude-haiku-5-5"
STI_CONTEXTO_JANELA = 120_000  # caracteres de documento por chamada (fica abaixo de 100 mil tokens)
STI_CONTEXTO_MAX_TRECHOS = 600
STI_CONTEXTO_PARALELO = 6

# Fase 4: avaliação depois do "Aprendi" (perguntas de múltipla escolha).
STI_QUIZ_MODELO = os.environ.get("STI_QUIZ_MODELO", "claude-sonnet-5-5")
STI_QUIZ_PERGUNTAS = 3
STI_QI_POR_ACERTO = 5
# Depois de cada resposta com IA, o Claude Haiku identifica o conceito e seus
# pré-requisitos (alimenta o grafo e a memória do aluno). STI_CLASSIFICAR=0 desliga.
STI_CLASSIFICAR = STI_LLM_ATIVO and not TESTANDO and os.environ.get("STI_CLASSIFICAR") != "0"
STI_CLASSIFICADOR_MODELO = "claude-haiku-5-5"

# Experimento A/B entre tutores (tutorinteligente/experimento.py). Só quem
# aceita o termo participa. STI_AB_RESPONSAVEL: quem conduz a pesquisa e o
# contato (aparece no termo).
STI_AB_ATIVO = os.environ.get("STI_AB_ATIVO") == "1"
STI_AB_GRUPOS = [g.strip() for g in os.environ.get("STI_AB_GRUPOS", "claude,local").split(",") if g.strip()]
STI_AB_RESPONSAVEL = os.environ.get("STI_AB_RESPONSAVEL", "")
