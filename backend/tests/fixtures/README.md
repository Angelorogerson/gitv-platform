**Testdaten: Herkunft**

Jede Datei unter `tests/fixtures/` wird hier mit Quelle, Datum und Lizenz eingetragen (04 Phase 1, 13 Abschnitt 3). Aufzeichnungen enthalten nie eine `Authorization`-Kopfzeile.

| Datei | Quelle | Abgerufen | Lizenz |
|---|---|---|---|
| `lockfiles/demo-npm/package-lock.json` | gitv-demo-npm, tag `baseline` | MIT | Phase-1 gate: 52 packages (`npm ls --all`), 3 direct |
| `lockfiles/demo-python/uv.lock` | gitv-demo-python, tag `baseline` | MIT | Phase-1 gate: 16 packages (`uv tree`), 3 direct |
| `lockfiles/real/flask_uv.lock` | github.com/pallets/flask, commit 49943b5a9441, 12.12.2026 | BSD-3-Clause | real `uv.lock` with dependency groups |
| `lockfiles/real/fastapi-template_uv.lock` | github.com/fastapi/full-stack-fastapi-template, commit a79cf1cd4c4b, 12.12.2026 | MIT | uv workspace, member in `backend/` |
| `lockfiles/real/typescript_package-lock.json` | github.com/microsoft/TypeScript, commit 9cb19ed126c7, 12.12.2026 | Apache-2.0 | large real `package-lock.json` v3 |
| `lockfiles/real/django-docs_requirements.txt` | github.com/django/django, commit f608b2407eb8, `docs/requirements.txt`, 12.12.2026 | BSD-3-Clause | unpinned lines only |
