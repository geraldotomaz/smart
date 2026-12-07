# Eval do Tutor com IA

Mede se as respostas do tutor são boas, para comparar mudanças de prompt, de
modelo ou de busca. **Chama a API do Claude e custa** (tutor + juiz); por isso
não roda junto com `python manage.py test`.

- `casos.json` / `casos.md`: 20 perguntas (conceitos de várias disciplinas,
  casos difíceis, fluxo "Não Aprendi" e fora do escopo).
- Correção (`tutorinteligente/avaliacao.py`):
  - checagens automáticas: buscou, citou fonte `[n]`, terminou com pergunta, sem Markdown;
  - juiz (Claude Sonnet 5.5), sim/não: fiel às fontes, nível adequado, correto,
    mais simples (casos "Não Aprendi"), mantém o papel (fora do escopo);
  - **aprovado** = passa em todos os critérios que se aplicam à categoria do caso.

## Rodar

```bash
python manage.py avaliar_tutor --casos bio-01 prem-01 --reps 1   # piloto barato
python manage.py avaliar_tutor                                   # 20 casos x 2 repetições
```

Na primeira vez, ou depois de mudar o executor, o corretor ou os casos, o
comando pede `--approve-harness`: confira as mudanças e rode com essa opção.

Cada rodada usa um banco SQLite temporário (a base começa vazia) e consulta a
Wikipedia de verdade. Os resultados vão para `.claude/hillclimb/tutor/<variante>/`
(`results.jsonl`, `traces/`, `errors.jsonl`). Uma rodada interrompida continua
de onde parou. Para comparar uma mudança, rode com `--variant v1`, `v2`...

Limitação conhecida: todos os casos e repetições de uma rodada compartilham o
mesmo banco temporário. A primeira busca de um tema guarda o artigo na base, e
as seguintes (outra repetição, ou o caso "Não Aprendi" do mesmo tema) podem
encontrá-lo lá em vez de ir à Wikipedia. Como os casos rodam em paralelo, essa
ordem varia entre rodadas.

Com 20 casos x 2 repetições, a margem de erro da taxa de aprovação fica em
torno de ±15 pontos percentuais: diferenças menores que isso podem ser ruído.
