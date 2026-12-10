"""Upgrading databases created before the English rename (app label "tutorinteligente").

Until December 2026 the app was called `tutorinteligente`, and its migrations had Portuguese names.
Django records applied migrations by app label and name, so an old database would look unmigrated to the
renamed app. `upgrade()` relabels those records (and the content types) in one transaction; after it,
`migrate` applies 0010, which renames the tables, columns and stored values to English.

`python manage.py upgrade_legacy_db` runs it, and is safe to run more than once. `migrate` refuses to run
on an old database until it has been upgraded.
"""

from django.core.management.base import CommandError
from django.db import connection, transaction
from django.db.models.signals import pre_migrate

LEGACY_LABEL = "tutorinteligente"
LABEL = "tutor"
MIGRATION_NAMES = {
    "0001_inicial": "0001_initial",
    "0002_estados_estudante": "0002_student_states",
    "0003_materiais_do_aluno": "0003_student_materials",
    "0004_trechos_para_busca": "0004_search_chunks",
    "0005_modelo_do_aluno": "0005_student_model",
    "0006_chave_do_conceito": "0006_concept_key",
    "0007_conversas": "0007_conversations",
    "0008_experimento_ab": "0008_ab_experiment",
    "0009_avaliacao_gerada_de": "0009_quiz_generated_from",
}


def _tables(conn):
    return set(conn.introspection.table_names())


def needs_upgrade(conn=connection):
    if "django_migrations" not in _tables(conn):
        return False
    with conn.cursor() as cursor:
        cursor.execute("SELECT COUNT(*) FROM django_migrations WHERE app = %s", [LEGACY_LABEL])
        return cursor.fetchone()[0] > 0


def upgrade(conn=connection):
    """Relabels the old migration records and content types. Returns how many migration rows changed."""
    if not needs_upgrade(conn):
        return 0
    with transaction.atomic(using=conn.alias), conn.cursor() as cursor:
        changed = 0
        for old, new in MIGRATION_NAMES.items():
            cursor.execute(
                "UPDATE django_migrations SET app = %s, name = %s WHERE app = %s AND name = %s",
                [LABEL, new, LEGACY_LABEL, old],
            )
            changed += cursor.rowcount
        cursor.execute("UPDATE django_migrations SET app = %s WHERE app = %s", [LABEL, LEGACY_LABEL])
        changed += cursor.rowcount
        if "django_content_type" in _tables(conn):
            cursor.execute("UPDATE django_content_type SET app_label = %s WHERE app_label = %s", [LABEL, LEGACY_LABEL])
    return changed


def _refuse_legacy(sender, using="default", **kwargs):
    from django.db import connections

    if needs_upgrade(connections[using]):
        raise CommandError(
            "This database was created before the app was renamed to English. "
            "Run `python manage.py upgrade_legacy_db` first, then `migrate` again."
        )


def guard_migrate():
    pre_migrate.connect(_refuse_legacy, dispatch_uid="tutor.legacy.refuse_legacy")
