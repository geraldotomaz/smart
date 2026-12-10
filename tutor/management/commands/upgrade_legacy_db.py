from django.core.management.base import BaseCommand
from django.db import connections

from tutor import legacy


class Command(BaseCommand):
    help = (
        "Upgrades a database created before the English rename (app 'tutorinteligente') so that `migrate` "
        "can continue from it. Safe to run more than once; run it before `migrate`."
    )

    def add_arguments(self, parser):
        parser.add_argument("--database", default="default")

    def handle(self, *args, **options):
        changed = legacy.upgrade(connections[options["database"]])
        if changed:
            self.stdout.write(f"Upgraded {changed} migration records. Now run: python manage.py migrate")
        else:
            self.stdout.write("Nothing to upgrade.")
