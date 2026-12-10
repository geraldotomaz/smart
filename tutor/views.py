import json
import logging
import queue
import threading

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, connections, transaction
from django.http import HttpResponseBadRequest, StreamingHttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.utils import timezone
from django.views.decorators.http import require_POST

from tutor import concepts, experiment, quiz
from tutor.agents.student import IQ_PER_LEARNING
from tutor.agents.tutor import Tutor
from tutor.forms import SignupForm
from tutor.materials import InvalidMaterial, save_material
from tutor.models import Conversation, Interaction, Material, Quiz, StudentKnowledge, TeachingObject

logger = logging.getLogger(__name__)

AI_UNAVAILABLE = "The AI tutor is unavailable right now. Showing content from the knowledge base."


# Environment (Interface agent): the student asks questions and receives teaching objects.
@login_required
def home(request):
    if settings.SMART_LLM_ENABLED:
        return _chat(request)
    tutor = Tutor()
    context = {"student": tutor.act("student_entered", request.user)}

    if request.method == "POST":
        question = request.POST.get("question", "").strip()
        if question:
            context["question"] = question
            context["answer"] = tutor.act("student_asked", request.user, question)
            context["chunks"] = tutor.chunks
            context["interaction"] = tutor.interaction
            _warn_ai_failure(request, tutor)
    return render(request, "index.html", _with_shown_objects(context))


def _with_shown_objects(context):
    """Ids of the teaching objects shown, so "I didn't learn it" doesn't repeat them."""
    answer = context.get("answer") or []
    objects = getattr(answer, "objects", answer)
    context["shown_objects"] = [o.id for o in objects]
    return context


# Chat (phase 5): with AI, the environment becomes a conversation with history.
def _current_conversation(student, create=False):
    conversation = student.conversations.first()
    if conversation is None and create:
        conversation = Conversation.objects.create(student=student)
    return conversation


def _prepare(turn, last=False):
    """Attaches what the template needs (classic-mode objects, whether it is the last turn)."""
    ids = turn.details.get("objects") or []
    by_id = {o.id: o for o in TeachingObject.objects.filter(id__in=ids)}
    turn.object_list = [by_id[i] for i in ids if i in by_id]
    turn.last = last
    return turn


def _chat(request, tutor=None):
    tutor = tutor or Tutor()
    student = tutor.act("student_entered", request.user)
    if request.method == "POST" and request.resolver_match.url_name == "home":
        question = request.POST.get("question", "").strip()
        if question:
            tutor.act("student_asked", request.user, question, conversation=_current_conversation(student, create=True))
            _warn_ai_failure(request, tutor)
    conversation = _current_conversation(student)
    turns = list(conversation.turns.select_related("quiz").order_by("created_at")) if conversation else []
    for i, turn in enumerate(turns):
        _prepare(turn, last=i == len(turns) - 1)
    return render(
        request,
        "chat.html",
        {
            "student": tutor.act("student_entered", request.user),
            "turns": turns,
            "research_invite": experiment.enabled() and not student.research_consent,
        },
    )


@login_required
@require_POST
def chat_new(request):
    Conversation.objects.create(student=Tutor().act("student_entered", request.user))
    return redirect("home")


@login_required
@require_POST
def chat_send(request):
    """Answers in the chat as the text arrives (Server-Sent Events).

    The tutor runs in a thread and puts the text on a queue as it arrives; this response relays the queue to
    the browser. At the end, it sends the turn already formatted by the server (with citations and sources),
    which replaces the provisional text.
    """
    if not settings.SMART_LLM_ENABLED:
        return HttpResponseBadRequest("The streaming chat needs the AI tutor.")
    question = request.POST.get("question", "").strip()[:500]
    if not question:
        return HttpResponseBadRequest("Empty question.")
    didnt_understand = request.POST.get("didnt_understand") == "1"
    previous = _student_interaction(request) if didnt_understand else None
    seen = [int(i) for i in request.POST.getlist("seen_object") if i.isdigit()]
    events = queue.Queue()

    def work():
        try:
            tutor = Tutor()
            student = tutor.act("student_entered", request.user)
            conversation = (
                previous.conversation
                if previous and previous.conversation_id
                else _current_conversation(student, create=True)
            )
            on_event = lambda kind, data: events.put((kind, data))  # noqa: E731
            if didnt_understand:
                tutor.act(
                    "student_didnt_learn",
                    request.user,
                    question,
                    seen_objects=seen,
                    interaction=previous,
                    conversation=conversation,
                    on_event=on_event,
                )
            else:
                tutor.act("student_asked", request.user, question, conversation=conversation, on_event=on_event)
            html = render_to_string("_turn.html", {"turn": _prepare(tutor.interaction, last=True)}, request)
            events.put(("end", {"html": html, "warning": AI_UNAVAILABLE if tutor.ai_failed else ""}))
        except Exception:
            logger.exception("Chat failure")
            events.put(("error", {"message": "Something went wrong while answering. Try again."}))
        finally:
            connections.close_all()  # the thread has its own database connections
            events.put(None)

    threading.Thread(target=work, daemon=True).start()

    def stream():
        yield ": connected\n\n"
        while True:
            try:
                item = events.get(timeout=settings.SMART_LLM_TIMEOUT * settings.SMART_LLM_MAX_ITERATIONS)
            except queue.Empty:
                yield _sse("error", {"message": "The tutor took too long. Try again."})
                return
            if item is None:
                return
            yield _sse(*item)

    response = StreamingHttpResponse(stream(), content_type="text/event-stream")
    response["Cache-Control"] = "no-cache"
    response["X-Accel-Buffering"] = "no"  # proxies such as nginx must not hold the events back
    return response


