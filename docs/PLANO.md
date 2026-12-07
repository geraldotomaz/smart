# Plano de modernização: o STI na era dos LLMs

Objetivo: manter a arquitetura de quatro agentes do TCC (Interface, Tutor,
Aluno, Domínio) e trocar o "cérebro" de cada um pelo que existe hoje.

**Princípio:** o sistema funciona com e sem IA. Sem credencial da API do
Claude, usa a base local e a Wikipedia (como hoje). Com credencial, o Tutor
passa a ser um agente com LLM. Os testes automáticos nunca chamam a API.

## Fase 1: Tutor agêntico + evals iniciais ✅
- O Agente Tutor usa o Claude e recebe ferramentas: buscar na base de
  conhecimento e buscar na Wikipedia. O próprio modelo decide o que buscar,
  quantas vezes e com quais termos (RAG agêntico).
- Regras pedagógicas viram instruções de sistema: explicação adaptada à
  escolaridade, ao QI e ao estado do aluno; método socrático (termina com uma
  pergunta de verificação); só afirma o que está nas fontes, e cita as fontes.
- "Não Aprendi" pede outra explicação, mais simples. Limitação: o modelo não
  recebe a explicação anterior, então não há garantia de que a nova seja
  diferente. Resolve-se na fase 5, com o histórico da conversa.
- Evals: conjunto de perguntas com critérios (apoiada nas fontes, adequada ao
  nível, pergunta de verificação, citações). Comando separado, porque custa
  chamadas à API. Esta primeira rodada é a base de comparação das próximas.

## Fase 2: "Meus materiais" (upload pelo aluno) ✅
- O aluno envia PDF, TXT ou Markdown. Cada arquivo só é visível para o dono.
- Arquivos pequenos vão inteiros para o modelo (contexto longo, com cache),
  com citação por página.
- Prioridade da busca: materiais do aluno, base geral, Wikipedia.
- Limites de tipo e tamanho; o aluno pode apagar os arquivos.
- Feito: o sistema guarda só o texto, por página (PDF) ou trecho (TXT/MD).
  Até 60 mil caracteres no total, os materiais vão inteiros ao modelo, com
  cache; acima disso, o tutor usa a ferramenta buscar_meus_materiais. No modo
  sem IA, os trechos encontrados aparecem antes da base e da Wikipedia. PDF
  digitalizado (só imagem) é recusado: OCR fica para depois.

## Fase 3: Contextual Retrieval ✅ (materiais do aluno)
- Para acervos grandes: textos quebrados em trechos, cada trecho com uma frase
  de contexto, busca híbrida (embeddings + BM25) e reordenação.
- Vale para a base geral e para os materiais do aluno.
- Feito nos materiais do aluno: trechos de ~600 caracteres; BM25 em Python;
  embeddings locais com fastembed (opcional, sem chave); fusão por RRF; frase
  de contexto pelo Claude Haiku no envio (com cache do documento, em janelas
  de páginas vizinhas nos documentos grandes). A reordenação final fica com o
  próprio tutor, que lê os melhores trechos. Eval de busca grátis
  (`avaliar_busca`).
- Falta: aplicar à base geral (Objeto_Ensino); reordenador local
  (bge-reranker-v2-m3) se os evals mostrarem necessidade; contextualizar em
  segundo plano (hoje o envio espera o Haiku terminar).

## Fase 4: Modelo do aluno: avaliação, memória e grafo de pré-requisitos
- Depois de "Aprendi", perguntas geradas sobre o conteúdo (saída estruturada).
  O QI sobe pelos acertos.
- Histórico e relatório de desempenho (objetivos do TCC).
- Memória persistente do aluno: dificuldades e o que já domina.
- Grafo de pré-requisitos ("limites e funções vêm antes de derivadas"): se o
  aluno erra, o tutor volta ao pré-requisito. É o diferencial em relação a um
  chat genérico.

## Fase 5: Interface de chat
- Conversa com histórico ("explica de novo", "dá um exemplo"), com respostas
  aparecendo aos poucos (streaming).

## Fase 6: Infraestrutura e publicação
- pyproject, ruff, GitHub Actions, Docker da versão moderna, publicação.

Os evals rodam de novo ao fim de cada fase.
