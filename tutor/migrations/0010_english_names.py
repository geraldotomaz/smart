"""Renames models, fields, tables, columns and stored values from Portuguese to English.

Written by hand: `makemigrations` would read the renames as "delete and create", which drops data. Every
operation here is a rename, so existing rows are kept. The labels, choices and options that follow from the
new models are in 0011.
"""

import django.db.models.deletion
from django.db import migrations, models

MODELS = [
    ("Estudante_Estado", "LearningState"),
    ("Estudante", "Student"),
    ("Objeto_Ensino", "TeachingObject"),
    ("PaginaMaterial", "MaterialPage"),
    ("TrechoMaterial", "MaterialChunk"),
    ("Conceito", "Concept"),
    ("PreRequisito", "Prerequisite"),
    ("Conversa", "Conversation"),
    ("Interacao", "Interaction"),
    ("ConhecimentoAluno", "StudentKnowledge"),
    ("Avaliacao", "Quiz"),
]

FIELDS = {
    "learningstate": [("nome", "name"), ("descricao", "description")],
    "student": [
        ("usuario", "user"),
        ("nome", "name"),
        ("escolaridade", "schooling"),
        ("qi", "iq"),
        ("estado", "state"),
        ("pesquisa_consentimento", "research_consent"),
        ("pesquisa_treino", "research_training_ok"),
        ("pesquisa_respondida_em", "research_answered_at"),
        ("pesquisa_codigo", "research_code"),
        ("grupo_experimento", "experiment_group"),
        ("grupo_atribuido_em", "group_assigned_at"),
    ],
    "teachingobject": [
        ("titulo", "title"),
        ("introducao", "introduction"),
        ("conteudo", "content"),
        ("nivel", "level"),
        ("fonte", "source"),
    ],
    "material": [
        ("estudante", "student"),
        ("nome_arquivo", "file_name"),
        ("tipo", "kind"),
        ("caracteres", "characters"),
        ("criado_em", "created_at"),
    ],
    "materialpage": [("numero", "number"), ("texto", "text"), ("texto_normalizado", "normalized_text")],
    "materialchunk": [
        ("pagina", "page"),
        ("ordem", "position"),
        ("texto", "text"),
        ("contexto", "context"),
        ("modelo_embedding", "embedding_model"),
    ],
    "concept": [("nome", "name"), ("chave", "key"), ("prerequisitos", "prerequisites")],
    "prerequisite": [("conceito", "concept"), ("requisito", "requirement"), ("origem", "origin")],
    "conversation": [("estudante", "student"), ("criada_em", "created_at")],
    "interaction": [
        ("estudante", "student"),
        ("pergunta", "question"),
        ("com_ia", "with_ai"),
        ("nao_entendeu", "didnt_understand"),
        ("explicacao", "explanation"),
        ("fontes_texto", "sources_text"),
        ("conceito", "concept"),
        ("resultado", "result"),
        ("conversa", "conversation"),
        ("detalhes", "details"),
        ("criado_em", "created_at"),
    ],
    "studentknowledge": [
        ("estudante", "student"),
        ("conceito", "concept"),
        ("aprendi", "learned"),
        ("nao_aprendi", "not_learned"),
        ("acertos", "correct"),
        ("questoes", "questions"),
        ("atualizado_em", "updated_at"),
    ],
    "quiz": [
        ("interacao", "interaction"),
        ("perguntas", "questions"),
        ("gerada_de", "generated_from"),
        ("respostas", "answers"),
        ("acertos", "correct"),
        ("qi_ganho", "iq_gained"),
        ("criada_em", "created_at"),
        ("respondida_em", "answered_at"),
    ],
}

TABLES = {
    "learningstate": "learning_state",
    "student": "student",
    "teachingobject": "teaching_object",
    "material": "material",
    "materialpage": "material_page",
    "materialchunk": "material_chunk",
    "concept": "concept",
    "prerequisite": "prerequisite",
    "conversation": "conversation",
    "interaction": "interaction",
    "studentknowledge": "student_knowledge",
    "quiz": "quiz",
}

# Stored values: (model, field) -> {old: new}
VALUES = {
    ("LearningState", "name"): {"Neutro": "neutral", "Aprendendo": "learning", "Nao_Aprendendo": "not_learning"},
    ("Student", "schooling"): {"Medio": "high_school", "Superior": "college"},
    ("Student", "research_consent"): {"sim": "yes", "nao": "no"},
    ("Prerequisite", "origin"): {"professor": "teacher", "ia": "ai"},
    ("Interaction", "tutor"): {"classico": "classic"},
    ("Interaction", "result"): {"aprendi": "learned", "nao_aprendi": "not_learned"},
    ("Quiz", "generated_from"): {"explicacao": "explanation", "fontes": "sources"},
}
STATE_DESCRIPTIONS = {
    "neutral": "A newly registered student, or one with no recent feedback.",
    "learning": "The student said they learned the last content.",
    "not_learning": "The student said they didn't learn it; the tutor simplifies the content.",
}

