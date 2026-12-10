"""A/B experiment report (tutor/experiment.py).

  python manage.py ab_report
  python manage.py ab_report --prepost tests.csv --csv students.csv

- Unit of analysis: the student (questions from the same student are not independent). Each student counts in
  the group drawn for them, even if some answer came from another tutor because of a failure (intention-to-treat
  analysis); the "contaminated" column shows how often that happened.
- Only students who accepted and are still in the study count, and only interactions after the draw. Students can
  delete their history; that reduces the data.
- Primary outcome: the gain between the pre-test and post-test given by the teacher (--prepost, a CSV with
  columns code,pre,post). The in-system outcomes are secondary. A participant's quiz is generated from the
  question and the sources, not from the tutor's text (only generated_from="sources" counts), but the sources
  depend on the searches each tutor made, and the quiz only appears after an "I learned it" (see
  quiz_taken_rate).
- The interval is 95%, a normal approximation with unequal variances (Welch); with few students per group, it
  is only indicative.
"""

import csv
import math
import statistics
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from tutor.models import Interaction, Student


def per_student(student):
    interactions = list(student.interactions.filter(created_at__gte=student.group_assigned_at).select_related("quiz"))
    with_result = [i for i in interactions if i.result]
    learned = [i for i in interactions if i.result == Interaction.LEARNED]
    quizzes = [
        i.quiz
        for i in interactions
        if hasattr(i, "quiz") and i.quiz.answered_at and i.quiz.questions and i.quiz.generated_from == "sources"
    ]
    return {
        "code": student.research_code,
        "group": student.experiment_group,
        "schooling": student.schooling,
        "interactions": len(interactions),
        "contaminated": sum(1 for i in interactions if i.tutor != student.experiment_group),
        "not_learned_rate": (
            sum(1 for i in with_result if i.result == Interaction.NOT_LEARNED) / len(with_result)
            if with_result
            else None
        ),
        "quizzes_taken": len(quizzes),
        "quiz_taken_rate": len(quizzes) / len(learned) if learned else None,
        "mean_score": (statistics.mean(q.correct / len(q.questions) for q in quizzes) if quizzes else None),
    }


def difference(a, b):
    """Difference of the means (b - a) and a 95% interval (Welch, normal approximation)."""
    if len(a) < 2 or len(b) < 2:
        return None
    error = math.sqrt(statistics.variance(a) / len(a) + statistics.variance(b) / len(b))
    d = statistics.mean(b) - statistics.mean(a)
    return d, d - 1.96 * error, d + 1.96 * error


class Command(BaseCommand):
    help = "Summarizes the A/B experiment per group (per student) and exports the data without names."

    def add_arguments(self, parser):
        parser.add_argument("--prepost", help="The teacher's CSV with columns code,pre,post (test scores)")
        parser.add_argument("--csv", help="Writes one row per student (without names) to this file")

    def handle(self, *args, **options):
        participants = Student.objects.filter(research_consent=Student.ACCEPTED).exclude(experiment_group="")
        rows = [per_student(s) for s in participants.order_by("research_code")]
        if not rows:
            raise CommandError("No students taking part in the study.")

        if options["prepost"]:
            tests = {}
            with Path(options["prepost"]).open(newline="", encoding="utf-8") as f:
                for line in csv.DictReader(f):
                    tests[line["code"].strip().upper()] = (float(line["pre"]), float(line["post"]))
            for row in rows:
                pre, post = tests.get(row["code"], (None, None))
                row["pre"], row["post"] = pre, post
                row["gain"] = post - pre if pre is not None and post is not None else None

        groups = sorted({row["group"] for row in rows})
        metrics = ["gain"] if options["prepost"] else []
        metrics += ["mean_score", "not_learned_rate", "quiz_taken_rate", "interactions"]
        self.stdout.write(f"Participants: {len(rows)} students")
        for group in groups:
            in_group = [row for row in rows if row["group"] == group]
            total = sum(row["interactions"] for row in in_group)
            contaminated = sum(row["contaminated"] for row in in_group)
            self.stdout.write(
                f"  {group}: {len(in_group)} students, {total} interactions, "
                f"{contaminated} answered by another tutor ({100 * contaminated / total if total else 0:.0f}%)"
            )

        self.stdout.write("\nMean per student in each group (n = students with the data)")
        base = groups[0]
        for metric in metrics:
            values = {g: [row[metric] for row in rows if row["group"] == g and row[metric] is not None] for g in groups}
            parts = [f"{g}: {statistics.mean(v):.3f} (n={len(v)})" if v else f"{g}: - (n=0)" for g, v in values.items()]
            label = "PRIMARY " if metric == "gain" else ""
            self.stdout.write(f"  {label}{metric}: " + " | ".join(parts))
            for other in groups[1:]:
                result = difference(values[base], values[other])
                if result:
                    d, low, high = result
                    self.stdout.write(f"    {other} - {base}: {d:+.3f} (95% CI: {low:+.3f} to {high:+.3f})")

        if options["csv"]:
            fields = list(rows[0].keys())
            with Path(options["csv"]).open("w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=fields)
                writer.writeheader()
                writer.writerows(rows)
            self.stdout.write(f"\n{len(rows)} students written to {options['csv']} (without names).")
