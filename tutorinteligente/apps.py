from django.apps import AppConfig


class TutorInteligenteConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "tutorinteligente"
    verbose_name = "Sistema Tutor Inteligente"

    def ready(self):
        from tutorinteligente import experimento

        experimento.validar()  # configuração do A/B inválida não sobe
