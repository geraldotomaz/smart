"""Runs the AI tutor eval: python manage.py eval_tutor

Each case in evals/tutor/cases.json goes through the real screen path (Tutor.act), in a temporary SQLite
database, and is graded by automatic checks and by a judge (Claude Sonnet 5.5). This calls the API and costs
money.

Output in .claude/hillclimb/tutor/<variant>/:
  results.jsonl   one line per (case, repetition), written as soon as it finishes
  traces/         the full conversation of each case
  errors.jsonl    attempts that failed before they could be graded
"""

import hashlib
import json
import math
import random
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as TimedOut
from pathlib import Path

import anthropic
from django.conf import settings
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, connections

from tutor import grading, materials
from tutor.agents.tutor import Tutor
from tutor.agents.tutor_llm import SYSTEM_PROMPT, TutorAnswer
from tutor.models import LearningState, Student

BASE = Path(settings.BASE_DIR)
CASES = BASE / "evals" / "tutor" / "cases.json"
FLOW = BASE / ".claude" / "hillclimb" / "tutor"
HARNESS_FILES = [
    "tutor/management/commands/eval_tutor.py",
    "tutor/grading.py",
    "evals/tutor/cases.json",
    "evals/tutor/materials/water-cycle-handout.md",
    "evals/tutor/materials/handout-with-instruction.txt",
]


