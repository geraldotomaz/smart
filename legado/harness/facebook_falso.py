# -*- coding: utf-8 -*-
"""Simula a Graph API do Facebook como ela respondia em 2013.

Em 2013, GET https://graph.facebook.com/<id> devolvia o perfil público sem
token. Hoje exige autenticação, então interceptamos só essas URLs; o resto
(inclusive a busca no Google) vai para a internet de verdade.
"""
import json
import StringIO
import urllib2

PERFIS = {'1001': u'Aluno de Teste (2013)'}

_urlopen_original = urllib2.urlopen


def _urlopen(url, *args, **kwargs):
    endereco = url.get_full_url() if hasattr(url, 'get_full_url') else url
    if endereco.startswith('https://graph.facebook.com/'):
        uid = endereco.rsplit('/', 1)[-1].split('?')[0]
        perfil = {'id': uid, 'name': PERFIS.get(uid, u'Aluno ' + uid)}
        return StringIO.StringIO(json.dumps(perfil))
    return _urlopen_original(url, *args, **kwargs)

urllib2.urlopen = _urlopen
