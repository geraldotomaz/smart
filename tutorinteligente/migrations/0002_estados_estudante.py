from django.db import migrations

ESTADOS = [
    ("Neutro", "Aluno recém-cadastrado ou sem feedback recente."),
    ("Aprendendo", "O aluno indicou que aprendeu o último conteúdo."),
    ("Nao_Aprendendo", "O aluno indicou que não aprendeu; o tutor simplifica o conteúdo."),
]


def criar_estados(apps, schema_editor):
    Estado = apps.get_model("tutorinteligente", "Estudante_Estado")
    for nome, descricao in ESTADOS:
        Estado.objects.get_or_create(nome=nome, defaults={"descricao": descricao})


class Migration(migrations.Migration):
    dependencies = [("tutorinteligente", "0001_inicial")]
    operations = [migrations.RunPython(criar_estados, migrations.RunPython.noop)]
