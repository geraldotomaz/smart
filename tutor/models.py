import unicodedata

from django.conf import settings
from django.db import models


def normalize(text):
    """Lowercase and without accents, to compare keywords."""
    text = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in text if not unicodedata.combining(c))


class LearningState(models.Model):
    """The student's learning state: neutral, learning or not learning."""

    NEUTRAL = "neutral"
    LEARNING = "learning"
    NOT_LEARNING = "not_learning"

    name = models.CharField(max_length=20, unique=True, verbose_name="Name")
    description = models.TextField(blank=True, verbose_name="Description")

    class Meta:
        db_table = "learning_state"
        verbose_name = "Learning state"
        verbose_name_plural = "Learning states"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Student(models.Model):
    """The student model (Student module). In 2013 it was tied to the Facebook id."""

    HIGH_SCHOOL = "high_school"
    COLLEGE = "college"
    SCHOOLING = [(HIGH_SCHOOL, "High school"), (COLLEGE, "College")]

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="student")
    name = models.CharField(max_length=150, verbose_name="Name")
    schooling = models.CharField(max_length=100, choices=SCHOOLING, default=HIGH_SCHOOL, verbose_name="Schooling")
    iq = models.IntegerField(default=0, verbose_name="IQ")
    state = models.ForeignKey(
        LearningState,
        on_delete=models.PROTECT,
        db_column="state_id",
        verbose_name="Learning state",
    )

    # A/B experiment (tutor/experiment.py).
    NOT_ANSWERED, ACCEPTED, DECLINED = "", "yes", "no"
    CONSENTS = [(NOT_ANSWERED, "Not answered"), (ACCEPTED, "Accepted"), (DECLINED, "Declined or left")]
    research_consent = models.CharField(
        max_length=3, choices=CONSENTS, blank=True, default=NOT_ANSWERED, verbose_name="Research"
    )
    research_training_ok = models.BooleanField(default=False, verbose_name="Allows use for training")
    research_answered_at = models.DateTimeField(null=True, blank=True)
    # Pseudonymous code: links the report to the teacher's tests without using the name.
    research_code = models.CharField(max_length=6, unique=True, null=True, blank=True, editable=False)
    experiment_group = models.CharField(max_length=20, blank=True, editable=False)
    group_assigned_at = models.DateTimeField(null=True, blank=True, editable=False)

    class Meta:
        db_table = "student"
        verbose_name = "Student"
        verbose_name_plural = "Students"
        ordering = ["name"]

    def __str__(self):
        return self.name


class TeachingObject(models.Model):
    """Content in the knowledge base (Domain module).

    level 1 = high school, level 2 = college.
    """

    title = models.CharField(max_length=255, verbose_name="Title")
    introduction = models.TextField(blank=True, verbose_name="Introduction")
    content = models.TextField(blank=True, verbose_name="Content")
    tags = models.TextField(blank=True, verbose_name="Tags")
    level = models.PositiveSmallIntegerField(default=1, verbose_name="Level")
    source = models.URLField(max_length=500, blank=True, verbose_name="Source")

    class Meta:
        db_table = "teaching_object"
        verbose_name = "Teaching object"
        verbose_name_plural = "Teaching objects"
        ordering = ["title"]

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        self.tags = normalize(self.tags)
        super().save(*args, **kwargs)


class Material(models.Model):
    """A file the student uploaded ("My materials"). Only the text is kept, never the file."""

    PDF, TXT, MD = "pdf", "txt", "md"
    KINDS = [(PDF, "PDF"), (TXT, "Text"), (MD, "Markdown")]

    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="materials")
    file_name = models.CharField(max_length=255, verbose_name="File")
    kind = models.CharField(max_length=3, choices=KINDS, verbose_name="Kind")
    characters = models.PositiveIntegerField(default=0, verbose_name="Characters")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Uploaded at")

    class Meta:
        db_table = "material"
        verbose_name = "Student material"
        verbose_name_plural = "Student materials"
        ordering = ["-created_at"]

    def __str__(self):
        return self.file_name

    @property
    def unit(self):
        """A PDF has pages; text is split into chunks."""
        return "p." if self.kind == self.PDF else "chunk"


class MaterialPage(models.Model):
    """One page (PDF) or chunk (text) of a material, for search and citation."""

    material = models.ForeignKey(Material, on_delete=models.CASCADE, related_name="pages")
    number = models.PositiveIntegerField()
    text = models.TextField()
    normalized_text = models.TextField(editable=False)

    class Meta:
        db_table = "material_page"
        ordering = ["material", "number"]

    def __str__(self):
        return self.label

    def save(self, *args, **kwargs):
        # Accent-insensitive search: "fotossintese" finds "fotossíntese".
        self.normalized_text = normalize(self.text)
        super().save(*args, **kwargs)

    @property
    def label(self):
        return f"{self.material.file_name}, {self.material.unit} {self.number}"

    @property
    def source(self):
        return f"material:{self.material_id}#{self.number}"


