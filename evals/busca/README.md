# Eval da busca nos materiais

Grátis e offline: `python manage.py avaliar_busca`.

Para cada pergunta de `casos.json`, mede se o trecho certo vem em 1º lugar
(recall@1) e entre os 3 primeiros (recall@3), comparando a busca por
palavras-chave da fase 2, BM25, busca semântica e híbrida. O corpus é
`apostila-ciencias.md` (escrita para o eval) mais os materiais de
`evals/tutor/materiais/`. Metade das perguntas é paráfrase (palavras
diferentes do texto) e metade usa as palavras do texto, para pegar regressões
do BM25.

`--contexto` gera as frases de contexto com o Claude Haiku (custa centavos) e as
guarda em `contextos.json`; as rodadas seguintes reutilizam o arquivo.

Limitação: o corpus é pequeno (poucas dezenas de trechos). Bom para pegar
regressões, fraco para comparar métodos parecidos. Perguntas reais de alunos
deixariam o eval mais confiável.