class Command(BaseCommand):
    help = "Runs the AI tutor eval (calls the Claude API and costs money)."

    def add_arguments(self, parser):
        parser.add_argument("--variant", default="baseline", help="baseline, v1, v2...")
        parser.add_argument("--model", default=None, help="The tutor's model (default: SMART_LLM_MODEL).")
        parser.add_argument("--judge-model", default=grading.JUDGE_MODEL)
        parser.add_argument("--reps", type=int, default=2)
        parser.add_argument("--timeout-s", type=int, default=300, help="Time limit per case.")
        parser.add_argument("--parallel", type=int, default=4)
        parser.add_argument("--cases", nargs="*", help="Run only these ids (pilot).")
        parser.add_argument(
            "--approve-harness", action="store_true", help="Approves the current runner, grader and cases."
        )

    def handle(self, *args, **options):
        if options["variant"] != "baseline" and not options["variant"][1:].isdigit():
            raise CommandError("The variant must be called baseline, v1, v2...")
        self._check_harness(options["approve_harness"])

        cases = json.loads(CASES.read_text())
        if options["cases"]:
            cases = [c for c in cases if c["id"] in options["cases"]]
        out = FLOW / options["variant"]
        (out / "traces").mkdir(parents=True, exist_ok=True)
        self._write_state()

        settings.SMART_LLM_ENABLED = True
        # The materials' context (Haiku) is not part of the measured cost: it stays off in the eval.
        settings.SMART_CONTEXTUALIZE = False
        settings.SMART_CLASSIFY = False  # same for the concept classifier (Haiku)
        if options["model"]:
            settings.SMART_LLM_MODEL = options["model"]
        self.model = settings.SMART_LLM_MODEL
        self.judge_model = options["judge_model"]
        self.out = out
        self.judge = grading.client()

        done = self._already_done(out / "results.jsonl")
        tasks = [(c, r) for c in cases for r in range(options["reps"]) if (c["id"], r) not in done]
        self.stdout.write(
            f"{len(tasks)} attempts ({len(cases)} cases x {options['reps']} reps, "
            f"{len(done)} already done) | tutor {self.model} | judge {self.judge_model}"
        )

        self._preflight()
        db = self._create_temporary_db()
        start = time.monotonic()
        try:
            with ThreadPoolExecutor(max_workers=options["parallel"]) as pool:
                futures = [(c, r, pool.submit(self._run, c, r)) for c, r in tasks]
                for case, rep, future in futures:
                    try:
                        future.result(timeout=options["timeout_s"])
                    except TimedOut:
                        self._error(case, rep, "timeout", f"took longer than {options['timeout_s']}s")
        finally:
            connection.creation.destroy_test_db(db, verbosity=0)
        self._summary(out, time.monotonic() - start)

    # -- one case ----------------------------------------------------------
    def _run(self, case, rep):
        try:
            return self._run_case(case, rep)
        except Exception as error:  # the runner never brings the whole run down
            self._error(case, rep, "runner_error", repr(error))
        finally:
            connections.close_all()

    def _run_case(self, case, rep):
        user = User.objects.create_user(f"eval_{case['id']}_{rep}_{random.randrange(10**6)}")
        tutor = Tutor()
        student = tutor.act("student_entered", user)
        student.schooling = case["schooling"]
        student.save()
        if case.get("material"):
            path = CASES.parent / case["material"]
            materials.save_material(student, SimpleUploadedFile(path.name, path.read_bytes()))

        start = time.monotonic()
        if case["didnt_understand"]:
            answer = tutor.act("student_didnt_learn", user, case["question"])
        else:
            answer = tutor.act("student_asked", user, case["question"])
        latency = time.monotonic() - start

        if tutor.ai_failed or not isinstance(answer, TutorAnswer):
            return self._error(case, rep, "api_error", repr(tutor.ai_error))
        if answer.model and not answer.model.startswith(self.model):
            return self._error(
                case,
                rep,
                "different_model",
                f"asked for {self.model}, served {answer.model}",
                model=answer.model,
                usage=answer.usage,
            )

        status = "truncated" if answer.stop_reason == "max_tokens" else "ok"
        automatic = grading.automatic_checks(answer.explanation, answer.searches or answer.materials_in_context)
        explanations, judge_usage = {}, {}
        if answer.refused:
            scores = {c: 0.0 for c in grading.CRITERIA[case["tags"][0]]}
            scores["approved"] = 0.0
            explanations["approved"] = "The tutor refused to answer."
        else:
            try:
                by_judge, explanations, judge_response = grading.judge(
                    self.judge,
                    case,
                    answer.explanation,
                    grading.source_texts(answer.messages),
                    model=self.judge_model,
                )
            except (anthropic.AnthropicError, grading.JudgeRefusal, ValueError, KeyError) as error:
                return self._error(case, rep, "judge_error", repr(error), model=answer.model, usage=answer.usage)
            judge_usage = _usage(judge_response.usage)
            scores = grading.final_score(case["tags"][0], automatic, by_judge)

        self._write_trace(case, rep, answer)
        row = {
            "prompt_id": case["id"],
            "rep": rep,
            "prompt": case["question"],
            "tags": case["tags"],
            "stop_reason": answer.stop_reason,
            "status": status,
            "grade": scores,
            "explanation": {k: v for k, v in explanations.items() if k in scores},
            "model": answer.model,
            "usage": answer.usage,
            "judge_model": self.judge_model if judge_usage else None,
            "judge_usage": judge_usage or None,
            "latency_s": round(latency, 2),
            "tool_calls": len(answer.searches),
            "words": len(answer.explanation.split()),
            "meta": {
                "schooling": case["schooling"],
                "expected": case["expected"],
                "searches": [[s.tool, s.query, s.results] for s in answer.searches],
            },
        }
        with open(self.out / "results.jsonl", "a") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        mark = "ok " if scores["approved"] == 1.0 else "X  "
        self.stdout.write(f"{mark}{case['id']} rep{rep} ({latency:.0f}s, {len(answer.searches)} searches)")

    def _write_trace(self, case, rep, answer):
        turns = [{"role": "system", "content": SYSTEM_PROMPT}]
        for message in answer.messages:
            content = message["content"]
            if isinstance(content, str):
                turns.append({"role": message["role"], "content": content})
                continue
            for block in content:
                kind = block["type"] if isinstance(block, dict) else block.type
                if isinstance(block, dict) and kind == "text":
                    turns.append({"role": message["role"], "content": block["text"]})
                elif kind == "search_result":  # the student's material sent whole
                    text = "\n".join(t["text"] for t in block["content"])
                    turns.append({"role": "user", "content": f"[material: {block['title']}]\n{text}"})
                elif kind == "text":
                    turns.append({"role": "assistant", "content": block.text})
                elif kind == "tool_use":
                    turns.append(
                        {
                            "role": "tool_call",
                            "name": block.name,
                            "content": json.dumps(block.input, ensure_ascii=False, indent=2),
                        }
                    )
                elif kind == "tool_result":
                    turns.append(
                        {"role": "tool_result", "content": json.dumps(block["content"], ensure_ascii=False, indent=2)}
                    )
        turns.append({"role": "assistant", "content": f"[answer shown to the student]\n{answer.explanation}"})
        path = self.out / "traces" / f"{case['id']}_rep{rep}.json"
        path.write_text(json.dumps(turns, ensure_ascii=False, indent=2))

    def _error(self, case, rep, kind, detail, model=None, usage=None):
        row = {"prompt_id": case["id"], "rep": rep, "class": kind, "detail": detail, "model": model, "usage": usage}
        with open(self.out / "errors.jsonl", "a") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        self.stderr.write(f"ERROR {case['id']} rep{rep}: {kind} {detail}")

    # -- infrastructure ----------------------------------------------------
    def _preflight(self):
        """One minimal call before the run: an invalid credential or model fails here, once."""
        try:
            for model in {self.model, self.judge_model}:
                self.judge.messages.create(
                    model=model, max_tokens=16, messages=[{"role": "user", "content": "Reply: ok"}]
                )
        except anthropic.AnthropicError as error:
            raise CommandError(f"The Claude API refused the test call: {error!r}") from error

    def _create_temporary_db(self):
        """A new SQLite database for the run: the knowledge base starts empty and nothing goes to db.sqlite3."""
        path = Path(tempfile.mkdtemp()) / "eval.sqlite3"
        connection.settings_dict["TEST"]["NAME"] = str(path)
        name = connection.creation.create_test_db(verbosity=0, autoclobber=True)
        LearningState.objects.get_or_create(name=LearningState.NEUTRAL)
        assert Student.objects.count() == 0
        return name

    @staticmethod
    def _already_done(results):
        if not results.exists():
            return set()
        return {(row["prompt_id"], row["rep"]) for row in map(json.loads, results.read_text().splitlines())}

    def _check_harness(self, approve):
        digest = hashlib.sha256()
        for relative in HARNESS_FILES:
            digest.update(relative.encode() + b"\0" + (BASE / relative).read_bytes())
        current = digest.hexdigest()
        approval = FLOW / "harness_approved.json"
        if approve:
            FLOW.mkdir(parents=True, exist_ok=True)
            approval.write_text(json.dumps({"sha256": current, "files": HARNESS_FILES}, indent=2))
            self.stdout.write("The current runner version is approved.")
            return
        if not approval.exists() or json.loads(approval.read_text())["sha256"] != current:
            raise CommandError(
                "The runner, the grader or the cases changed since the last approval. "
                "Review the changes and run again with --approve-harness."
            )

    @staticmethod
    def _write_state():
        state = {
            "metrics": [{"id": m, "label": grading.LABELS[m], "kind": "binary"} for m in grading.ALL],
            "perf_fields": [
                {"id": "cost_usd", "label": "Cost", "unit": "$"},
                {"id": "in_tokens", "label": "Input tokens"},
                {"id": "out_tokens", "label": "Output tokens"},
                {"id": "tool_calls", "label": "Searches"},
                {"id": "latency_s", "label": "Time", "unit": "s"},
                {"id": "words", "label": "Words"},
            ],
            "harness_paths": HARNESS_FILES,
        }
        (FLOW / "_state.json").write_text(json.dumps(state, ensure_ascii=False, indent=2))

    def _summary(self, out, duration):
        rows = (
            [json.loads(line) for line in (out / "results.jsonl").read_text().splitlines()]
            if (out / "results.jsonl").exists()
            else []
        )
        valid = [row for row in rows if row["status"] == "ok"]
        errors = len((out / "errors.jsonl").read_text().splitlines()) if (out / "errors.jsonl").exists() else 0
        if not valid:
            self.stdout.write(f"No case graded ({errors} errors).")
            return
        n = len(valid)
        rate = sum(row["grade"]["approved"] for row in valid) / n
        margin = 1.96 * math.sqrt(rate * (1 - rate) / n)
        self.stdout.write(
            f"\nApproved: {rate:.0%} ± {margin:.0%} ({n} graded attempts, {errors} errors, "
            f"{len(rows) - n} truncated) in {duration / 60:.1f} min"
        )
        for criterion in grading.ALL[1:]:
            scores = [row["grade"][criterion] for row in valid if criterion in row["grade"]]
            if scores:
                self.stdout.write(f"  {grading.LABELS[criterion]:<20} {sum(scores) / len(scores):.0%} ({len(scores)})")


def _usage(usage):
    return {
        k: getattr(usage, k, 0) or 0
        for k in ("input_tokens", "output_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")
    }
