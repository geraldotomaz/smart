from django.db import migrations, models


def preencher_chave(apps, schema_editor):
    from tutorinteligente.models import normalizar

    Conceito = apps.get_model("tutorinteligente", "Conceito")
    for conceito in Conceito.objects.all():
        conceito.chave = normalizar(conceito.nome)
        conceito.save(update_fields=["chave"])


class Migration(migrations.Migration):
    dependencies = [("tutorinteligente", "0005_modelo_do_aluno")]

    operations = [
        migrations.AlterField(model_name="conceito", name="nome",
                              field=models.CharField(max_length=60, verbose_name="Nome")),
        migrations.AddField(model_name="conceito", name="chave",
                            field=models.CharField(max_length=60, default="", editable=False)),
        migrations.RunPython(preencher_chave, migrations.RunPython.noop),
        migrations.AlterField(model_name="conceito", name="chave",
                              field=models.CharField(max_length=60, unique=True, editable=False)),
    ]
