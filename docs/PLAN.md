# Modernization plan: the ITS in the age of LLMs

Goal: keep the 2013 project's four-agent architecture (Interface, Tutor, Student, Domain) and swap each one's
"brain" for what exists today.

**Principle:** the system works with and without AI. Without a Claude API credential, it uses the local knowledge
base and Wikipedia (as before). With a credential, the Tutor becomes an LLM agent. The automated tests never call
the API.

## Phase 1: agentic Tutor + first evals ✅
- The Tutor agent uses Claude and gets tools: search the knowledge base and search Wikipedia. The model itself
  decides what to search for, how many times and with which terms (agentic RAG).
- The pedagogical rules become system instructions: an explanation adapted to the student's schooling, IQ and
  state; the Socratic method (it ends with a check question); it only states what is in the sources, and cites
  them.
- "I didn't learn it" asks for another, simpler explanation and (since phase 4) sends the model the previous
  explanation, so the new one is different.
- Evals: a set of questions with criteria (grounded in the sources, right level, check question, citations). A
  separate command, because it costs API calls. This first run is the baseline for the next ones.

## Phase 2: "My materials" (uploads by the student) ✅
- The student uploads PDF, TXT or Markdown. Each file is visible only to its owner.
- Small files go whole to the model (long context, with cache), with page-level citations.
- Search priority: the student's materials, the general knowledge base, Wikipedia.
- Limits on type and size; the student can delete the files.
- Done: the system keeps only the text, per page (PDF) or chunk (TXT/MD). Up to 60k characters in total, the
  materials go whole to the model, with cache; above that, the tutor uses the search_my_materials tool. In
  no-AI mode, the chunks found appear before the knowledge base and Wikipedia. A scanned PDF (image only) is
  refused: OCR is left for later.

## Phase 3: Contextual Retrieval ✅ (the student's materials)
- For large collections: texts broken into chunks, each chunk with a context sentence, hybrid search
  (embeddings + BM25) and reranking.
- Applies to the general knowledge base and to the student's materials.
- Done for the student's materials: chunks of ~600 characters; BM25 in Python; local embeddings with fastembed
  (optional, no key); fusion with RRF; a context sentence by Claude Haiku on upload (with the document cached,
  in windows of neighboring pages for large documents). The final reranking is left to the tutor itself, which
  reads the best chunks. A free search eval (`eval_search`).
- Missing: applying it to the general knowledge base (TeachingObject); a local reranker (bge-reranker-v2-m3) if
  the evals show the need; contextualizing in the background (today the upload waits for Haiku to finish).

## Phase 4: The student model: quiz, memory and prerequisite graph ✅
- After "I learned it", questions generated about the content (structured output). IQ goes up with right
  answers.
- History and a progress report (goals of the 2013 project).
- Persistent student memory: struggles and what they have mastered.
- A prerequisite graph ("limits and functions come before derivatives"): if the student gets it wrong, the tutor
  goes back to the prerequisite. This is what sets it apart from a generic chat.
- Done: history (Interaction) and "My progress"; a 3-question quiz (Sonnet 5.5, the answer key only on the
  server, +5 IQ per right answer; without AI, +10); memory per concept (mastered / studying / struggling) sent to
  the tutor; a shared graph editable in the admin, extended by Haiku (clean names, no cycles); if the student
  gets most of it wrong, the system suggests the prerequisite they haven't mastered.
- Missing: an eval of the quality of the generated questions and of the classifier; the memory doesn't keep
  specific mistakes yet (only the status per concept).

## Phase 5: Chat interface ✅
- A conversation with history ("explain it again", "give me an example"), with answers appearing as they are
  written (streaming).
- Done: with AI, the home screen becomes a chat. The tutor gets the last 6 exchanges of the conversation (without
  the old sources); the materials stay at the start of the conversation so the cache holds across questions.
  The answer arrives through Server-Sent Events (the tutor runs in a thread); at the end, the server sends the
  formatted turn, with citations and sources. Without JavaScript, the forms reload the page; without AI, the
  classic screen remains. Safe resending when there is a fallback mid-answer.
- Limitation: the first text takes about 10 s (the model thinks and searches before writing); the screen shows
  the searches meanwhile.

## Phase 6: Infrastructure and publishing ✅
- pyproject, ruff, GitHub Actions, Docker for the modern version, publishing.
- Done: ruff (lint and formatting); CI with tests on Python 3.11 to 3.13, one run with fastembed, a migrations
  check, `check --deploy` and the Docker build (actions pinned by hash, no persisted credentials); Docker with
  gunicorn (threads), WhiteNoise, an unprivileged user and a data volume; a secret key required outside
  development mode. Published on GitHub in December 2026, with the code translated to English.
- Missing: running the evals again.

The evals run again at the end of each phase.