# Keys inside JSON fields: Interaction.details and Quiz.questions.
DETAILS_KEYS = {
    "modelo": "model",
    "fontes": "sources",
    "numero": "number",
    "titulo": "title",
    "eh_material": "is_material",
    "buscas": "searches",
    "rotulo": "label",
    "consulta": "query",
    "resultados": "results",
    "materiais_no_contexto": "materials_in_context",
    "recusada": "refused",
    "objetos": "objects",
    "trechos": "chunks",
    "texto": "text",
}
QUESTION_KEYS = {"enunciado": "stem", "alternativas": "options", "correta": "correct", "explicacao": "explanation"}


def _rename_keys(value, keys):
    if isinstance(value, dict):
        return {keys.get(k, k): _rename_keys(v, keys) for k, v in value.items()}
    if isinstance(value, list):
        return [_rename_keys(v, keys) for v in value]
    return value


def _convert(apps, values, details_keys, question_keys, descriptions):
    for (model_name, field), mapping in values.items():
        model = apps.get_model("tutor", model_name)
        for old, new in mapping.items():
            model.objects.filter(**{field: old}).order_by().update(**{field: new})
    State = apps.get_model("tutor", "LearningState")
    for name, description in descriptions.items():
        State.objects.filter(name=name).order_by().update(description=description)
    Interaction = apps.get_model("tutor", "Interaction")
    # order_by("id"): the historical model options still order by the old field names until 0011.
    for row in Interaction.objects.exclude(details={}).only("id", "details").order_by("id"):
        new = _rename_keys(row.details, details_keys)
        if new != row.details:
            Interaction.objects.filter(id=row.id).update(details=new)
    Quiz = apps.get_model("tutor", "Quiz")
    for row in Quiz.objects.only("id", "questions").order_by("id"):
        new = _rename_keys(row.questions, question_keys)
        if new != row.questions:
            Quiz.objects.filter(id=row.id).update(questions=new)


def _rename_content_types(apps, pairs):
    ContentType = apps.get_model("contenttypes", "ContentType")
    for old, new in pairs:
        ContentType.objects.filter(app_label="tutor", model=old.lower()).update(model=new.lower())


def rename_content_types(apps, schema_editor):
    _rename_content_types(apps, MODELS)


def unrename_content_types(apps, schema_editor):
    _rename_content_types(apps, [(new, old) for old, new in MODELS])


def forwards(apps, schema_editor):
    _convert(apps, VALUES, DETAILS_KEYS, QUESTION_KEYS, STATE_DESCRIPTIONS)


def backwards(apps, schema_editor):
    inverse = {key: {new: old for old, new in mapping.items()} for key, mapping in VALUES.items()}
    _convert(
        apps,
        inverse,
        {v: k for k, v in DETAILS_KEYS.items()},
        {v: k for k, v in QUESTION_KEYS.items()},
        {},
    )


class Migration(migrations.Migration):
    dependencies = [
        ("tutor", "0009_quiz_generated_from"),
        ("contenttypes", "0002_remove_content_type_name"),
    ]

    operations = [
        # The tables have explicit names (db_table), so a model rename changes nothing in the database: only the
        # state. Doing it in the state alone also avoids Django's reverse RenameModel, which fails when several
        # related models are renamed in the same migration. The tables themselves are renamed below.
        migrations.SeparateDatabaseAndState(
            state_operations=[migrations.RenameModel(old_name=old, new_name=new) for old, new in MODELS]
        ),
        migrations.RunPython(rename_content_types, unrename_content_types),
        *[
            migrations.RenameField(model_name=model, old_name=old, new_name=new)
            for model, pairs in FIELDS.items()
            for old, new in pairs
        ],
        *[migrations.AlterModelTable(name=model, table=table) for model, table in TABLES.items()],
        migrations.AlterField(
            model_name="student",
            name="state",
            field=models.ForeignKey(
                db_column="state_id",
                on_delete=django.db.models.deletion.PROTECT,
                to="tutor.learningstate",
                verbose_name="Learning state",
            ),
        ),
        migrations.AlterField(
            model_name="quiz",
            name="generated_from",
            field=models.CharField(default="explanation", max_length=11),
        ),
        migrations.RunPython(forwards, backwards),
    ]
