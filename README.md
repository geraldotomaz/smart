# smart: Sistema Tutor Inteligente (STI)

Um tutor inteligente baseado em agentes. O aluno faz uma pergunta sobre qualquer
assunto e o sistema escolhe um conteúdo de acordo com o perfil dele. Se a base
de conhecimento ainda não tem a resposta, o sistema busca na web, guarda o
resultado e aprende com o feedback do aluno ("Aprendi" / "Não Aprendi").

Este foi o Projeto Final (TCC) do curso de **Sistemas de Informação da
Universidade Estácio de Sá**, no Rio de Janeiro, em 2013. Treze anos depois,
o código foi aberto e atualizado para rodar com Python e Django atuais.

> **English summary:** an agent-based Intelligent Tutoring System built in 2013 as a
> Brazilian undergraduate capstone project. The student asks a question; a Tutor agent
> picks a pedagogical level from the Student model and asks the Domain agent for content,
> which falls back to Wikipedia and stores the result to grow the knowledge base.
> Original code is preserved under the `tcc-2013` tag; `main` runs on Python 3 / Django 5.2.

## Arquitetura

O projeto segue a arquitetura clássica de um STI, com quatro módulos
implementados como agentes que se comunicam por percepções (`tutor.acao("estudante_perguntou", ...)`):

![Arquitetura do projeto](docs/img/arquitetura-projeto.png)

| Agente | Arquivo | Papel |
| --- | --- | --- |
| **Interface** | `tutorinteligente/views.py` e `templates/` | Recebe a pergunta e o feedback do aluno e exibe a resposta. |
| **Tutor** | `tutorinteligente/agentes/tutor.py` | Aplica as regras pedagógicas: escolhe o nível do conteúdo pela escolaridade e pelo estado do aluno. |
| **Aluno** | `tutorinteligente/agentes/aluno.py` | Guarda o modelo do aluno (escolaridade, QI, estado de aprendizagem). |
| **Domínio** | `tutorinteligente/agentes/dominio.py` | Busca na base de conhecimento. Se não encontrar, consulta a Wikipedia e adiciona o resultado à base. |

Fluxo de uma pergunta:

1. O aluno pergunta, por exemplo, "O que é fotossíntese?".
2. O **Tutor** consulta o **Aluno**. Escolaridade média leva ao nível 1, superior ao nível 2. Se o aluno marcou "Não Aprendi", o Tutor volta ao nível 1 e pede ao Domínio um conteúdo diferente do que já foi mostrado.
3. O **Domínio** remove artigos, preposições e pontuação da pergunta e procura as palavras-chave na base, sem diferenciar acentos.
4. Se a base não tem a resposta, o Domínio busca na Wikipedia, cria um novo `Objeto_Ensino` e o devolve. A próxima pergunta sobre o tema é respondida pela base.
5. O feedback atualiza o estado do aluno e o seu QI.

## Como rodar

