# -*- coding: utf-8 -*-
"""Simulates Facebook's Graph API as it answered in 2013.

In 2013, GET https://graph.facebook.com/<id> returned the public profile without a token. Today it requires
authentication, so only those URLs are intercepted; everything else (including the Google search) goes to the
real internet.
"""
import json
import StringIO
import urllib2

PROFILES = {'1001': u'Aluno de Teste (2013)'}

_original_urlopen = urllib2.urlopen


def _urlopen(url, *args, **kwargs):
    address = url.get_full_url() if hasattr(url, 'get_full_url') else url
    if address.startswith('https://graph.facebook.com/'):
        uid = address.rsplit('/', 1)[-1].split('?')[0]
        profile = {'id': uid, 'name': PROFILES.get(uid, u'Aluno ' + uid)}
        return StringIO.StringIO(json.dumps(profile))
    return _original_urlopen(url, *args, **kwargs)

urllib2.urlopen = _urlopen
