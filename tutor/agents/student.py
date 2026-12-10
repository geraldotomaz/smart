"""Student agent: keeps and reports the student's characteristics and performance."""

from tutor.models import Interaction, LearningState, Student

IQ_PER_LEARNING = 10


class StudentAgent:
    def act(self, perception, user, **data):
        if perception == "report_student_level":
            return self.find_student(user).schooling

        if perception == "report_student_state":
            return self.find_student(user).state.name

        if perception == "report_student_data":
            return self.find_student(user)

        if perception == "record_learning":
            return self.record_feedback(user, learned=True, **data)

        if perception == "record_not_learning":
            return self.record_feedback(user, learned=False, **data)

        if perception == "record_quiz":
            return self.record_quiz(user, **data)

        if perception == "record_interaction":
            return Interaction.objects.create(student=self.find_student(user), **data)

        raise ValueError(f"Unknown perception: {perception}")

    def find_student(self, user):
        """Finds the student model; creates a new one if it doesn't exist yet."""
        student = Student.objects.select_related("state").filter(user=user).first()
        if student is None:
            state, _ = LearningState.objects.get_or_create(name=LearningState.NEUTRAL)
            student = Student.objects.create(
                user=user,
                name=user.get_full_name() or user.get_username(),
                schooling=Student.HIGH_SCHOOL,
                iq=0,
                state=state,
            )
        return student

    def record_quiz(self, user, interaction, correct, questions, iq):
        """IQ from the correct answers, and memory of the concept from the score."""
        from tutor import concepts

        student = self.find_student(user)
        student.iq += iq
        student.save(update_fields=["iq"])
        concepts.update(student, interaction.concept, correct=correct, questions=questions)
        return student

    def record_feedback(self, user, learned, interaction=None, iq=IQ_PER_LEARNING):
        """Updates state, IQ and, if the question has a concept, the student's memory of it."""
        from tutor import concepts

        student = self.find_student(user)
        state_name = LearningState.LEARNING if learned else LearningState.NOT_LEARNING
        student.state, _ = LearningState.objects.get_or_create(name=state_name)
        if learned:
            student.iq += iq
        student.save()
        if interaction is not None:
            interaction.result = Interaction.LEARNED if learned else Interaction.NOT_LEARNED
            interaction.save(update_fields=["result"])
            concepts.update(student, interaction.concept, learned=int(learned), not_learned=int(not learned))
        return student
