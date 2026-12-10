""" "My materials": reading, validating and searching the files a student uploads.

Only the extracted text is kept (per page for PDF, per chunk for TXT/MD); the original file is discarded. Each
material belongs to one student and is only searched for that student's questions.
"""

import logging
import re
from pathlib import PurePath

from django.conf import settings
from django.db import transaction

from tutor import search as search_module
from tutor.models import Material, MaterialChunk, MaterialPage

logger = logging.getLogger(__name__)

EXTENSIONS = {".pdf": Material.PDF, ".txt": Material.TXT, ".md": Material.MD, ".markdown": Material.MD}
TEXT_CHUNK_SIZE = 3000  # characters per TXT/MD chunk
MAX_RESULTS = 5


class InvalidMaterial(Exception):
    """An error with a message ready to show to the student."""


def save_material(student, uploaded):
    """Validates, extracts the text and saves. Raises InvalidMaterial with the reason."""
    if student.materials.count() >= settings.SMART_MATERIALS_MAX_FILES:
        raise InvalidMaterial(
            f"You already have {settings.SMART_MATERIALS_MAX_FILES} materials. Delete one to upload another."
        )
    name = PurePath(uploaded.name or "").name[:255] or "material"
    kind = EXTENSIONS.get(PurePath(name).suffix.lower())
    if kind is None:
        raise InvalidMaterial("Upload a PDF, TXT or Markdown (.md) file.")
    if uploaded.size > settings.SMART_MATERIAL_MAX_BYTES:
        raise InvalidMaterial(
            f"The file is larger than {settings.SMART_MATERIAL_MAX_BYTES // (1024 * 1024)} MB. "
            "Upload only the chapters you are studying."
        )

    data = uploaded.read()
    pages = _pdf_pages(data) if kind == Material.PDF else _text_chunks(data)
    pages = [p for p in pages if p.strip()]
    total = sum(len(p) for p in pages)
    if total > settings.SMART_MATERIAL_MAX_CHARS:
        raise InvalidMaterial("The file's text is too long. Upload only the chapters you are studying.")

    with transaction.atomic():
        material = Material.objects.create(student=student, file_name=name, kind=kind, characters=total)
        for number, text in enumerate(pages, start=1):
            page = MaterialPage.objects.create(material=material, number=number, text=text)
            for position, chunk in enumerate(search_module.split_into_chunks(text), start=1):
                MaterialChunk.objects.create(page=page, position=position, text=chunk)
    index(material)
    return material


def index(material, contextualize=None, client=None):
    """Context (Haiku, if AI is enabled) and local embeddings. Best effort:
    the material is already saved and searchable with BM25 even if this fails."""
    from tutor import context, embeddings

    usage = None
    if settings.SMART_CONTEXTUALIZE if contextualize is None else contextualize:
        try:
            usage = context.contextualize(material, client=client)
        except Exception as error:
            logger.warning("Failed to contextualize material %s: %r", material.id, error)
    try:
        embeddings.index(list(MaterialChunk.objects.filter(page__material=material)))
    except Exception as error:
        logger.warning("Failed to compute embeddings for material %s: %r", material.id, error)
    return usage


def _pdf_pages(data):
    if not data.startswith(b"%PDF"):
        raise InvalidMaterial("This file doesn't look like a valid PDF.")
    try:
        from io import BytesIO

        from pypdf import PdfReader

        reader = PdfReader(BytesIO(data))
        if reader.is_encrypted and not reader.decrypt(""):
            raise InvalidMaterial("This PDF has a password. Upload an unprotected version.")
        if len(reader.pages) > settings.SMART_MATERIAL_MAX_PAGES:
            raise InvalidMaterial(
                f"The PDF has more than {settings.SMART_MATERIAL_MAX_PAGES} pages. "
                "Upload only the chapters you are studying."
            )
        pages = [_clean(page.extract_text() or "") for page in reader.pages]
    except InvalidMaterial:
        raise
    except Exception as error:  # malformed PDFs raise all sorts of errors in pypdf
        logger.warning("Failed to read PDF: %r", error)
        raise InvalidMaterial("I couldn't read this PDF. Try exporting it again or upload it as TXT.") from error
    if sum(len(p.strip()) for p in pages) < 50:
        raise InvalidMaterial(
            "I found no text in this PDF. It looks scanned (an image); upload a version with selectable text."
        )
    return pages


def _text_chunks(data):
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            text = data.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise InvalidMaterial("I couldn't read the text of this file.")
    text = _clean(text)
    if not text.strip():
        raise InvalidMaterial("The file is empty.")
    # Split into chunks at paragraph boundaries.
    chunks, current = [], ""
    for paragraph in re.split(r"\n\s*\n", text):
        if current and len(current) + len(paragraph) > TEXT_CHUNK_SIZE:
            chunks.append(current)
            current = ""
        current = f"{current}\n\n{paragraph}" if current else paragraph
    chunks.append(current)
    return chunks


def _clean(text):
    text = text.replace("\x00", "").replace("\r\n", "\n")
    return re.sub(r"[ \t]+\n", "\n", text).strip()


def student_pages(student):
    return MaterialPage.objects.filter(material__student=student).select_related("material")


def total_characters(student):
    return sum(student.materials.values_list("characters", flat=True))


def student_chunks(student):
    return MaterialChunk.objects.filter(page__material__student=student).select_related("page__material")


def search(student, query, limit=MAX_RESULTS, method="hybrid"):
    """The chunks of the student's materials most relevant to the query (hybrid search)."""
    chunks = list(student_chunks(student))
    return [chunks[i] for i in search_module.rank(chunks, query, limit, method)]
