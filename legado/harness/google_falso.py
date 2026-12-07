# -*- coding: utf-8 -*-
"""Simula a busca do Google como a biblioteca `google` a fazia em 2013.

O Google de hoje devolve uma página que a biblioteca de 2013 não entende
(AttributeError dentro de google/__init__.py). Com GOOGLE_FALSO=1, a função
`search` passa a devolver um link de busca da Wikipedia, que era o objetivo
da consulta original (pergunta + "wikipedia").
"""
import urllib

import google


def search(consulta, *args, **kwargs):
    termo = consulta[:-len('wikipedia')] if consulta.endswith('wikipedia') else consulta
    yield 'https://pt.wikipedia.org/w/index.php?' + urllib.urlencode({'search': termo.encode('utf-8')})

google.search = search
