"""A/B experiment: which tutor helps students learn more.

- Only students who accept the consent form take part (views.research). Those who decline, or leave, use the
  default tutor (Claude) and don't enter the report.
- The group is drawn once, on acceptance, and never changes. The draw uses shuffled blocks per schooling level:
  the groups stay balanced and the order is unpredictable (it depends on SECRET_KEY).
- Each Interaction records the tutor that actually answered (the `tutor` field). If the group's tutor fails, the
  answer comes from classic mode, never from the other group.
- Students don't know their group: the screen doesn't show the model's name.

To enable it: SMART_AB_ENABLED=1, SMART_AB_GROUPS=claude,local and SMART_AB_CONTACT (who runs the study and how
to reach them).
"""

import hashlib
import random
import secrets

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import transaction
from django.utils import timezone

from tutor.models import Conversation, Student

# AI tutor of each group: the path to a class with an answer() method, like TutorLLM.
# The local tutor (an open model trained in the llm-learning project) has no adapter yet:
# while it is None, the "local" group can't be enabled.
TUTORS = {
    "claude": "tutor.agents.tutor_llm.TutorLLM",
    "local": None,
}
CLASSIC = "classic"
BLOCK_SIZE_PER_GROUP = 2


def enabled():
    return settings.SMART_AB_ENABLED


def groups():
    return list(settings.SMART_AB_GROUPS)


def validate():
    """Called when Django starts (apps.py): an invalid configuration doesn't start."""
    if not enabled():
        return
    if not settings.SMART_LLM_ENABLED:
        raise ImproperlyConfigured("SMART_AB_ENABLED requires the AI tutor to be on (SMART_LLM).")
    if len(set(groups())) < 2:
        raise ImproperlyConfigured("SMART_AB_GROUPS needs at least two different groups.")
    for group in groups():
        if group not in TUTORS:
            raise ImproperlyConfigured(f"Unknown group in SMART_AB_GROUPS: {group!r}.")
        if TUTORS[group] is None:
            raise ImproperlyConfigured(f"Group {group!r} has no tutor implemented yet (the local model's adapter).")
    if not settings.SMART_AB_CONTACT:
        raise ImproperlyConfigured("SMART_AB_CONTACT: say who runs the study and how to reach them.")


def create_tutor(group, domain):
    from django.utils.module_loading import import_string

    path = TUTORS[group]
    if path is None:
        raise ImproperlyConfigured(f"Group {group!r} has no tutor implemented.")
    return import_string(path)(domain=domain)


def participates(student):
    return enabled() and student.research_consent == Student.ACCEPTED and bool(student.experiment_group)


def group_of(student):
    """The student's group in the experiment, or None if they don't take part."""
    return student.experiment_group if participates(student) else None


def _draw(stratum, position, group_list):
    """The group at `position` in the stratum's shuffled blocks."""
    size = BLOCK_SIZE_PER_GROUP * len(group_list)
    block, index = divmod(position, size)
    seed = hashlib.sha256(f"{settings.SECRET_KEY}|ab|{stratum}|{block}".encode()).hexdigest()
    sequence = [g for g in group_list for _ in range(BLOCK_SIZE_PER_GROUP)]
    random.Random(seed).shuffle(sequence)
    return sequence[index]


def accept(student, training_ok):
    """Records the acceptance and, the first time, draws the group and opens a new conversation."""
    with transaction.atomic():
        student = Student.objects.select_for_update().get(pk=student.pk)
        student.research_consent = Student.ACCEPTED
        student.research_training_ok = training_ok
        student.research_answered_at = timezone.now()
        if not student.research_code:
            student.research_code = _new_code()
        if not student.experiment_group:
            # Lock the stratum's already-drawn students so two simultaneous acceptances don't take the same position.
            already_drawn = list(
                Student.objects.select_for_update()
                .filter(schooling=student.schooling)
                .exclude(experiment_group="")
                .values_list("pk", flat=True)
            )
            student.experiment_group = _draw(student.schooling, len(already_drawn), groups())
            student.group_assigned_at = timezone.now()
            # The group's tutor must not get, as history, answers given by another tutor.
            Conversation.objects.create(student=student)
        student.save()
    return student


def decline(student):
    """Declining or leaving: back to the default tutor and out of the report. The group is kept (never redrawn)."""
    student.research_consent = Student.DECLINED
    student.research_training_ok = False
    student.research_answered_at = timezone.now()
    student.save(update_fields=["research_consent", "research_training_ok", "research_answered_at"])
    if student.experiment_group:
        Conversation.objects.create(student=student)
    return student


def _new_code():
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O or 1/I, to copy on paper
    while True:
        code = "".join(secrets.choice(alphabet) for _ in range(6))
        if not Student.objects.filter(research_code=code).exists():
            return code
