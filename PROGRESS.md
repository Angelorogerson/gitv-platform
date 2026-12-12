**Fortschritt**

Je Arbeitspaket: erledigt am, gemessene Zahlen, Abweichungen vom Plan.

**Phase 0 – Fundament und erste Online-Stellung (Plan: 12 h)**

| AP | Stand | Notiz |
|---|---|---|
| AP-0.1 | lokal erledigt | Repository, Lizenz, README, `docs/`; offen: GitHub-Repository, Branch-Schutz, Milestones und Issues (`scripts/create-github-issues.ps1`) |
| AP-0.2 | lokal erledigt | Backend-Gerüst |
| AP-0.3 | lokal erledigt | Frontend-Gerüst |
| AP-0.4 | lokal erledigt | Docker Compose, `ci.yml`; offen: erster grüner Lauf auf GitHub |
| AP-0.5 | lokal erledigt | Demo-Repos; OSV-Scanner-Ergebnis in `docs/baseline/` |
| AP-0.6 | vorbereitet | Dockerfile, `/health`; offen: Neon, Render, öffentliche Adresse |

Entscheidungen:

- OP-2: Repository-Namen `gitv-platform`, `gitv-demo-npm`, `gitv-demo-python`.
- Ablageort des OSV-Scanner-Maßstabs: `docs/baseline/` (Stand 12.12.2026: npm 21, Python 33 verschiedene Kennungen).
- TypeScript 6.0 statt 7.0: typescript-eslint unterstützt 7.0 noch nicht.
- Vite-Vorlage nutzt oxlint; ersetzt durch ESLint nach Plan.
- Offene Schritte von Hand: `docs/phase-0-online.md`.

**Phase 1 – Repository Connector und Dependency Intelligence (Plan: 24 h)**

| AP | Stand | Notiz |
|---|---|---|
| AP-1.1 | erledigt 12.12.2026 | `RepoRef`, 39 Testfälle (G1–G9, U1–U28 ohne U25, Sonderfälle); OP-19 nach Vorschlag entschieden |
| AP-1.2 | erledigt 12.12.2026 | GitHub-Adapter, Aufzeichnungen von octocat/Hello-World; Rate-Limit und Weiterleitung konstruiert; Ordner-Attrappe |
| AP-1.3 | erledigt 12.12.2026 | Suche mit Grenzen und Hinweisen |
| AP-1.4 | erledigt 12.12.2026 | Demo-npm: 52 Pakete wie `npm ls --all`, 3 direkt |
| AP-1.5 | erledigt 12.12.2026 | Demo-Python: 16 Pakete wie `uv tree`, 3 direkt; Format in 02 FR-DI-09 nachgetragen (OP-4) |
| AP-1.6 | erledigt 12.12.2026 | Beispiele aus 02, Hypothesis-Test idempotent |
| AP-1.7 | erledigt 12.12.2026 | Graph, Prüfskript `gitv.tools.inspect`; ADR-0004 |

Tor Phase 1:

- Paketanzahl gleich `npm ls --all` (52) und `uv tree` (16): erfüllt.
- Direkte Abhängigkeiten korrekt: erfüllt (express, lodash, minimist; requests, black, pytest).
- Mindestens 60 Unit-Tests: erfüllt (94 Unit-Tests).
- Abweichung: Aufzeichnungen stammen von einem öffentlichen Fremd-Repository, weil die Demo-Repos noch nicht auf GitHub liegen. Nachholen nach dem Push.

Entscheidungen und Präzisierungen:

- Umsetzung des Kerns durch Claude (Entscheidung 12.12.2026); Erklärnotiz `docs/notes/phase-1-dependencies.md`.
- `other_paths` zählt weitere erreichbare Eltern, nicht alle Pfade (Nachtrag 02 FR-DI-08).
- Workspace-Ordner in `package-lock.json` (Schlüssel ohne `node_modules/`) gelten als Projekt, nicht als Paket.

**Phase 2 – Vulnerability Intelligence (Plan: 20 h)**

