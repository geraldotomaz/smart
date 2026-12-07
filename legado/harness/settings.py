# -*- coding: utf-8 -*-
# Reconstruído em 2026: o settings.py original não foi preservado.
import os

import pymysql
pymysql.install_as_MySQLdb()

import harness.facebook_falso  # noqa: simula a Graph API do Facebook de 2013

if os.environ.get('GOOGLE_FALSO') == '1':
    import harness.google_falso  # noqa: simula a busca do Google de 2013

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEBUG = TEMPLATE_DEBUG = True
SECRET_KEY = 'somente-para-teste-local'
ALLOWED_HOSTS = ['*']

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.mysql',
        'NAME': 'sti', 'USER': 'root', 'PASSWORD': 'tcc2013', 'HOST': 'db', 'PORT': '3306',
    }
}

INSTALLED_APPS = (
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'social_auth',
    'tutorinteligente',
)

MIDDLEWARE_CLASSES = (
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
)

AUTHENTICATION_BACKENDS = (
    'social_auth.backends.facebook.FacebookBackend',
    'django.contrib.auth.backends.ModelBackend',
)
FACEBOOK_APP_ID = 'falso'
FACEBOOK_API_SECRET = 'falso'

ROOT_URLCONF = 'harness.urls'
TEMPLATE_DIRS = (os.path.join(BASE_DIR, 'tutorinteligente', 'templates'),)
STATIC_URL = '/static/'
STATICFILES_DIRS = (os.path.join(BASE_DIR, 'tutorinteligente', 'static'),)
LOGIN_URL = '/login/'
LANGUAGE_CODE = 'pt-br'
TIME_ZONE = 'America/Sao_Paulo'
