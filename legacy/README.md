# Running the original 2013 version

This folder runs the code at the `tcc-2013` tag **without changing it**, in an environment like the one of the
time: Python 2.7, Django 1.6 and MySQL (MariaDB), through Docker. The 2013 code and its interface are in
Portuguese.

The original code had no `settings.py`, `urls.py` or `manage.py`. They were rebuilt in 2026 (the `harness/`
folder and `manage.py`), along with two simulations of things that no longer exist:

- **Facebook** (`harness/fake_facebook.py`): in 2013, `graph.facebook.com/<id>` returned the public profile
  without a token. Today it requires authentication, so only those calls are simulated. The OAuth login doesn't
  work anymore either, so access is through a user created by the seed.
- **Google** (`harness/fake_google.py`, optional): the 2013 `google` library no longer understands Google's
  results page and breaks with `AttributeError`. With `FAKE_GOOGLE=1`, search returns a Wikipedia link.

## Running it

```bash
cd legacy
mkdir -p app/tutorinteligente
git archive tcc-2013 | tar -x -C app/tutorinteligente
docker compose up --build              # real Google (the external search breaks)
FAKE_GOOGLE=1 docker compose up        # simulated Google
```

1. Open http://127.0.0.1:8013/admin/ and log in with user `1001` and password `tcc2013`.
2. Go to http://127.0.0.1:8013/ and ask something. "fotossintese" and "pitagoras" are in the knowledge base;
   other questions go to the external search.
3. The original login screen, with the Facebook button, is at http://127.0.0.1:8013/login/.

To stop it: `docker compose down` (use `-v` to also delete the database).

## 2013 behaviors, reproduced without fixes

- `/about/` returns a 500 error: the view looks for `about.html`, but the template is called `sobre.html`.
- "Aprendi" ("I learned it") does nothing: the Tutor doesn't handle the `aluno_aprendeu` perception.
- "Não Aprendi" ("I didn't learn it") is a link to `#`.
- The profile photo doesn't load, because it comes from Facebook.
- With no answer in the knowledge base, the external search returns only a text link, with no content.
- The Facebook button at `/login/` leads to an OAuth flow that no longer works.
