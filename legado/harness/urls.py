# -*- coding: utf-8 -*-
# Reconstruído em 2026: o urls.py original não foi preservado.
# As rotas seguem os links que aparecem nos templates e nas views de 2013.
from django.conf.urls import patterns, include, url
from django.contrib import admin
from django.views.generic import TemplateView

admin.autodiscover()

urlpatterns = patterns('',
    url(r'^$', 'tutorinteligente.views.ambiente'),
    url(r'^como_funciona/$', 'tutorinteligente.views.como_funciona'),
    url(r'^about/$', 'tutorinteligente.views.about'),
    url(r'^aprendi/(?P<pergunta>.+)$', 'tutorinteligente.views.aprendi'),
    url(r'^nao_aprendi/(?P<pergunta>.+)$', 'tutorinteligente.views.nao_aprendi'),
    url(r'^login/$', TemplateView.as_view(template_name='login_fb.html')),
    url(r'^admin/', include(admin.site.urls)),
    url(r'', include('social_auth.urls')),
)
