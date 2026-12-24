**GitV – Repository Vulnerability Intelligence, Remediation & Verification**

*Detect. Prioritize. Remediate. Verify.*

[![ci](https://github.com/Angelorogerson/gitv-platform/actions/workflows/ci.yml/badge.svg)](https://github.com/Angelorogerson/gitv-platform/actions/workflows/ci.yml) [![e2e](https://github.com/Angelorogerson/gitv-platform/actions/workflows/e2e.yml/badge.svg)](https://github.com/Angelorogerson/gitv-platform/actions/workflows/e2e.yml) [![nightly](https://github.com/Angelorogerson/gitv-platform/actions/workflows/self-scan.yml/badge.svg)](https://github.com/Angelorogerson/gitv-platform/actions/workflows/self-scan.yml) [![license: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

- Demo: https://gitv-platform.onrender.com (kostenloser Plan, schläft nach 15 Minuten; der erste Aufruf dauert etwa 30 Sekunden)
- Projektseite: folgt mit Cloudflare Pages (`site/`)
- Video: folgt mit Release 1.0

English summary: [below](#english-summary).

**Ablauf in Bildern**

Echte Probe vom 22.12.2026 mit `gitv-demo-npm` auf der Live-Instanz:

1. Scan 5 findet 20 Funde, lodash 4.17.20 steht mit P1 oben; jede Zeile nennt den Grund der Priorität.
   ![Scan mit priorisierten Funden](docs/images/1-scan-before.png)
2. Nach dem Klick auf das automatische Update: Workflow im Repository, [Pull Request #2](https://github.com/Angelorogerson/gitv-demo-npm/pull/2) von der GitV-App, grüne Checks, Scan des Branches, Merge, Scan des Standard-Branches, Zustand Fixed nach 13 Minuten. Der Verlauf zeigt jeden Schritt.
   ![Fund mit Begründung, Update-Schritten und Verlauf](docs/images/2-finding-fixed.png)
3. Vorher-Nachher (Scan 5 gegen Scan 8): vier lodash-Meldungen behoben. Eine neue Meldung zu lodash 4.18.0 (CVE-2026-2950) taucht auf; GitV zeigt sie offen, statt sie zu verschweigen.
   ![Vergleich Scan 5 gegen Scan 8](docs/images/3-compare-before-after.png)

Ein echter Bericht liegt in [`site/example-report.md`](site/example-report.md).

**Problem und Lösung**

Teams erfahren von einer Schwachstelle in einer Bibliothek und wissen nicht, ob sie betroffen sind, über welchen Pfad, wie dringend und ob sie nach dem Update wirklich weg ist. GitV liest die Lockfiles eines öffentlichen GitHub-Repositorys zu einem festen Commit und gleicht jedes Paket mit OSV ab. Es führt doppelte Meldungen zusammen und ordnet die Funde nach offenen Regeln, jeweils mit Begründung. Für jeden Fund entsteht ein Behebungsplan; mit installierter GitHub App stößt GitV das Update im Repository an und öffnet einen Pull Request. *Fixed* setzt GitV erst, wenn die CI grün ist und neue Scans des Branches und des Standard-Branches den Fund nicht mehr finden.

**Einordnung**

GitV ist ein Lern- und Nachweisprojekt. Für den Produktiveinsatz gibt es ausgereifte Werkzeuge; GitV zeigt, wie ein nachvollziehbarer Weg vom Fund zur verifizierten Behebung gebaut und getestet wird.

| Werkzeug | Was es gut kann | Was GitV zeigt |
|---|---|---|
| OSV-Scanner | Schnelles, korrektes Scannen vieler Ökosysteme | Vergleichsmaßstab; GitV ergänzt Priorität, Zustände, Verlauf |
| Dependabot | Warnungen und automatische Update-PRs | GitV erklärt die Reihenfolge und beweist die Behebung mit Vorher-Nachher |
| Renovate | Sehr flexible Update-PRs | Wie oben; GitV ist bewusst viel einfacher |
| Dependency-Track | SBOM-Verwaltung über viele Projekte | GitV beginnt beim Repository und schließt den Kreis bis zum Fix |

**Was GitV kann**

*Stufe A, ohne Anmeldung*

- Jedes öffentliche Repository über seine Adresse scannen: npm `package-lock.json` (v2, v3), Python `uv.lock` und `requirements.txt` mit festen Versionen.
- Funde aus OSV, zusammengeführt über Aliasse, Schweregrad aus CVSS 3.x und 4.0, kürzester Pfad zu jedem Paket.
- Priorität P1 bis P4 aus Schweregrad, direkt oder indirekt, Produktion oder Entwicklung und verfügbarer Korrektur, jeweils mit Begründung und Frist.
- Vergleich zweier Scans (neu, behoben, unverändert), Verlauf je Repository, Bericht als JSON (mit Schema) und Markdown.

*Stufe B, mit Anmeldung und GitHub App*

- Zustände je Fund (Triaged, Risk Accepted mit Ablaufdatum, False Positive und weitere) nur für Repositories mit eigener Installation.
- Automatisches Update direkter Abhängigkeiten: Workflow im Ziel-Repository, Pull Request durch die App, Auswertung der Checks, Scan des Branches, nach dem Merge Scan des Standard-Branches, dann *Fixed* mit drei Nachweisen.
- Jeder Schritt steht in einem Verlauf mit Hash-Kette; jeder Bericht zeigt, ob die Kette intakt ist.

*Bekannte Grenzen*

- Keine Erreichbarkeitsanalyse: *Fixed* heißt "nicht mehr gemeldet und Pflichtprüfungen grün", nicht "sicher".
- Nur öffentliche Repositories, nur npm und PyPI. `yarn.lock`, `pnpm-lock.yaml`, `poetry.lock` und weitere werden erkannt und gemeldet, aber nicht gelesen.
- Höchstens 20 Lockfiles je Repository und 5 MB je Datei; `node_modules`, `vendor` und `.venv` werden übersprungen.
- Kein Ausführen fremden Codes auf dem Server (ADR-0004); ohne Lockfile kennt GitV keine indirekten Abhängigkeiten.
- Updates nur für direkte Abhängigkeiten; indirekte bekommen einen Plan, aber keinen Pull Request.

**Ergebnisse**

| Messung | Wert | Datum |
|---|---|---|
| Vergleich mit OSV-Scanner, Demo-Repo npm (52 Pakete) | 21 von 21 Kennungen gleich, keine Abweichung | 12.12.2026 |
| Vergleich mit OSV-Scanner, Demo-Repo Python (16 Pakete) | 33 von 33 Kennungen gleich, keine Abweichung | 12.12.2026 |
| Scan von `facebook/create-react-app` (2.103 Pakete) | 26,1 s (Ziel unter 60 s bei 1.500 Paketen) | 12.12.2026 |
| Automatische Tests | 689 Backend (Unit, Integration mit PostgreSQL, API, Schemathesis), 31 Frontend, 2 End-to-End | 22.12.2026 |
| Dauer der CI | etwa 1 min (Prüfungen), 1,5 min (End-to-End) | 17.12.2026 |
| Kaltstart der Demo | 28,8 s bis zur ersten Antwort | 17.12.2026 |
| Speicher beim Scan | höchstens 84 MiB (Image 0.9.0, Scan mit 369 Paketen; Ziel unter 400 MB, Render Free hat 512 MB) | 22.12.2026 |
| Behebung mit echter App, `gitv-demo-npm` | 13 min vom Klick bis Fixed (Pull Request, CI, Merge, zwei Prüfscans) | 22.12.2026 |
| Mozilla HTTP Observatory, Live-Instanz | A+ (125 Punkte, 12 von 12 Tests) | 22.12.2026 |
| ZAP Baseline (passiv), Live-Instanz | 0 FAIL, 2 informative Warnungen, 60 PASS | 24.12.2026 |
| Frischstart in leerem Ordner (`scripts/fresh-start.sh`) | klonen, drei Befehle, Smoke-Test grün | 22.12.2026 |

Details: [`docs/comparison-osv-scanner.md`](docs/comparison-osv-scanner.md).

**Architektur**

```mermaid
flowchart LR
  UI[React-Oberfläche] -->|eine Herkunft| API[FastAPI]
  API --> S[Dienste: Scan, Zustände, Behebung, Berichte]
  S --> D[Fachkern: Lockfiles, Advisories, Priorität, Zustandsautomat, Prüfregeln]
  S --> P[(PostgreSQL: Daten, Warteschlange, Verlauf)]
  S --> G[GitHub: Lesen, App]
  S --> O[OSV]
  G -->|workflow_dispatch| W[Workflow im Ziel-Repository]
```

Der Fachkern ist reiner Python-Code ohne Ein- und Ausgabe und wird mit Unit-Tests geprüft; GitHub, OSV und die Datenbank hängen über Ports und Adapter daran (ADR-0002). PostgreSQL ist zugleich Warteschlange (`SKIP LOCKED`, ADR-0008), sodass der kostenlose Betrieb ohne weiteren Dienst auskommt. API und Oberfläche laufen in einem Image und einer Herkunft (ADR-0003), das schließt CORS-Probleme und Fremd-Cookies aus.

Entscheidungen: [`docs/adr/`](docs/adr/) – unter anderem Lockfiles als Hauptquelle (0001), kein fremder Code auf dem Server (0004), OSV als einzige Quelle (0005), erklärbare Priorität (0007), Anmeldung über die GitHub App (0011), Update im Ziel-Repository (0012), Rechte der App (0013), kostenloser Betrieb (0014).

**Sicherheit**

- Bedrohungsmodell mit 19 Bedrohungen nach STRIDE: [`docs/threat-model.md`](docs/threat-model.md).
- Die App bekommt nur die Rechte, die ein Aufruf im Code braucht; Dateien schreibt sie nicht (ADR-0013). Den Branch schiebt der Workflow im Ziel-Repository, ohne Skripte der Pakete auszuführen.
- Eigentum wird über die App-Installation und die Konto-Kennung geprüft, nicht über Namen. Schreibende Aufrufe brauchen eine Sitzung und eine CSRF-Kopfzeile.
- Die Anwendung läuft in der Datenbank als `gitv_app`; im Verlauf darf sie nur lesen und anhängen.
- Geheimnisse liegen nur beim Hoster; Logs enthalten keine Token, Cookies oder Query-Strings. Prüfung der Live-Instanz: [`docs/security-review.md`](docs/security-review.md). Meldungen: [`SECURITY.md`](SECURITY.md).

**Schnellstart lokal**

Ohne Schlüssel, mit aufgezeichneten Daten (Docker nötig):

```bash
git clone https://github.com/Angelorogerson/gitv-platform.git
cd gitv-platform
docker compose --profile demo up --build
```

Danach http://localhost:8000 öffnen und eines der Beispiel-Repositories scannen. Die Anmeldung ist eine Attrappe (`demo-user`); das automatische Update läuft gegen eine Attrappe von GitHub.

Mit echten Diensten (GitHub ohne Token: 60 Anfragen je Stunde): `docker compose --profile app up --build`.

**Betrieb**

Render Free (Anwendung), Neon Free (Datenbank, AWS Frankfurt), Cloudflare Pages (Projektseite), GitHub Actions und GHCR. Kosten: 0 Euro, keine Kreditkarte. Ein Tag `v*` baut das Image, prüft es mit Trivy, erzeugt eine SBOM und liefert nach Freigabe genau diesen Commit aus; scheitert der Smoke-Test, wird zurückgerollt, sofern keine neue Migration dazukam. Kaltstart etwa 30 Sekunden. Details, Grenzen und Ausweichplan: [`docs/operations.md`](docs/operations.md), ADR-0014.

**Tests ausführen**

```bash
docker compose up -d db
cd backend && uv sync && uv run pytest && uv run ruff check . && uv run mypy
cd ../frontend && npm ci && npm test && npm run lint && npm run typecheck
npx playwright install chromium && E2E_DATABASE_URL=postgresql://gitv:gitv@localhost:5432/gitv npm run e2e
```

Integrationstests starten eigene PostgreSQL-Container (Testcontainers). Fachregeln stehen in [`docs/rules.md`](docs/rules.md); Testnamen tragen die Regelkennung (zum Beispiel `test_fr_cv_05_...`).

Weitere Variablen für die Entwicklung: `GITV_GITHUB_TOKEN`, `GITV_FAKE_REPOS_DIR`, `GITV_FAKE_OSV_DIR`, `GITV_FAKE_LOGIN`, `GITV_FAKE_INSTALLED_OWNERS`; für die GitHub App siehe [`docs/operations.md`](docs/operations.md) Abschnitt 2. Eigenes Repository anbinden: [`docs/setup-own-repository.md`](docs/setup-own-repository.md).

**Einsatz von KI-Werkzeugen**

Der Code entsteht mit KI-Unterstützung (Claude). Umfang, Fachregeln, Abnahmekriterien und Entscheidungen verantwortet der Projektinhaber; jede Änderung läuft durch dieselbe CI, jedes Kernpaket hat eine Erklärnotiz in [`docs/notes/`](docs/notes/). Wie das abläuft und wo die KI falsch lag: [`docs/ai-assisted-development.md`](docs/ai-assisted-development.md).

**Dokumentation**

- [`docs/rules.md`](docs/rules.md) – Fachregeln, [`docs/architecture.md`](docs/architecture.md) – Architektur, [`docs/api.md`](docs/api.md) – API
- `frontend/src/api/openapi.json` – API-Beschreibung aus dem Code; Berichtsschemas unter `/api/v1/schemas/`
- [`PROGRESS.md`](PROGRESS.md) – Fortschritt und Abweichungen vom Plan, [`CHANGELOG.md`](CHANGELOG.md)

<a id="english-summary"></a>**English summary**

GitV scans the lockfiles of a public GitHub repository (npm `package-lock.json`, Python `uv.lock`, pinned `requirements.txt`) at one commit, matches every package against OSV and ranks the findings P1 to P4 by open rules, each with its reason. With the GitV GitHub App installed, it runs an update workflow in the target repository, opens the pull request, reads the CI checks and rescans the branch; a finding becomes *Fixed* only after green checks, a clean branch scan and a clean scan of the default branch after the merge. Every step lands in a hash-chained audit trail, and reports are byte-stable JSON (with schema) or Markdown.

It is a learning and portfolio project, built with AI assistance (Claude) against written rules and acceptance criteria, compared against OSV-Scanner with no differences on the demo repositories. It runs for free on Render, Neon and Cloudflare Pages, deployed from a tag through Trivy, an SBOM, an approval and a smoke test with rollback. Try it offline with `docker compose --profile demo up --build`. The screenshots above show a real run on 22 Dec 2026: from click to *Fixed* in 13 minutes. Peak memory 84 MiB, Mozilla Observatory A+, ZAP baseline without failures.

**Lizenz**

MIT, siehe [`LICENSE`](LICENSE).
