"""Domain agent: keeps the knowledge and searches the web for it when needed.

It first looks in the knowledge base (TeachingObject). If there is no answer, it searches Portuguese
Wikipedia and stores the result in the base, which grows with every new question, as the 2013 project
proposed. In 2013 the external search scraped Google results; the Wikipedia API is stable and allows this use.
"""

import json
import logging
import random
import re
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings
from django.db.models import Q

from tutor.models import TeachingObject, normalize

logger = logging.getLogger(__name__)

# Portuguese articles, prepositions, pronouns and question words dropped from the search
# (students ask in Portuguese, and the knowledge base and Wikipedia are in Portuguese).
STOPWORDS = set(
    """
    a o as os um uma uns umas de do da dos das d em no na nos nas num numa
    por pelo pela pelos pelas para pra pro com sem sob sobre entre ate
    e ou mas que se ao aos à às é ser são foi era sao
    eu tu ele ela nos vos eles elas me te lhe meu minha seu sua
    isso isto esse essa este esta aquele aquela qual quais quem
    como onde quando porque porquê quanto quantos quantas
    o que oque explique explica significa significado defina definicao definição
    """.split()
)

# Content size per level: the college level gets the fuller text.
CONTENT_SIZE = {1: 2500, 2: 8000}
MAX_RESULTS = 3


def keywords(question):
    """Extracts the relevant words of the question, without stopwords and punctuation."""
    stop = {normalize(w) for w in STOPWORDS}
    words = re.findall(r"\w+", question.lower())
    return [w for w in words if normalize(w) not in stop and len(w) > 1]


class Domain:
    def act(self, perception, question, teaching_object_level, exclude=()):
        """exclude: ids of objects the student already saw and didn't understand."""
        if perception == "send_teaching_object":
            return self.find_teaching_object(question, teaching_object_level, exclude)
        raise ValueError(f"Unknown perception: {perception}")

    def find_teaching_object(self, question, level, exclude=()):
        objects = self.search_base(question, level, exclude)
        if objects:
            return objects
        obj = self.search_web(question, level, exclude)
        return [obj] if obj else []

    def search_base(self, question, level, exclude=()):
        terms = keywords(question)
        if not terms:
            return []
        # Tags are stored without accents (see TeachingObject.save), so "fotossintese" finds "fotossíntese".
        query = Q()
        for term in terms:
            query |= Q(tags__icontains=normalize(term)) | Q(title__icontains=term)
        candidates = TeachingObject.objects.filter(query, level=level).exclude(id__in=exclude)

        def relevance(obj):
            text = normalize(f"{obj.title} {obj.tags}")
            return sum(normalize(t) in text for t in terms)

        # Requires most of the question's terms to appear in the object.
        minimum = max(1, (len(terms) + 1) // 2)
        ranked = sorted((o for o in candidates if relevance(o) >= minimum), key=relevance, reverse=True)
        return ranked[:MAX_RESULTS]

    def search_web(self, question, level, exclude=()):
        terms = keywords(question)
        query = " ".join(terms) or question
        seen_sources = set(TeachingObject.objects.filter(id__in=exclude).values_list("source", flat=True))
        page = self.query_wikipedia(query, ignore=seen_sources)
        if not page or not page.get("extract"):
            return None

        text = page["extract"].strip()
        introduction, _, rest = text.partition("\n\n\n==")
        content = ("==" + rest) if rest else ""
        limit = CONTENT_SIZE.get(level, CONTENT_SIZE[1])
        if len(content) > limit:
            content = content[:limit].rsplit(" ", 1)[0] + "…"

        title = page["title"]
        url = page.get("fullurl", "")
        existing = TeachingObject.objects.filter(source=url, level=level).first() if url else None
        if existing:
            # The article was already in the base under other keywords: extend the tags.
            new = [t for t in terms if normalize(t) not in existing.tags]
            if new:
                existing.tags = f"{existing.tags} {' '.join(new)}".strip()
                existing.save(update_fields=["tags"])
            return existing

        return TeachingObject.objects.create(
            title=title[:255],
            introduction=introduction.strip(),
            content=content.strip(),
            tags=" ".join(dict.fromkeys([*terms, *keywords(title)])),
            level=level,
            source=url,
        )

    def query_wikipedia(self, query, ignore=()):
        """Returns the most relevant article (with text) whose URL is not in `ignore`.

        The API only returns the full text of one article at a time, so we first list the
        candidates and then download the text of the chosen one.
        """
        search = self._call_api(
            {
                "generator": "search",
                "gsrsearch": query,
                "gsrlimit": "5",
                "prop": "info",
                "inprop": "url",
            }
        )
        candidates = sorted(search.get("query", {}).get("pages", []), key=lambda p: p.get("index", 0))
        chosen = next((p for p in candidates if p.get("fullurl") not in ignore), None)
        if chosen is None:
            return None
        text = self._call_api({"pageids": str(chosen["pageid"]), "prop": "extracts", "explaintext": "1"})
        pages = text.get("query", {}).get("pages", [])
        chosen["extract"] = pages[0].get("extract", "") if pages else ""
        return chosen

    # Whether the last query failed because Wikipedia was unavailable (and not for lack of results).
    wikipedia_failed = False

    def _call_api(self, params, attempts=4):
        params = {"action": "query", "format": "json", "formatversion": "2", **params}
        url = f"{settings.SMART_WIKIPEDIA_API}?{urlencode(params)}"
        request = Request(url, headers={"User-Agent": settings.SMART_USER_AGENT})
        for attempt in range(attempts):
            try:
                with urlopen(request, timeout=settings.SMART_TIMEOUT) as response:
                    return json.load(response)
            except HTTPError as error:
                # 429 (too many requests) and 5xx are transient: wait and try again.
                if (error.code == 429 or error.code >= 500) and attempt < attempts - 1:
                    wait = _seconds(error.headers.get("Retry-After")) or 2**attempt
                    time.sleep(min(wait, 10) + random.uniform(0, 1))
                    continue
                failure = error
            except (URLError, TimeoutError, ValueError) as error:
                failure = error
            logger.warning("Failed to query Wikipedia (%s): %s", params, failure)
            self.wikipedia_failed = True
            return {}


def _seconds(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None