class MaterialChunk(models.Model):
    """A piece of a page (about 1000 characters): the unit of search.

    `context` is the sentence that places the chunk within the document (Contextual Retrieval);
    `tokens` keeps the normalized words of context + text, for BM25.
    """

    page = models.ForeignKey(MaterialPage, on_delete=models.CASCADE, related_name="chunks")
    position = models.PositiveIntegerField()
    text = models.TextField()
    context = models.TextField(blank=True)
    tokens = models.TextField(blank=True, editable=False)
    embedding = models.BinaryField(null=True, editable=False)
    embedding_model = models.CharField(max_length=200, blank=True, editable=False)

    class Meta:
        db_table = "material_chunk"
        ordering = ["page", "position"]

    def __str__(self):
        return f"{self.page.label} #{self.position}"

    def save(self, *args, **kwargs):
        from tutor.search import tokenize

        self.tokens = " ".join(tokenize(self.indexed_text))
        super().save(*args, **kwargs)

    @property
    def label(self):
        return self.page.label

    @property
    def indexed_text(self):
        return f"{self.context}\n\n{self.text}" if self.context else self.text


class Concept(models.Model):
    """A node in the prerequisite graph ("limit" comes before "derivative").

    The graph is shared by all students. Teachers edit it in the admin;
    the AI also proposes concepts and prerequisites (origin "ai").
    """

    name = models.CharField(max_length=60, verbose_name="Name")
    key = models.CharField(max_length=60, unique=True, editable=False)  # name without accents, for comparing
    prerequisites = models.ManyToManyField(
        "self",
        through="Prerequisite",
        through_fields=("concept", "requirement"),
        symmetrical=False,
        related_name="dependents",
        blank=True,
        verbose_name="Prerequisites",
    )

    class Meta:
        db_table = "concept"
        ordering = ["name"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        self.key = normalize(self.name)
        super().save(*args, **kwargs)


class Prerequisite(models.Model):
    TEACHER, AI = "teacher", "ai"
    ORIGINS = [(TEACHER, "Teacher"), (AI, "AI")]

    concept = models.ForeignKey(Concept, on_delete=models.CASCADE, related_name="requirement_edges")
    requirement = models.ForeignKey(Concept, on_delete=models.CASCADE, related_name="dependent_edges")
    origin = models.CharField(max_length=10, choices=ORIGINS, default=TEACHER)

    class Meta:
        db_table = "prerequisite"
        unique_together = [("concept", "requirement")]
        verbose_name = "Prerequisite"

    def __str__(self):
        return f"{self.requirement} -> {self.concept}"


class Conversation(models.Model):
    """A sequence of questions in the chat; the tutor gets the latest exchanges as history."""

    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="conversations")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "conversation"
        ordering = ["-created_at"]

    def __str__(self):
        return f"Conversation {self.id} of {self.student}"


class Interaction(models.Model):
    """History: each question from the student, the answer and what they thought of it."""

    LEARNED, NOT_LEARNED = "learned", "not_learned"
    RESULTS = [(LEARNED, "I learned it"), (NOT_LEARNED, "I didn't learn it")]

    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="interactions")
    question = models.CharField(max_length=500)
    with_ai = models.BooleanField(default=False)  # a language model (Claude or local) answered
    tutor = models.CharField(max_length=20, blank=True)  # who answered: claude, local or classic
    didnt_understand = models.BooleanField(default=False)
    explanation = models.TextField(blank=True)
    sources_text = models.TextField(blank=True)  # texts the tutor used, to generate the quiz
    concept = models.ForeignKey(Concept, null=True, blank=True, on_delete=models.SET_NULL)
    result = models.CharField(max_length=12, choices=RESULTS, blank=True)
    conversation = models.ForeignKey(
        Conversation, null=True, blank=True, on_delete=models.CASCADE, related_name="turns"
    )
    # To show the answer again in the chat: sources, searches, classic-mode objects...
    details = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "interaction"
        ordering = ["-created_at"]

    def __str__(self):
        return self.question


class StudentKnowledge(models.Model):
    """The student's memory about a concept: what they have mastered and where they struggle."""

    MASTERED, STRUGGLING, STUDYING = "mastered", "struggling", "studying"

    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="knowledge")
    concept = models.ForeignKey(Concept, on_delete=models.CASCADE)
    learned = models.PositiveIntegerField(default=0)
    not_learned = models.PositiveIntegerField(default=0)
    correct = models.PositiveIntegerField(default=0)
    questions = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "student_knowledge"
        unique_together = [("student", "concept")]
        ordering = ["-updated_at"]

    def __str__(self):
        return f"{self.student}: {self.concept} ({self.status})"

    @property
    def status(self):
        """'mastered', 'struggling' or 'studying'."""
        if self.questions:
            rate = self.correct / self.questions
            if rate >= 0.7:
                return self.MASTERED
            if rate < 0.5:
                return self.STRUGGLING
            return self.STUDYING
        if self.not_learned > self.learned:
            return self.STRUGGLING
        return self.STUDYING


class Quiz(models.Model):
    """Multiple-choice questions generated after "I learned it". The right answers live only here."""

    interaction = models.OneToOneField(Interaction, on_delete=models.CASCADE, related_name="quiz")
    questions = models.JSONField()
    # "explanation" (default) or "sources" (A/B experiment: independent of the tutor's text).
    generated_from = models.CharField(max_length=11, default="explanation")
    answers = models.JSONField(null=True, blank=True)
    correct = models.PositiveIntegerField(default=0)
    iq_gained = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    answered_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "quiz"
        verbose_name_plural = "Quizzes"

    def __str__(self):
        return f"Quiz for {self.interaction}"
