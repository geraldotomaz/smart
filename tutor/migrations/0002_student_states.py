"""Seeds the three learning states. Schema history: the Portuguese state names it creates are renamed to English
by 0010_english_names."""

from django.db import migrations

STATES = [
    ("Neutro", "A newly registered student, or one with no recent feedback."),
    ("Aprendendo", "The student said they learned the last content."),
    ("Nao_Aprendendo", "The student said they didn't learn it; the tutor simplifies the content."),
]


def create_states(apps, schema_editor):
    State = apps.get_model("tutor", "Estudante_Estado")
    for name, description in STATES:
        State.objects.get_or_create(nome=name, defaults={"descricao": description})


class Migration(migrations.Migration):
    dependencies = [("tutor", "0001_initial")]
    operations = [migrations.RunPython(create_states, migrations.RunPython.noop)]
