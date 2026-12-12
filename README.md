**GitV**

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

**Lokal starten (Phase 0)**

Voraussetzungen: Python 3.13 mit [uv](https://docs.astral.sh/uv/), Node.js 22, Docker.

```bash
docker compose up -d db          # PostgreSQL (optional in Phase 0)
cd backend && uv sync && uv run pytest
uv run uvicorn gitv.api.app:app --reload   # http://localhost:8000/health
cd ../frontend && npm ci && npm test && npm run dev
```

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
- `docs/architecture.md` – Architektur, Datenmodell, API
- `docs/adr/` – Entscheidungen
- `PROGRESS.md` – Fortschritt und Abweichungen vom Plan
- `docs/phase-0-online.md` – Schritte auf GitHub, Neon und Render
- `docs/notes/` – Erklärnotizen zum Kern
- `docs/ai-assisted-development.md` – wie KI bei der Entwicklung eingesetzt wird

**Lizenz**

MIT, siehe `LICENSE`.
