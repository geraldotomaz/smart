# -*- coding: utf-8 -*-
# Rebuilt in 2026: the original settings.py was not preserved.
import os

import pymysql
pymysql.install_as_MySQLdb()

import harness.fake_facebook  # noqa: simulates the 2013 Facebook Graph API

if os.environ.get('FAKE_GOOGLE') == '1':
    import harness.fake_google  # noqa: simulates the 2013 Google search

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEBUG = TEMPLATE_DEBUG = True
SECRET_KEY = 'local-testing-only'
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
FACEBOOK_APP_ID = 'fake'
FACEBOOK_API_SECRET = 'fake'

ROOT_URLCONF = 'harness.urls'
TEMPLATE_DIRS = (os.path.join(BASE_DIR, 'tutorinteligente', 'templates'),)
STATIC_URL = '/static/'
STATICFILES_DIRS = (os.path.join(BASE_DIR, 'tutorinteligente', 'static'),)
LOGIN_URL = '/login/'
LANGUAGE_CODE = 'pt-br'
TIME_ZONE = 'America/Sao_Paulo'