| AP | Stand | Notiz |
|---|---|---|
| AP-2.1 | erledigt 12.12.2026 | `docs/notes/osv.md`; Obergrenze 1000 gemessen, Stapel 500 bestätigt (OP-4 vollständig) |
| AP-2.2 | erledigt 12.12.2026 | OSV-Adapter mit Stapeln, Folgeseiten, Wiederholung; Aufzeichnungen für 54 Meldungen |
| AP-2.3 | erledigt 12.12.2026 | Schweregrad CVSS 4.0, 3.x, Quelle, Unknown |
| AP-2.4 | erledigt 12.12.2026 | Gruppen über Aliasse, Test über alle Reihenfolgen |
| AP-2.5 | erledigt 12.12.2026 | Korrigierte Version, mehrere Bereiche, Vorabversion |
| AP-2.6 | erledigt 12.12.2026 | Alembic eingerichtet (Migration 0001), Zwischenspeicher mit Testcontainers |

Tor Phase 2:

- Dieselben Kennungen wie OSV-Scanner: erfüllt (npm 21, Python 33, keine Abweichung; `docs/comparison-osv-scanner.md`).
- Prüfskript zeigt je Paket Funde mit Schweregrad und korrigierter Version: erfüllt (`--advisories`).

**Phase 3 – Prioritization und Scan-Ablauf (Plan: 16 h)**

| AP | Stand | Notiz |
|---|---|---|
| AP-3.1 | erledigt 12.12.2026 | Migration 0002; OP-12 entschieden (Status und Ergebnis getrennt, Merkmale als Wahrheitswerte, Audit-Arten, Trigger gegen Änderung) |
| AP-3.2 | erledigt 12.12.2026 | Beispieltabelle aus 02 als parametrisierter Test |
| AP-3.3 | erledigt 12.12.2026 | `ScanService`, Arbeiter mit `SKIP LOCKED`, Wiederaufnahme nach 5 Minuten |
| AP-3.4 | erledigt 12.12.2026 | Identität, Vergleich: behoben, neu, unverändert, umbenannt, geänderte Pakete |
| AP-3.5 | erledigt 12.12.2026 | Vergleichsskript, Z1 gemessen: 2.103 Pakete in 26,1 s |

Tor Phase 3:

- Scan bis zum gespeicherten Ergebnis: erfüllt mit Ordner-Attrappe und PostgreSQL (`test_gate_scan_store_update_compare`).
- Zweiter Scan nach Update zeigt den Fund als behoben: erfüllt (lodash 4.17.20 auf 4.17.21, zwei Funde behoben).
- Vergleichsbericht ohne unerklärte Abweichung: erfüllt.
- Abweichung: Der Scan über die GitHub-URL der Demo-Repos fehlt, weil sie noch nicht auf GitHub liegen; über die URL getestet mit `facebook/create-react-app` und `mozilla/pdf.js`.

**Phase 4 – API und Oberfläche (Plan: 26 h)**

| AP | Stand | Notiz |
|---|---|---|
| AP-4.1 | erledigt 12.12.2026 | Alle Stufe-A-Endpunkte, Problem Details, Rate-Limit 5/h und 200/Tag, Warteschlange 20; `openapi.json` exportiert, 11 nachgetragen (OP-13) |
| AP-4.2 | erledigt 12.12.2026 | 26 API-Tests, Schemathesis ohne 5xx (fand bigint-Überlauf, behoben) |
| AP-4.3 | erledigt 12.12.2026 | Start, Scan-Status (2 s), Fundliste mit Filtern in der Adresszeile; Beispiele vorläufig pallets/flask und mozilla/pdf.js |
| AP-4.4 | erledigt 12.12.2026 | Fund-Detail mit Begründung in fester Reihenfolge, Vergleichsseite |
| AP-4.5 | erledigt 12.12.2026 | 15 bösartige URL-Varianten, Kopfzeilen-Test, Text statt HTML |
| AP-4.6 | lokal erledigt 12.12.2026 | Zwei Playwright-Tests, `e2e.yml`, Image als Nicht-Root (304 MB); Deploy offen |

Tor Phase 4:

- Online-Scan eines Demo-Repos nach Kaltstart: offen (braucht GitHub, Neon, Render; `docs/phase-0-online.md`). Lokal mit `docker compose --profile app up --build` erfüllt.
- Sechster Scan in einer Stunde ergibt 429: erfüllt (`test_sixth_scan_in_an_hour_is_429`).
- Lighthouse Barrierefreiheit mindestens 90: erfüllt, 100 auf Start, Scan und Fund (lokal, Lighthouse 12; Leistung 99, 84, 94).
- Keine Fehler in der Browserkonsole: erfüllt (Start, Scan, Fund).
- Abweichung: Die Beispiel-Repos auf der Startseite sind fremde öffentliche Repos, bis die Demo-Repos auf GitHub liegen (`VITE_EXAMPLE_REPOS` beim Build setzen).

