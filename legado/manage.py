#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Reconstruído em 2026: o manage.py original não foi preservado.
import os
import sys

if __name__ == "__main__":
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "harness.settings")
    from django.core.management import execute_from_command_line
    execute_from_command_line(sys.argv)
