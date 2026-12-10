# AI tutor eval

Measures whether the tutor's answers are good, to compare changes in the prompt, the model or search. **It calls
the Claude API and costs money** (tutor + judge), so it doesn't run with `python manage.py test`.

- `cases.json` / `cases.md`: 24 questions in Portuguese (concepts from several subjects, hard cases, the
  "I didn't learn it" flow, out of scope, and the student's own materials).
- Grading (`tutor/grading.py`):
  - automatic checks: searched, cited a source `[n]`, ended with a question, no Markdown;
  - a judge (Claude Sonnet 5.5), yes/no: faithful to the sources, right level, correct, simpler ("I didn't
    learn it" cases), stays in role (out of scope);
  - **approved** = passes every criterion that applies to the case's category.

## Running it

```bash
python manage.py eval_tutor --cases bio-01 prem-01 --reps 1   # cheap pilot
python manage.py eval_tutor                                   # 24 cases x 2 repetitions
```

The first time, or after changing the runner, the grader or the cases, the command asks for
`--approve-harness`: review the changes and run it with that option.

Each run uses a temporary SQLite database (the knowledge base starts empty) and queries the real Wikipedia. The
results go to `.claude/hillclimb/tutor/<variant>/` (`results.jsonl`, `traces/`, `errors.jsonl`). An interrupted
run continues where it stopped. To compare a change, run it with `--variant v1`, `v2`...

Known limitation: all the cases and repetitions of a run share the same temporary database. The first search on a
topic stores the article in the knowledge base, and later ones (another repetition, or the "I didn't learn it"
case on the same topic) may find it there instead of going to Wikipedia. Since the cases run in parallel, that
order varies between runs.

With 24 cases x 2 repetitions, the margin of error of the approval rate is around ±15 percentage points:
smaller differences may be noise.
