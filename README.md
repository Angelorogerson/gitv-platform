**GitV**

[![ci](https://github.com/Angelorogerson/gitv-platform/actions/workflows/ci.yml/badge.svg)](https://github.com/Angelorogerson/gitv-platform/actions/workflows/ci.yml) [![e2e](https://github.com/Angelorogerson/gitv-platform/actions/workflows/e2e.yml/badge.svg)](https://github.com/Angelorogerson/gitv-platform/actions/workflows/e2e.yml)

Online: https://gitv-platform.onrender.com (Render Free, schläft nach 15 Minuten; der erste Aufruf danach dauert länger)

**Repository Vulnerability Intelligence, Remediation & Verification**

*Detect. Prioritize. Remediate. Verify.*

> Status: Phase 0 (Fundament). Dieses README wächst mit dem Projekt; die vollständige Gliederung folgt in Phase 8.

**Problem**

Teams erfahren von einer Schwachstelle in einer Bibliothek und wissen nicht: Sind wir betroffen, über welchen Pfad, wie dringend, was genau ist zu tun, und ist es danach wirklich weg? Scanner liefern lange Listen ohne Reihenfolge, Update-Bots öffnen Pull Requests ohne Begründung, und der Nachweis "behoben und getestet" liegt verstreut in CI-Läufen und Köpfen.

**Lösung**

GitV liest die Lockfiles eines GitHub-Repositorys zu einem festen Commit, gleicht die Pakete mit OSV ab, führt doppelte Meldungen zusammen und ordnet die Funde nach offenen Regeln mit Begründung. Für jeden Fund entsteht ein Behebungsplan. In Repositories mit installierter GitHub App stößt GitV das Update an, liest die CI-Ergebnisse, scannt den neuen Commit und setzt den Fund nur dann auf *Fixed*, wenn die Prüfungen grün sind und der Fund verschwunden ist. Jeder Schritt steht in einem Audit-Verlauf.

**Einordnung**

GitV ist ein Lern- und Nachweisprojekt. Für den Produktiveinsatz gibt es ausgereifte Werkzeuge; GitV zeigt, wie ein nachvollziehbarer Weg vom Fund zur verifizierten Behebung gebaut und getestet wird.

| Werkzeug | Was es gut kann | Was GitV zeigt |
|---|---|---|
| OSV-Scanner | Schnelles, korrektes Scannen vieler Ökosysteme | Vergleichsmaßstab; GitV ergänzt Priorität, Zustände, Verlauf |
| Dependabot | Warnungen und automatische Update-PRs | GitV erklärt die Reihenfolge und beweist die Behebung mit Vorher-Nachher |
| Renovate | Sehr flexible Update-PRs | Wie oben; GitV ist bewusst viel einfacher |
| Dependency-Track | SBOM-Verwaltung über viele Projekte | GitV beginnt beim Repository und schließt den Kreis bis zum Fix |

**Nicht-Ziele**

- Kein Ersatz für Dependabot, Renovate oder Dependency-Track im Produktiveinsatz.
- Keine Analyse des eigenen Quellcodes (kein SAST), keine Geheimnissuche, keine Container-Scans.
- Keine Erreichbarkeitsanalyse: *Fixed* heißt "nicht mehr gemeldet und Pflichtprüfungen grün", nicht "sicher".
- Keine privaten Repositories und nur npm und PyPI im MVP.
- Kein Ausführen fremden Codes auf GitV-Servern.
- Keine KI in Entscheidungen.

**Lokal starten**

Voraussetzungen: Python 3.13 mit [uv](https://docs.astral.sh/uv/), Node.js 22, Docker.

Ganze Anwendung wie in Produktion (Oberfläche und API auf http://localhost:8000):

```bash
docker compose --profile app up --build
```

Entwicklung und Tests:

```bash
docker compose up -d db                       # PostgreSQL auf Port 5432 (GITV_POSTGRES_PORT ändert ihn)
cd backend && uv sync && uv run pytest        # Integrations-Tests starten eigene Container
GITV_DATABASE_URL=postgresql://gitv:gitv@localhost:5432/gitv uv run alembic upgrade head
GITV_DATABASE_URL=postgresql://gitv:gitv@localhost:5432/gitv uv run python -m gitv.tools.serve
cd ../frontend && npm ci && npm test && npm run dev
npx playwright install chromium && E2E_DATABASE_URL=postgresql://gitv:gitv@localhost:5432/gitv npm run e2e
```

- `GITV_GITHUB_TOKEN` (optional) erhöht das GitHub-Kontingent von 60 auf 5.000 Anfragen je Stunde.
- `GITV_FAKE_REPOS_DIR` und `GITV_FAKE_OSV_DIR` ersetzen GitHub und OSV durch Ordner (nur Entwicklung, ADR-0009).
- Anmeldung und Zustandswechsel (ADR-0011) brauchen die GitHub App: `GITV_GITHUB_APP_ID`, `GITV_GITHUB_APP_PRIVATE_KEY` (PEM, Zeilenumbrüche als `\n` erlaubt), `GITV_GITHUB_APP_CLIENT_ID`, `GITV_GITHUB_APP_CLIENT_SECRET` und `GITV_PUBLIC_URL` (zum Beispiel `https://gitv-platform.onrender.com`). Ohne sie bleibt GitV lesend.
- `GITV_FAKE_LOGIN=alice` und `GITV_FAKE_INSTALLED_OWNERS=demo` ersetzen Anmeldung und Installation durch Attrappen (nur Entwicklung).
- API-Beschreibung: `/api/v1/openapi.json`; außerhalb von Produktion auch `/api/v1/docs`.

**Unterstützte Dateien und Grenzen**

| Datei | Ökosystem | Was GitV liest |
|---|---|---|
| `package-lock.json` (lockfileVersion 2 und 3) | npm | alle installierten Pakete, direkt/indirekt, prod/dev, kürzester Pfad |
| `uv.lock` | PyPI | alle Pakete, direkt/indirekt, prod/dev, kürzester Pfad |
| `requirements.txt` | PyPI | nur Zeilen `name==version`, alle als direkt und prod, ohne Pfad |

- Nicht unterstützt und nur gemeldet: `yarn.lock`, `pnpm-lock.yaml`, `poetry.lock`, `Pipfile.lock` und weitere.
- Höchstens 20 Lockfiles je Repository und 5 MB je Datei; `node_modules`, `vendor` und `.venv` werden übersprungen.
- GitV führt keine Paketmanager und keinen fremden Code aus (ADR-0004). Ohne Lockfile kennt GitV keine indirekten Abhängigkeiten.
- Prüfskript: `uv run python -m gitv.tools.inspect https://github.com/{owner}/{repo}` oder `--folder PFAD`.

**Dokumentation**

- `docs/rules.md` – Fachregeln (Spezifikation des Kerns)
- `docs/architecture.md` – Architektur und Datenmodell
- `docs/api.md` – API-Spezifikation (Kopie von 11, Stand 1.1)
- `frontend/src/api/openapi.json` – verbindliche API-Beschreibung (aus dem Code erzeugt)
- `docs/adr/` – Entscheidungen
- `PROGRESS.md` – Fortschritt und Abweichungen vom Plan
- `docs/phase-0-online.md` – Schritte auf GitHub, Neon und Render
- `docs/notes/` – Erklärnotizen zum Kern
- `docs/ai-assisted-development.md` – wie KI bei der Entwicklung eingesetzt wird

**Lizenz**

MIT, siehe `LICENSE`.