def _sse(kind, data):
    return f"event: {kind}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _warn_ai_failure(request, tutor):
    if tutor.ai_failed:
        messages.warning(request, AI_UNAVAILABLE)


@login_required
@require_POST
def learned(request):
    interaction = _student_interaction(request)
    # With AI: IQ comes from the quiz's correct answers. Without AI (or if it fails): +10, as in 2013.
    if interaction is not None and interaction.with_ai and settings.SMART_LLM_ENABLED:
        quiz_obj = Quiz.objects.filter(interaction=interaction).first()
        if quiz_obj is None:
            try:
                questions = quiz.generate(interaction)
                with transaction.atomic():
                    quiz_obj = Quiz.objects.create(
                        interaction=interaction, questions=questions, generated_from=quiz.origin(interaction)
                    )
            except quiz.QuizUnavailable as error:
                logger.warning("Quiz unavailable: %s", error)
            except IntegrityError:  # double click: the other request created it first
                quiz_obj = Quiz.objects.get(interaction=interaction)
        if quiz_obj is not None:
            if interaction.result != Interaction.LEARNED:
                Tutor().act("student_learned", request.user, interaction=interaction, iq=0)
            return redirect("quiz", quiz_id=quiz_obj.id)
    Tutor().act("student_learned", request.user, interaction=interaction)
    messages.success(request, f"Well done! You earned {IQ_PER_LEARNING} IQ points.")
    return redirect("home")


@login_required
def quiz_view(request, quiz_id):
    quiz_obj = get_object_or_404(Quiz, id=quiz_id, interaction__student__user=request.user)
    if request.method == "POST" and quiz_obj.answered_at is None:
        choices = []
        for i in range(len(quiz_obj.questions)):
            value = request.POST.get(f"q{i}", "")
            choices.append(int(value) if value.isdigit() else None)
        correct, _ = quiz.grade(quiz_obj.questions, choices)
        iq = correct * settings.SMART_IQ_PER_CORRECT
        with transaction.atomic():
            # Only the first answer counts (avoids double IQ from a double click or "back").
            answered = Quiz.objects.filter(id=quiz_obj.id, answered_at__isnull=True).update(
                answers=choices, correct=correct, iq_gained=iq, answered_at=timezone.now()
            )
            if answered:
                Tutor().student_agent.act(
                    "record_quiz",
                    request.user,
                    interaction=quiz_obj.interaction,
                    correct=correct,
                    questions=len(quiz_obj.questions),
                    iq=iq,
                )
        return redirect("quiz", quiz_id=quiz_obj.id)

    context = {
        "quiz": quiz_obj,
        "interaction": quiz_obj.interaction,
        "student": Tutor().act("student_entered", request.user),
    }
    if quiz_obj.answered_at:
        _, context["details"] = quiz.grade(quiz_obj.questions, quiz_obj.answers)
        if quiz_obj.correct * 2 < len(quiz_obj.questions):
            # Got most of them wrong: go back to the prerequisite the student hasn't mastered yet.
            context["review"] = concepts.prerequisites_to_review(context["student"], quiz_obj.interaction.concept)
    return render(request, "quiz.html", context)


def _student_interaction(request):
    """The question the feedback refers to; filtered by owner."""
    id_ = request.POST.get("interaction", "")
    if not id_.isdigit():
        return None
    return Interaction.objects.filter(id=int(id_), student__user=request.user).first()


