"""Settings for smart, the Intelligent Tutoring System."""

import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_env(path):
    """Reads variables from a local .env file (KEY=value). Variables already set take precedence."""
    if not path.is_file():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.removeprefix("export ").split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


_load_env(BASE_DIR / ".env")

# In production set DJANGO_SECRET_KEY, DJANGO_DEBUG=0 and DJANGO_ALLOWED_HOSTS.
DEVELOPMENT_KEY = "dev-insecure-change-in-production"
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", DEVELOPMENT_KEY)
DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"
ALLOWED_HOSTS = [h for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",") if h]

if not DEBUG and SECRET_KEY == DEVELOPMENT_KEY:
    from django.core.exceptions import ImproperlyConfigured

    raise ImproperlyConfigured("With DJANGO_DEBUG=0, set DJANGO_SECRET_KEY (a long random key).")

# Behind HTTPS (reverse proxy): DJANGO_HTTPS=1 and DJANGO_CSRF_TRUSTED_ORIGINS=https://your.domain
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
    "tutor",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",  # serves static files in production
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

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

WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": os.environ.get("SMART_DB", BASE_DIR / "db.sqlite3"),
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = os.environ.get("SMART_TIME_ZONE", "America/Sao_Paulo")
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "home"
LOGOUT_REDIRECT_URL = "login"

# Domain agent: the external source queried when the knowledge base has no answer.
# Wikipedia asks for a User-Agent that identifies the client.
SMART_WIKIPEDIA_API = os.environ.get("SMART_WIKIPEDIA_API", "https://pt.wikipedia.org/w/api.php")
SMART_USER_AGENT = os.environ.get("SMART_USER_AGENT", "smart/2.0 (open source educational project)")
SMART_TIMEOUT = 10


# AI tutor (Claude). Enabled when there is an API credential: the ANTHROPIC_API_KEY or
# ANTHROPIC_AUTH_TOKEN variable, or a login done with `ant auth login`.
# SMART_LLM=0 forces classic mode; SMART_LLM=1 forces AI mode.
def _llm_enabled():
    choice = os.environ.get("SMART_LLM")
    if choice in ("0", "1"):
        return choice == "1"
    if "test" in sys.argv:  # tests never call the real API
        return False
    return bool(
        os.environ.get("ANTHROPIC_API_KEY")
        or os.environ.get("ANTHROPIC_AUTH_TOKEN")
        or (Path.home() / ".config" / "anthropic").is_dir()
    )


SMART_LLM_ENABLED = _llm_enabled()
SMART_LLM_MODEL = os.environ.get("SMART_LLM_MODEL", "claude-opus-5-5")
SMART_LLM_EFFORT = os.environ.get("SMART_LLM_EFFORT", "medium")
SMART_LLM_MAX_ITERATIONS = 4
SMART_LLM_TIMEOUT = 120

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "loggers": {"tutor": {"handlers": ["console"], "level": "INFO"}},
}

# "My materials": limits for the files a student uploads.
SMART_MATERIALS_MAX_FILES = 10
SMART_MATERIAL_MAX_BYTES = 10 * 1024 * 1024
SMART_MATERIAL_MAX_PAGES = 300
SMART_MATERIAL_MAX_CHARS = 400_000
# Up to this many characters in total, the materials go whole to the model (long context);
# above it, the tutor searches the relevant pages with a tool.
SMART_MATERIALS_IN_CONTEXT = 60_000

# Phase 3: hybrid search in the materials (BM25 + local embeddings + context).
TESTING = "test" in sys.argv
# Embeddings run on the computer (fastembed, optional: requirements-search.txt).
# Without fastembed, or with SMART_SEMANTIC_SEARCH=0, search uses BM25 only.
SMART_SEMANTIC_SEARCH = not TESTING and os.environ.get("SMART_SEMANTIC_SEARCH") != "0"
SMART_EMBEDDINGS_MODEL = os.environ.get(
    "SMART_EMBEDDINGS_MODEL", "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
)
SMART_EMBEDDINGS_CACHE = Path(os.environ.get("SMART_EMBEDDINGS_CACHE", BASE_DIR / ".cache" / "fastembed"))
SMART_MIN_SIMILARITY = 0.35  # below this, a chunk doesn't come in through semantic search
# Contextual Retrieval: on upload, Claude Haiku writes a sentence that places each chunk
# within the document. Only with AI enabled; SMART_CONTEXTUALIZE=0 turns it off.
SMART_CONTEXTUALIZE = SMART_LLM_ENABLED and not TESTING and os.environ.get("SMART_CONTEXTUALIZE") != "0"
SMART_CONTEXT_MODEL = "claude-haiku-5-5"
SMART_CONTEXT_WINDOW = 120_000  # document characters per call (stays under 100k tokens)
SMART_CONTEXT_MAX_CHUNKS = 600
SMART_CONTEXT_PARALLEL = 6

# Phase 4: quiz after "I learned it" (multiple-choice questions).
SMART_QUIZ_MODEL = os.environ.get("SMART_QUIZ_MODEL", "claude-sonnet-5-5")
SMART_QUIZ_QUESTIONS = 3
SMART_IQ_PER_CORRECT = 5
# After each AI answer, Claude Haiku identifies the concept and its prerequisites
# (feeds the graph and the student's memory). SMART_CLASSIFY=0 turns it off.
SMART_CLASSIFY = SMART_LLM_ENABLED and not TESTING and os.environ.get("SMART_CLASSIFY") != "0"
SMART_CLASSIFIER_MODEL = "claude-haiku-5-5"

# A/B experiment between tutors (tutor/experiment.py). Only students who accept the consent
# form take part. SMART_AB_CONTACT: who runs the study, and how to reach them (shown on the form).
SMART_AB_ENABLED = os.environ.get("SMART_AB_ENABLED") == "1"
SMART_AB_GROUPS = [g.strip() for g in os.environ.get("SMART_AB_GROUPS", "claude,local").split(",") if g.strip()]
SMART_AB_CONTACT = os.environ.get("SMART_AB_CONTACT", "")
