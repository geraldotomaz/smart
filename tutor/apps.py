from django.apps import AppConfig


class TutorConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "tutor"
    verbose_name = "Intelligent Tutoring System"

    def ready(self):
        from tutor import experiment, legacy

        experiment.validate()  # an invalid A/B configuration doesn't start
        legacy.guard_migrate()  # a database from before the English rename must be upgraded first
