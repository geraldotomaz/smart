# Rodando a versão original de 2013

Este diretório roda o código da tag `tcc-2013` **sem alterá-lo**, num ambiente
igual ao da época: Python 2.7, Django 1.6 e MySQL (MariaDB), via Docker.

O código original não trazia `settings.py`, `urls.py` nem `manage.py`. Eles
foram reconstruídos em 2026 (pasta `harness/` e `manage.py`), assim como duas
simulações do que deixou de existir:

- **Facebook** (`harness/facebook_falso.py`): em 2013, `graph.facebook.com/<id>`
  devolvia o perfil público sem token. Hoje exige autenticação, então só essas
  chamadas são simuladas. O login OAuth também não funciona mais, então o
  acesso é por um usuário criado no seed.
- **Google** (`harness/google_falso.py`, opcional): a biblioteca `google` de
  2013 não entende mais a página de resultados do Google e quebra com
  `AttributeError`. Com `GOOGLE_FALSO=1`, a busca devolve um link da Wikipedia.

## Como rodar

```bash
cd legado
mkdir -p app/tutorinteligente
git archive tcc-2013 | tar -x -C app/tutorinteligente
docker compose up --build              # Google real (a busca externa quebra)
GOOGLE_FALSO=1 docker compose up       # Google simulado
```

1. Abra http://127.0.0.1:8013/admin/ e entre com usuário `1001` e senha `tcc2013`.
2. Vá para http://127.0.0.1:8013/ e pergunte algo. "fotossintese" e "pitagoras"
   estão na base; outras perguntas vão para a busca externa.
3. A tela de entrada original, com o botão do Facebook, está em http://127.0.0.1:8013/login/.

Para parar: `docker compose down` (use `-v` para apagar também o banco).

## Comportamentos de 2013, reproduzidos sem correção

- `/about/` dá erro 500: a view procura `about.html`, mas o template se chama `sobre.html`.
- "Aprendi" não faz nada: o Tutor não trata a percepção `aluno_aprendeu`.
- "Não Aprendi" é um link para `#`.
- A foto do perfil não carrega, porque vem do Facebook.
- Sem resposta na base, a busca externa devolve só um link em texto, sem conteúdo.
- O botão do Facebook em `/login/` leva a um OAuth que não funciona mais.
