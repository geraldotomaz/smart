"""The prerequisite graph and the student's memory per concept (phase 4).

The graph is shared: a teacher edits it in the admin and the AI proposes concepts and prerequisites from the
questions. That's why everything that goes in is cleaned (short name, letters only), and edges that would
create a cycle are refused.
"""

import re

from django.db import IntegrityError, transaction
from django.db.models import F

from tutor.models import Concept, Prerequisite, StudentKnowledge, normalize

MAX_WORDS = 6


def clean_name(name):
    """An acceptable concept name, or None: lowercase, letters/spaces/hyphens, up to 60 characters."""
    name = re.sub(r"[^\w\s-]|\d|_", " ", (name or "").lower())
    name = re.sub(r"\s+", " ", name).strip(" -")
    if not name or len(name) < 3 or len(name) > 60 or len(name.split()) > MAX_WORDS:
        return None
    return name


def get_or_create(name):
    name = clean_name(name)
    if name is None:
        return None
    key = normalize(name)
    concept = Concept.objects.filter(key=key).first()
    if concept is not None:
        return concept
    try:
        with transaction.atomic():
            return Concept.objects.create(name=name)
    except IntegrityError:  # another request created the same concept at the same time
        return Concept.objects.get(key=key)


def depends_on(concept, target):
    """True if `concept` already depends (directly or indirectly) on `target`."""
    seen, queue = set(), [concept.id]
    while queue:
        current = queue.pop()
        if current == target.id:
            return True
        if current in seen:
            continue
        seen.add(current)
        queue.extend(Prerequisite.objects.filter(concept_id=current).values_list("requirement_id", flat=True))
    return False


def add_prerequisite(concept, requirement, origin=Prerequisite.TEACHER):
    """Links requirement -> concept. Refuses self-loops and cycles. Returns True if the edge exists at the end."""
    if concept is None or requirement is None or concept.id == requirement.id:
        return False
    if depends_on(requirement, concept):  # the requirement already depends on the concept: it would be a cycle
        return False
    Prerequisite.objects.get_or_create(concept=concept, requirement=requirement, defaults={"origin": origin})
    return True


def identify(question):
    """Classic mode: the concept whose whole name appears in the question (the longest one)."""
    words = " ".join(re.findall(r"\w+", normalize(question or "")))
    text = f" {words} "
    found = [c for c in Concept.objects.all() if f" {c.key} " in text]
    return max(found, key=lambda c: len(c.key), default=None)


def update(student, concept, learned=0, not_learned=0, correct=0, questions=0):
    if concept is None:
        return None
    knowledge, _ = StudentKnowledge.objects.get_or_create(student=student, concept=concept)
    StudentKnowledge.objects.filter(id=knowledge.id).update(
        learned=F("learned") + learned,
        not_learned=F("not_learned") + not_learned,
        correct=F("correct") + correct,
        questions=F("questions") + questions,
    )
    knowledge.refresh_from_db()
    return knowledge


def prerequisites_to_review(student, concept):
    """Direct prerequisites the student hasn't mastered yet (struggles first)."""
    if concept is None:
        return []
    status = {k.concept_id: k.status for k in student.knowledge.all()}
    requirements = [r for r in concept.prerequisites.all() if status.get(r.id) != StudentKnowledge.MASTERED]
    return sorted(requirements, key=lambda r: status.get(r.id) != StudentKnowledge.STRUGGLING)


def memory_summary(student, limit=8):
    """One line for the tutor: what the student has mastered and where they struggle."""
    knowledge = list(student.knowledge.select_related("concept")[:40])
    mastered = [k.concept.name for k in knowledge if k.status == StudentKnowledge.MASTERED][:limit]
    struggling = [k.concept.name for k in knowledge if k.status == StudentKnowledge.STRUGGLING][:limit]
    parts = []
    if mastered:
        parts.append("has mastered: " + ", ".join(mastered))
    if struggling:
        parts.append("struggles with: " + ", ".join(struggling))
    return "; ".join(parts)
