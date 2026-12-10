import unicodedata

from django.db import migrations, models


def _normalize(text):
    # A frozen copy of tutor.models.normalize: migrations must not depend on code that may change.
    text = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in text if not unicodedata.combining(c))


def fill_key(apps, schema_editor):
    Concept = apps.get_model("tutor", "Conceito")
    for concept in Concept.objects.all():
        concept.chave = _normalize(concept.nome)
        concept.save(update_fields=["chave"])


class Migration(migrations.Migration):
    dependencies = [("tutor", "0005_student_model")]

    operations = [
        migrations.AlterField(model_name="conceito", name="nome",
                              field=models.CharField(max_length=60, verbose_name="Nome")),
        migrations.AddField(model_name="conceito", name="chave",
                            field=models.CharField(max_length=60, default="", editable=False)),
        migrations.RunPython(fill_key, migrations.RunPython.noop),
        migrations.AlterField(model_name="conceito", name="chave",
                              field=models.CharField(max_length=60, unique=True, editable=False)),
    ]