@login_required
@require_POST
def didnt_learn(request):
    tutor = Tutor()
    question = request.POST.get("question", "").strip()
    seen = [int(i) for i in request.POST.getlist("seen_object") if i.isdigit()]
    previous = _student_interaction(request)
    if settings.SMART_LLM_ENABLED:
        # In the chat, the new explanation comes in as one more turn of the same conversation.
        student = tutor.act("student_entered", request.user)
        conversation = (
            previous.conversation if previous and previous.conversation_id else _current_conversation(student, True)
        )
        tutor.act(
            "student_didnt_learn",
            request.user,
            question,
            seen_objects=seen,
            interaction=previous,
            conversation=conversation,
        )
        _warn_ai_failure(request, tutor)
        return _chat(request, tutor)
    answer = tutor.act("student_didnt_learn", request.user, question, seen_objects=seen, interaction=previous)
    _warn_ai_failure(request, tutor)
    if answer:
        messages.info(request, "No problem! Let's try another explanation.")
    context = {
        "student": tutor.act("student_entered", request.user),
        "question": question,
        "answer": answer,
        "seen_objects": seen,
        "chunks": tutor.chunks,
        "interaction": tutor.interaction,
    }
    return render(request, "index.html", _with_shown_objects(context))


# "My materials": the student uploads files that the tutor uses as its first source.
@login_required
def my_materials(request):
    student = Tutor().act("student_entered", request.user)
    if request.method == "POST":
        uploaded = request.FILES.get("file")
        if uploaded is None:
            messages.warning(request, "Choose a file to upload.")
        else:
            try:
                material = save_material(student, uploaded)
            except InvalidMaterial as error:
                messages.warning(request, str(error))
            else:
                messages.success(
                    request,
                    f"{material.file_name} uploaded ({material.pages.count()} "
                    f"{'pages' if material.kind == Material.PDF else 'chunks'}).",
                )
        return redirect("my_materials")
    return render(
        request,
        "materials.html",
        {
            "student": student,
            "materials": student.materials.all(),
            "max_files": settings.SMART_MATERIALS_MAX_FILES,
            "max_mb": settings.SMART_MATERIAL_MAX_BYTES // (1024 * 1024),
            "max_pages": settings.SMART_MATERIAL_MAX_PAGES,
            "ai_enabled": settings.SMART_LLM_ENABLED,
        },
    )


@login_required
@require_POST
def delete_material(request, material_id):
    # Filtering by owner ensures a student can't delete another student's material.
    material = get_object_or_404(Material, id=material_id, student__user=request.user)
    name = material.file_name
    # The text used in answers lives in Interaction.sources_text: delete those copies too.
    Interaction.objects.filter(student=material.student, sources_text__contains=f"(material:{material.id}#").update(
        sources_text=""
    )
    material.delete()
    messages.success(request, f"{name} deleted.")
    return redirect("my_materials")


@login_required
def progress(request):
    """The student's progress report (one of the goals of the 2013 project)."""
    student = Tutor().act("student_entered", request.user)
    interactions = student.interactions.select_related("concept", "quiz")
    quizzes = [i.quiz for i in interactions if hasattr(i, "quiz") and i.quiz.answered_at]
    knowledge = list(student.knowledge.select_related("concept"))
    return render(
        request,
        "progress.html",
        {
            "student": student,
            "interactions": interactions[:50],
            "total": interactions.count(),
            "learned": interactions.filter(result=Interaction.LEARNED).count(),
            "not_learned": interactions.filter(result=Interaction.NOT_LEARNED).count(),
            "correct": sum(q.correct for q in quizzes),
            "questions": sum(len(q.questions) for q in quizzes),
            "mastered": [k for k in knowledge if k.status == StudentKnowledge.MASTERED],
            "struggling": [k for k in knowledge if k.status == StudentKnowledge.STRUGGLING],
            "studying": [k for k in knowledge if k.status == StudentKnowledge.STUDYING],
            "research_enabled": experiment.enabled(),
        },
    )


@login_required
@require_POST
def delete_history(request):
    student = Tutor().act("student_entered", request.user)
    student.interactions.all().delete()
    student.knowledge.all().delete()
    messages.success(request, "Your history and your study memory were deleted.")
    return redirect("progress")


@login_required
def research(request):
    """The A/B experiment's consent form: accept, decline or leave."""
    if not experiment.enabled():
        return redirect("home")
    student = Tutor().act("student_entered", request.user)
    if request.method == "POST":
        if request.POST.get("decision") == "accept":
            experiment.accept(student, training_ok=request.POST.get("training") == "yes")
            messages.success(request, "Thank you! You are taking part in the study.")
        else:
            experiment.decline(student)
            messages.success(
                request, "All set: you are not taking part in the study. The tutor stays the same for you."
            )
        return redirect("progress")
    return render(request, "research.html", {"student": student, "contact": settings.SMART_AB_CONTACT})


def how_it_works(request):
    return render(request, "how_it_works.html")


def about(request):
    return render(request, "about.html")


def signup(request):
    form = SignupForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        student = Tutor().act("student_entered", user)
        student.schooling = form.cleaned_data["schooling"]
        student.save(update_fields=["schooling"])
        login(request, user)
        return redirect("home")
    return render(request, "signup.html", {"form": form})
