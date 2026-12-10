# smart: an Intelligent Tutoring System

An agent-based tutor. The student asks a question about any subject and the
system picks content that fits their profile. If the knowledge base doesn't
have the answer yet, it searches the web, stores the result and learns from
the student's feedback ("I learned it" / "I didn't learn it").

This was the capstone project (TCC) of the **Information Systems program at
Universidade Estácio de Sá**, in Rio de Janeiro, in 2013. Thirteen years later
the code was opened and updated to run on current Python and Django, with an
optional AI tutor.

Related projects: [llm-learning](https://github.com/geraldotomaz/llm-learning),
an open model fine-tuned to be smart's local tutor, and
[creator-voice](https://github.com/geraldotomaz/creator-voice).

> The app's interface and the code are in Portuguese (Brazil); the tutor
> answers in the student's language.

## Architecture

The project follows the classic ITS architecture, with four modules
implemented as agents that communicate through perceptions
(`tutor.acao("estudante_perguntou", ...)`):

![Project architecture](docs/img/arquitetura-projeto.png)

| Agent | File | Role |
| --- | --- | --- |
| **Interface** | `tutorinteligente/views.py` and `templates/` | Receives the student's question and feedback and shows the answer. |
| **Tutor** | `tutorinteligente/agentes/tutor.py` | Applies the pedagogical rules: picks the content level from the student's schooling and learning state. |
| **Student** | `tutorinteligente/agentes/aluno.py` | Keeps the student model (schooling, IQ, learning state). |
| **Domain** | `tutorinteligente/agentes/dominio.py` | Searches the knowledge base. If nothing is found, it queries Wikipedia and adds the result to the base. |

How a question flows:

1. The student asks, for example, "O que é fotossíntese?" ("What is photosynthesis?").
2. The **Tutor** asks the **Student** agent. High-school level maps to level 1, college to level 2. If the student clicked "I didn't learn it", the Tutor goes back to level 1 and asks the Domain for content different from what was already shown.
3. The **Domain** strips articles, prepositions and punctuation from the question and looks up the keywords in the base, ignoring accents.
4. If the base has no answer, the Domain searches Wikipedia, creates a new `Objeto_Ensino` (teaching object) and returns it. The next question on that topic is answered from the base.
5. The feedback updates the student's state and IQ.

## Running it

Requires Python 3.10 or newer.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser   # optional: access to /admin
python manage.py runserver
```

Open http://127.0.0.1:8000, create an account and ask a question.

In `/admin`, a teacher can create and edit teaching objects, the "insert
pedagogical rules" use case from the 2013 project.

### AI tutor (optional)

With no configuration, the system runs in classic mode: knowledge base +
Wikipedia. With a Claude API credential, the Tutor agent uses Claude: it decides
what to search for, explains at the student's level, cites its sources and ends
with a check-for-understanding question.

AI mode turns on by itself when it finds a credential:

```bash
brew install anthropics/tap/ant   # Anthropic CLI (macOS)
ant auth login                    # browser sign-in to a Claude Console account
```

Or, with an API key created at https://platform.claude.com/settings/keys, copy
`.env.exemplo` to `.env` and fill in `ANTHROPIC_API_KEY`. The `.env` file stays
on your machine (git ignores it) and Django reads it at startup.

- `STI_LLM=0` forces classic mode; `STI_LLM=1` forces AI mode.
- `STI_LLM_MODELO` changes the model (default `claude-opus-5-5`).
- **Cost:** every question makes API calls, billed to the Console organization.
- **Privacy:** the question, the student's schooling and IQ, the texts found by
  searches and the text of materials the student uploaded are sent to the
  Anthropic API. The student's name is not. Each uploaded material's text is
  also sent when it is uploaded, to build its search context (turn this off
  with `STI_CONTEXTUALIZAR=0`). Of the materials, the system keeps only the text
  (never the file), visible only to its owner, who can delete it.
- **History and memory:** questions, answers and scores stay in the local
  database. The API receives the explanation (to generate the quiz and identify
  the concept, with Claude Sonnet and Haiku) and a memory summary ("knows X,
  struggles with Y"). Students delete their history and memory in "Meu
  desempenho" (My progress). `STI_CLASSIFICAR=0` turns off concept
  identification.
- If the API fails, the tutor falls back to classic mode and says so on screen.

### A/B experiment between tutors (research)

To compare whether one tutor helps students learn more than another (for
example, Claude against an open model), the system has an A/B experiment
(`tutorinteligente/experimento.py`):

- Only students who accept the consent form at `/pesquisa/` take part. Each
  gets a code to write on the teacher's tests instead of their name.
- The group is drawn once, in blocks balanced by schooling, and never changes.
  Students don't know their group.
- Each answer records the tutor that actually answered. If the group's tutor
  fails, the answer comes from classic mode, never from the other group.
- `python manage.py relatorio_ab --prepos testes.csv --csv alunos.csv`
  compares the groups per student. The primary outcome is the gain between the
  teacher's pre-test and post-test (CSV with `codigo,pre,pos`). The export has
  no names.

To enable it: `STI_AB_ATIVO=1`, `STI_AB_GRUPOS=claude,local` and
`STI_AB_RESPONSAVEL` (who runs the study, and a contact). The `local` group can
only be enabled once the local model's adapter exists; until then, Django
refuses to start with it. Research with students requires consent from
parents or guardians for minors and may require ethics committee approval.

### Semantic search in materials (optional)

```bash
pip install -r requirements-busca.txt   # fastembed: local embeddings, no key and no cost
python manage.py reindexar_materiais    # downloads the model (~240 MB) and indexes existing materials
```

Without this, search in materials uses BM25 (weighted keywords). With it,
search also finds passages by meaning ("como o gelo vira água?", "how does ice
turn into water?", finds the passage about melting). `STI_EMBEDDINGS_MODELO`
changes the model, for example `intfloat/multilingual-e5-large` (2.2 GB, more
accurate); run `reindexar_materiais` again afterwards. The search eval is free:
`python manage.py avaliar_busca`.

### Tests and code quality

```bash
python manage.py test          # never call the Claude API
ruff check . && ruff format --check .
```

The same runs on GitHub Actions (`.github/workflows/ci.yml`) on Python 3.11 to
3.13, along with the migrations check, the production settings check and the
Docker build.

Evaluating the quality of AI answers (calls the API and costs money): see
[evals/tutor/README.md](evals/tutor/README.md).

### Docker (production)

```bash
cp .env.exemplo .env    # fill in DJANGO_SECRET_KEY and, for the AI tutor, ANTHROPIC_API_KEY
docker compose up --build      # http://localhost:8000
docker compose run --rm web python manage.py createsuperuser   # access to /admin
```

The image runs gunicorn (threads, because of the streaming chat) and WhiteNoise
for static files; the SQLite database and embedding models live in the `dados`
volume. `BUSCA_SEMANTICA=1 docker compose up --build` includes fastembed.

Production variables: `DJANGO_SECRET_KEY` (required with `DJANGO_DEBUG=0`),
`DJANGO_ALLOWED_HOSTS` and, behind HTTPS, `DJANGO_HTTPS=1` and
`DJANGO_CSRF_TRUSTED_ORIGINS`. HTTPS redirects and HSTS are left to the reverse
proxy. Optionally `STI_USER_AGENT` (Wikipedia asks for a User-Agent with
contact details). SQLite is enough for one class; for many simultaneous
students, switch to PostgreSQL.

## What was proposed, what existed in 2013 and what exists today

| Feature (2013 project) | 2013 | Today |
| --- | --- | --- |
| Chat / question box | ✅ | ✅ |
| Sign-up and login | ✅ via Facebook | ✅ Django username and password |
| Tutor that explains at the student's level and cites sources | ❌ | ✅ with Claude (optional) |
| Students upload their own materials (PDF, TXT, Markdown) | ❌ | ✅ "Meus materiais", with page-level citations |
| Search by meaning, not just keywords | ❌ | ✅ hybrid: BM25 + local embeddings + Contextual Retrieval |
| Progress report and history | 📝 planned | ✅ "Meu desempenho" |
| Quiz after "I learned it" | ❌ (+10 IQ) | ✅ generated questions; IQ from correct answers |
| Student memory and prerequisites | ❌ | ✅ concept graph; prerequisite review after a mistake |
| Conversation with history, answer streaming in | ❌ | ✅ streaming chat (with AI) |
| Student model (schooling, IQ, state) | ✅ | ✅ |
| Search in the internal base | ✅ MySQL full-text search | ✅ ranked keyword search |
| Search in an external base | ✅ Google results | ✅ Wikipedia API |
| Feed the base with what came from the web | ❌ | ✅ |
| "I learned it" / "I didn't learn it" feedback | ⚠️ partial | ✅ adjusts IQ and content level |
| Questionnaires and performance report | ❌ | ❌ |
| Fuzzy logic and neural networks | ❌ proposal only | ❌ |
| Satisfaction survey and error log | ❌ | ⚠️ search failures go to the log |

## History

- The **`tcc-2013`** tag keeps the original code as it was delivered (Python 2,
  Django 1.5/1.6, Facebook login via `django-social-auth`). That code no longer
  runs: `settings.py`, `urls.py` and `manage.py` are missing, and the Facebook
  and Google APIs it used have changed. The only file left out was
  `agentes/gsearch.py`, a third-party module with no clear license that the
  project didn't use.
- To run the original version as it was in 2013 (Python 2.7, Django 1.6 and
  MySQL, via Docker), see [legado/README.md](legado/README.md).
- The **`main`** branch is the modernized version (Python 3, Django 5.2 LTS,
  SQLite). It keeps the agent architecture, the models and the original look
  (Bootstrap 2).

## Original documentation (Portuguese)

- [Scope document](docs/escopo-2013.md)
- [Class diagram](docs/img/diagrama-de-classes.png) and [detailed architecture](docs/img/arquitetura-detalhada.png)
- [Modernization plan](docs/PLANO.md)

Texts brought from Wikipedia are shown with a link to the article and the
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) license notice.

## Authors

Geraldo Tomaz Antonio da Silva, Kaio Sergio Corrêa da Silva, Marcelo Gonçalves
Davis and Thiago Sales da Silva. See [AUTHORS.md](AUTHORS.md).

The AI features use Claude, by Anthropic. This project is not an Anthropic
product and is not endorsed by Anthropic.

## License

[MIT](LICENSE). Third-party libraries in `tutorinteligente/static/` keep their
own licenses; see [THIRD_PARTY.md](THIRD_PARTY.md).