Requer Python 3.10 ou mais recente.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser   # opcional: acesso ao /admin
python manage.py runserver
```

Abra http://127.0.0.1:8000, crie uma conta e faça uma pergunta.

Em `/admin`, um professor pode cadastrar e editar objetos de ensino, o caso de
uso "Inserir regras pedagógicas" do TCC.

### Tutor com IA (opcional)

Sem configuração nenhuma, o sistema funciona no modo clássico: base de
conhecimento + Wikipedia. Com uma credencial da API do Claude, o Agente Tutor
passa a usar o Claude: ele decide o que pesquisar, explica no nível do aluno,
cita as fontes e termina com uma pergunta de verificação.

O modo com IA liga sozinho quando encontra uma credencial:

```bash
brew install anthropics/tap/ant   # CLI da Anthropic (macOS)
ant auth login                    # login pelo navegador numa conta do Claude Console
```

Ou, com uma chave de API criada em https://platform.claude.com/settings/keys,
copie `.env.exemplo` para `.env` e preencha `ANTHROPIC_API_KEY`. O `.env` fica
só na sua máquina (o git o ignora) e é lido pelo Django ao iniciar.

- `STI_LLM=0` força o modo clássico; `STI_LLM=1` força o modo com IA.
- `STI_LLM_MODELO` troca o modelo (padrão `claude-opus-5-5`).
- **Custo:** cada pergunta gera chamadas à API, cobradas na organização do Console.
- **Privacidade:** a pergunta, a escolaridade e o QI do aluno, os textos
  encontrados nas buscas e o texto dos materiais que ele enviou são enviados à
  API da Anthropic. O nome do aluno não é. O texto de cada material enviado
  também vai à API no momento do envio, para gerar o contexto de busca
  (desligue com `STI_CONTEXTUALIZAR=0`). Dos materiais, o sistema guarda só o
  texto (nunca o arquivo), visível apenas para o dono, que pode apagá-lo.
- **Histórico e memória:** as perguntas, as respostas e as notas ficam no banco
  local. À API vão a explicação (para gerar a avaliação e identificar o
  conceito, com o Claude Sonnet e o Haiku) e um resumo da memória ("domina X,
  tem dificuldade com Y"). O aluno apaga histórico e memória em "Meu
  desempenho". `STI_CLASSIFICAR=0` desliga a identificação de conceitos.
- Se a API falhar, o tutor volta ao modo clássico e avisa na tela.

### Experimento A/B entre tutores (pesquisa)

Para comparar se um tutor ajuda os alunos a aprender mais que outro (por
exemplo, o Claude contra um modelo aberto), o sistema tem um experimento A/B
(`tutorinteligente/experimento.py`):

- Só participa quem aceita o termo em `/pesquisa/`. O aluno recebe um código
  para escrever nos testes do professor, no lugar do nome.
- O grupo é sorteado uma vez, em blocos equilibrados por escolaridade, e
  nunca muda. O aluno não sabe em que grupo está.
- Cada resposta registra o tutor que de fato respondeu. Se o tutor do grupo
  falhar, a resposta vem do modo clássico, nunca do outro grupo.
- `python manage.py relatorio_ab --prepos testes.csv --csv alunos.csv` compara
  os grupos por aluno. O desfecho principal é o ganho entre o pré-teste e o
  pós-teste do professor (CSV com `codigo,pre,pos`). A exportação não tem nomes.

Ligar: `STI_AB_ATIVO=1`, `STI_AB_GRUPOS=claude,local` e `STI_AB_RESPONSAVEL`
(quem conduz a pesquisa e o contato). O grupo `local` só pode ser ligado
quando o adaptador do modelo local existir; até lá, o Django não sobe com ele.
Pesquisa com alunos pede consentimento dos responsáveis, no caso de menores, e
pode exigir aprovação de um comitê de ética.

### Busca semântica nos materiais (opcional)

```bash
pip install -r requirements-busca.txt   # fastembed: embeddings locais, sem chave e sem custo
python manage.py reindexar_materiais    # baixa o modelo (~240 MB) e indexa o que já existe
```

Sem isso, a busca nos materiais usa BM25 (palavras-chave com pesos). Com isso,
ela também encontra trechos pelo sentido ("como o gelo vira água?" acha o
trecho sobre fusão). `STI_EMBEDDINGS_MODELO` troca o modelo, por exemplo
`intfloat/multilingual-e5-large` (2,2 GB, mais preciso); depois rode
`reindexar_materiais` de novo. O eval da busca é grátis:
`python manage.py avaliar_busca`.

### Testes e qualidade do código

```bash
python manage.py test          # nunca chamam a API do Claude
ruff check . && ruff format --check .
```

O mesmo roda no GitHub Actions (`.github/workflows/ci.yml`) em Python 3.11 a
3.13, junto com a checagem de migrações, a configuração de produção e o build
do Docker.

Avaliação da qualidade das respostas com IA (chama a API e custa): veja
[evals/tutor/README.md](evals/tutor/README.md).

### Docker (produção)

```bash
cp .env.exemplo .env    # preencha DJANGO_SECRET_KEY e, para o tutor com IA, ANTHROPIC_API_KEY
docker compose up --build      # http://localhost:8000
docker compose run --rm web python manage.py createsuperuser   # acesso ao /admin
```

A imagem roda com gunicorn (threads, por causa do chat em streaming) e
WhiteNoise para os arquivos estáticos; banco SQLite e modelos de embeddings
ficam no volume `dados`. `BUSCA_SEMANTICA=1 docker compose up --build` inclui
o fastembed.

Variáveis de produção: `DJANGO_SECRET_KEY` (obrigatória com `DJANGO_DEBUG=0`),
`DJANGO_ALLOWED_HOSTS`, e, atrás de HTTPS, `DJANGO_HTTPS=1` e
`DJANGO_CSRF_TRUSTED_ORIGINS`. O redirecionamento para HTTPS e o HSTS ficam a
cargo do proxy reverso. Opcionalmente, `STI_USER_AGENT` (a Wikipedia pede um
User-Agent com contato). O SQLite atende uma turma; para muitos alunos ao mesmo
tempo, troque por PostgreSQL.

## O que foi proposto, o que existia em 2013 e o que existe hoje

| Funcionalidade (TCC de 2013) | 2013 | Hoje |
| --- | --- | --- |
| Chat/caixa de pergunta | ✅ | ✅ |
| Cadastro e login | ✅ via Facebook | ✅ usuário e senha do Django |
| Tutor que explica no nível do aluno e cita fontes | ❌ | ✅ com o Claude (opcional) |
| Aluno envia os próprios materiais (PDF, TXT, Markdown) | ❌ | ✅ "Meus materiais", com citação por página |
| Busca pelo sentido, não só por palavras | ❌ | ✅ híbrida: BM25 + embeddings locais + Contextual Retrieval |
| Relatório de desempenho e histórico | 📝 planejado | ✅ "Meu desempenho" |
| Avaliação depois do "Aprendi" | ❌ (+10 de QI) | ✅ perguntas geradas; QI pelos acertos |
| Memória do aluno e pré-requisitos | ❌ | ✅ grafo de conceitos; revisão do pré-requisito após erro |
| Conversa com histórico, resposta aparecendo aos poucos | ❌ | ✅ chat com streaming (com IA) |
| Modelo do aluno (escolaridade, QI, estado) | ✅ | ✅ |
| Busca na base interna | ✅ busca full-text do MySQL | ✅ palavras-chave com ranqueamento |
| Busca em base externa | ✅ resultados do Google | ✅ API da Wikipedia |
| Alimentar a base com o que veio da web | ❌ | ✅ |
| Feedback "Aprendi" / "Não Aprendi" | ⚠️ parcial | ✅ ajusta o QI e o nível do conteúdo |
| Questionários e relatório de desempenho | ❌ | ❌ |
| Lógica fuzzy e redes neurais | ❌ só proposta | ❌ |
| Pesquisa de satisfação e log de erros | ❌ | ⚠️ falhas de busca vão para o log |

## Histórico

- A tag **`tcc-2013`** guarda o código original como foi entregue (Python 2,
  Django 1.5/1.6, login com Facebook via `django-social-auth`). Esse código não
  roda mais: faltam `settings.py`, `urls.py` e `manage.py`, e as APIs do
  Facebook e do Google que ele usava mudaram. O único arquivo deixado de fora
  foi `agentes/gsearch.py`, um módulo de terceiros sem licença definida que
  não era usado pelo projeto.
- Para rodar a versão original como era em 2013 (Python 2.7, Django 1.6 e
  MySQL, via Docker), veja [legado/README.md](legado/README.md).
- A branch **`main`** é a versão modernizada (Python 3, Django 5.2 LTS, SQLite).
  Ela mantém a arquitetura de agentes, os modelos e o visual originais (Bootstrap 2).

## Documentação original

- [Documento de escopo](docs/escopo-2013.md)
- [Diagrama de classes](docs/img/diagrama-de-classes.png) e [arquitetura detalhada](docs/img/arquitetura-detalhada.png)

Os textos trazidos da Wikipedia são exibidos com link para o artigo e a
indicação da licença [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/deed.pt-br).

## Autores

Geraldo Tomaz Antonio da Silva, Kaio Sergio Corrêa da Silva, Marcelo Gonçalves
Davis e Thiago Sales da Silva. Veja [AUTHORS.md](AUTHORS.md).

## Licença

[MIT](LICENSE). As bibliotecas de terceiros em `tutorinteligente/static/`
mantêm suas próprias licenças; veja [THIRD_PARTY.md](THIRD_PARTY.md).
