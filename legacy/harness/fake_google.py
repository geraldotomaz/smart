# -*- coding: utf-8 -*-
"""Simulates the Google search the way the `google` library did it in 2013.

Today's Google returns a page the 2013 library doesn't understand (AttributeError inside google/__init__.py).
With FAKE_GOOGLE=1, the `search` function returns a Wikipedia search link instead, which was what the original
query was after (question + "wikipedia").
"""
import urllib

import google


def search(query, *args, **kwargs):
    term = query[:-len('wikipedia')] if query.endswith('wikipedia') else query
    yield 'https://pt.wikipedia.org/w/index.php?' + urllib.urlencode({'search': term.encode('utf-8')})

google.search = search
