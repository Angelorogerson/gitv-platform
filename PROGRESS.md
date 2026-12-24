**Fortschritt**

Je Arbeitspaket: erledigt am, gemessene Zahlen, Abweichungen vom Plan.

**Phase 0 – Fundament und erste Online-Stellung (Plan: 12 h)**

| AP | Stand | Notiz |
|---|---|---|
| AP-0.1 | erledigt 12.12.2026 | Repositories öffentlich auf GitHub; `main` geschützt (PR, Checks backend, frontend, secrets, playwright, image); 9 Milestones, 55 Issues; Secret Scanning mit Push Protection, Dependabot, CodeQL, Private Vulnerability Reporting |
| AP-0.2 | erledigt | Backend-Gerüst |
| AP-0.3 | erledigt | Frontend-Gerüst |
| AP-0.4 | erledigt 12.12.2026 | Docker Compose, `ci.yml`; erster Lauf auf GitHub grün (47 s) |
| AP-0.5 | erledigt 12.12.2026 | Demo-Repos öffentlich, Tag `baseline`, CI grün, Dependabot aus; OSV-Scanner-Ergebnis in `docs/baseline/` |
| AP-0.6 | erledigt 14.12.2026 | https://gitv-platform.onrender.com, Neon in AWS Frankfurt (direkte Verbindung ohne Pooler), Render Free in Frankfurt |

Entscheidungen:

- OP-2: Repository-Namen `gitv-platform`, `gitv-demo-npm`, `gitv-demo-python`.
- Ablageort des OSV-Scanner-Maßstabs: `docs/baseline/` (Stand 12.12.2026: npm 21, Python 33 verschiedene Kennungen).
- TypeScript 6.0 statt 7.0: typescript-eslint unterstützt 7.0 noch nicht.
- Vite-Vorlage nutzt oxlint; ersetzt durch ESLint nach Plan.
- Anleitung der Schritte von Hand: `docs/phase-0-online.md`.
- OP-7, Bedingungen Render Free (Stand 14.12.2026): 750 Instanzstunden im Monat, Schlafen nach 15 Minuten ohne Zugriff, 512 MB RAM.
- OP-7, Neon Free: Projekt mit PostgreSQL 18.7 statt 17 wie lokal und in der CI; Migrationen und `/ready` darauf geprüft. Bedingungen des Plans noch nachtragen.
- Neon über `neon init` verknüpft; `.env.local` und `.neon` von Git ausgeschlossen. Das Passwort von `neondb_owner` wurde am 12.12.2026 zurückgesetzt, weil es im Arbeitsprotokoll stand.
- GitHub ohne Token: Auf Render war das anonyme Kontingent (60 je Stunde und IP) durch andere Dienste verbraucht, Scans endeten mit `rate_limited`. Übergang bis zur GitHub App (Phase 5): Fine-grained Token nur für öffentliche Repositories, lesend, 90 Tage, als `GITV_GITHUB_TOKEN` bei Render.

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
- Scan über die GitHub-URL der Demo-Repos: nachgeholt am 14.12.2026 auf der Online-Instanz (siehe Tor Phase 4).

**Phase 4 – API und Oberfläche (Plan: 26 h)**

| AP | Stand | Notiz |
|---|---|---|
| AP-4.1 | erledigt 12.12.2026 | Alle Stufe-A-Endpunkte, Problem Details, Rate-Limit 5/h und 200/Tag, Warteschlange 20; `openapi.json` exportiert, 11 nachgetragen (OP-13) |
| AP-4.2 | erledigt 12.12.2026 | 26 API-Tests, Schemathesis ohne 5xx (fand bigint-Überlauf, behoben) |
| AP-4.3 | erledigt 12.12.2026 | Start, Scan-Status (2 s), Fundliste mit Filtern in der Adresszeile; Beispiele vorläufig pallets/flask und mozilla/pdf.js |
| AP-4.4 | erledigt 12.12.2026 | Fund-Detail mit Begründung in fester Reihenfolge, Vergleichsseite |
| AP-4.5 | erledigt 12.12.2026 | 15 bösartige URL-Varianten, Kopfzeilen-Test, Text statt HTML |
| AP-4.6 | erledigt 14.12.2026 | Zwei Playwright-Tests, `e2e.yml` auf GitHub grün, Image als Nicht-Root (304 MB), Deploy auf Render |

Tor Phase 4:

- Online-Scan der Demo-Repos: erfüllt am 14.12.2026. npm 52 Pakete, 20 Funde (P1 2, P2 9, P3 4, P4 5), alle 21 Kennungen von OSV-Scanner; Python 16 Pakete, 18 Funde (P2 12, P3 5, P4 1), alle 33 Kennungen. Scan-Dauer je etwa 3 s.
- Kaltstart: `/health` nach 19 Minuten Ruhe in 27,5 s, danach 0,27 s. Die Scans liefen auf der warmen Instanz, Kaltstart separat gemessen.
- Sechster Scan in einer Stunde ergibt 429: erfüllt (`test_sixth_scan_in_an_hour_is_429`).
- Lighthouse Barrierefreiheit mindestens 90: erfüllt, 100 auf Start, Scan und Fund (lokal, Lighthouse 12; Leistung 99, 84, 94).
- Keine Fehler in der Browserkonsole: erfüllt (Start, Scan, Fund).
- Startseite zeigt die Demo-Repos als Beispiele (`VITE_EXAMPLE_REPOS` als Build-Parameter im `Dockerfile`).


Redesign Stufe A (R-0 bis R-7 aus Dokument 16 des Planungspakets), 14.12.2026:

| Paket | Stand | Ergebnis |
|---|---|---|
| R-0 | erledigt | Fundliste lädt weitere Seiten über `next_cursor` ("Show more findings"); vorher fehlten Funde ab Nummer 101 ohne Hinweis |
| R-1 | erledigt | `frontend/DESIGN.md`, Tokens in `index.css`, IBM Plex selbst gehostet, Favicon, Seitentitel je Route, Sprunglink |
| R-2 | erledigt | Kopf- und Fußzeile, Brotkrumen, Hinweis-Komponente (info, wait, error), Knopfvarianten, Fokus 2 px Akzent |
| R-3 | erledigt | Startseite mit Beispiel-Ergebnissen der Demo-Repos (OP-21, vorhandener Endpunkt), Ablauf in vier Schritten, GitHub-Limit als Warten statt Fehler |
| R-4 | erledigt | Protokollkopf, Verteilung P1 bis P4, zweizeilige Fundzeilen mit Pfad und Begründungsrechnung, Filterzähler, Fortschritt mit Kaltstart-Hinweis, gestapelte Zeilen unter 640 px |
| R-5 | erledigt | Fund-Detail: Begründung als Rechnung, Fix-Spalte, Pfadkette, Verlauf als Tabelle |
| R-6 | erledigt | Scan-Tabelle mit Auswahl zum Vergleich; Vergleich zeigt Kennungen statt `group_key` |
| R-7 | teilweise | 22 Vitest-Tests grün, ESLint und `tsc` ohne Befund, Lighthouse Barrierefreiheit 100 auf allen vier Seiten (lokal gegen API-Attrappe), Slop-Prüfung ohne Treffer. Playwright lokal nicht gelaufen (Docker nicht verfügbar), läuft in `e2e.yml` |

**Phase 5 – Remediation Workflow und Audit (Plan: 23 h, Ziel v0.6.0)**

| AP | Stand | Ergebnis |
|---|---|---|
| AP-6.1 | erledigt 22.12.2026 | GitHub App mit den Rechten aus ADR-0013 (Actions und Pull requests schreiben, Checks und Contents lesen, kein Webhook) auf `gitv-demo-npm` und `gitv-demo-python` installiert; App ID, Client ID, Client secret und privater Schlüssel nur bei Render. Live geprüft: `login_available: true`, Weiterleitung mit Callback `/api/v1/auth/callback`; Anleitung `docs/github-app-setup.md` |
| AP-6.2 | erledigt 22.12.2026 | Probe mit echter App in `gitv-demo-npm`: Fund lodash 4.17.20 (CVE-2026-4800), Ziel 4.18.0. Workflow-Lauf 09:29, Pull Request #2 von `gitv-remediation[bot]` 09:30, CI `test` grün, Prüfung auf dem Branch bestanden (Scan 7), Merge 09:39, Zustand `fixed` 09:42 (Scan 8, Vorher Scan 5); 13 Minuten von Klick bis behoben. Kein fehlendes Recht gemeldet |
| AP-5.1 | erledigt 14.12.2026 | Zustandsautomat als reine Funktion (`domain/remediation/workflow.py`); vollständige Matrix 8 Zustände × 13 Ereignisse × 2 Auslöser, Pflichtangaben, 180-Tage-Grenze, Hypothesis-Folgen (228 Tests); Zustandsdiagramm in `docs/architecture.md` |
| AP-5.2 | erledigt 14.12.2026 | Update-Kandidat (größte korrigierte Version, also kleinste, die alle behebt), `major_update`, Maßnahme nach FR-RW-04 (`update_parent` nennt das Elternpaket), Plan nach FR-RW-05 mit Befehl (`npm install`, `npm ls`, `uv lock --upgrade-package`, `pip install`); 17 Tests |
| AP-5.3 | erledigt 14.12.2026 | Issue- und PR-Entwurf aus festen Vorlagen; alles Fremde (Paketnamen, Versionen, Kennungen, Meldungstext) nur in Code-Spans oder Codeblock, Links nur von GitV selbst zu OSV; kein PR-Entwurf ohne Korrektur; 3 Snapshots, Tests gegen Erwähnungen, Links, Bilder, HTML |
| AP-5.2/5.3 API | erledigt 14.12.2026 | `GET /findings/{id}` liefert je Vorkommen den Plan (aus allen Funden derselben Paketversion im Scan); neu `GET /findings/{id}/drafts`; `openapi.json` und Typen neu erzeugt |
| AP-5.6 (Teil ohne Anmeldung) | erledigt 14.12.2026 | Fundseite: Maßnahme, Zielversion, Elternpaket, „Also fixes“, Befehl zum Kopieren; Abschnitt „Drafts“ mit Issue- und PR-Text und Kopierknopf; Zustandswechsel per Knopf wartet auf AP-5.5 (Anmeldung, Schritt 31) |
| AP-5.5 | erledigt 17.12.2026 ohne echte App | Anmeldung über die Nutzer-Autorisierung der GitHub App, Sitzungen auf dem Server (Hash, 8 h, `HttpOnly`, `Secure`, `SameSite=Lax`), `state`, CSRF-Kopfzeile; Migration 0004 (`users`, `sessions`, `risk_decisions`); `GET /auth/session` zusätzlich (ADR-0011); getestet mit Attrappe und gebauten GitHub-Antworten. Offen: Prüfung mit der echten App (Schritt 31); mit echter App bestätigt 22.12.2026 |
| AP-5.6 | erledigt 17.12.2026 ohne echte App | `POST /findings/{id}/transitions` mit Eigentumsprüfung über die App-Installation; `allowed_targets` im Fund; Abschnitt "Status" mit Pflichtfeldern; Systemwechsel nach Scans (AK-07.4, AK-07.5, AK-08.3, AK-08.4); Erklärnotiz `docs/notes/phase-5-login-states.md`; mit echter App bestätigt 22.12.2026 |
| AP-6.3 | erledigt 22.12.2026 | Vorlage `workflows/gitv-remediate.yml` für npm und uv: Eingaben geprüft, nur über Umgebungsvariablen, Aktionen per SHA gepinnt, nur `contents: write`, keine Paketskripte; 21 Tests. Kopien in beiden Demo-Repos lokal auf `feat/gitv-remediate`, nicht geschoben. Offen: Lauf in beiden Demo-Repos; Nachtrag 20.12.2026: in beiden Demo-Repos auf `main` (je PR #1), am 22.12.2026 mit echter App gelaufen |
| AP-6.4 | erledigt 17.12.2026, mit echter App bestätigt 22.12.2026 | `GitHubRemediation` (anstoßen, Lauf finden, PR öffnen und lesen, Checks lesen) mit Installations-Token; Fehler `workflow_missing`, `pull_request_exists`, `app_permission_missing`, `branch_exists`; Attrappe; Migration 0005 `remediations`; 15 Adapter-Tests mit gebauten Antworten. Offen: Aufzeichnungen mit echter App; Nachtrag 22.12.2026: alle Aufrufe in der Probe AP-6.2 mit echter App ohne Fehler |
| AP-6.5 | erledigt 17.12.2026 | `assess_checks` (FR-CV-03), Fixed-Regel (FR-CV-05) mit Nachweisen, `RemediationService` Schritt für Schritt; jede Bedingung einzeln verletzt ergibt nicht Fixed (Unit-Tests); Scan des Standard-Branches setzt Funde in Behebung nicht selbst auf Fixed. Lücke B-19, OP-22; Nachtrag 24.12.2026: OP-22 entschieden (Option A), Rückweg nach Remediation Planned bei geschlossenem Pull Request, `not_resolved` und `scan_failed`, 5 neue Tests |
| AP-6.6 | erledigt 17.12.2026, mit echter App bestätigt 22.12.2026 | `POST /findings/{id}/remediations`, `GET /findings/{id}/remediation`, `GET /remediations/{id}`, `POST /remediations/{id}/refresh` (30 s, 429); Abschnitt "Automatic update" mit Schritten, Checks, Fehlergrund, Vorher-Nachher; Hauptversion nur mit Bestätigung; 14 API- und 4 Oberflächentests. Offen: `GET /remediations/{id}/report` (FR-RA-05); Nachtrag: Bericht seit AP-7.1 vorhanden, Abschnitt live in der Probe AP-6.2 geprüft (Bild `docs/images/2-finding-fixed.png`) |
| AP-6.7 | erledigt 22.12.2026 | `docs/threat-model.md` (19 Bedrohungen nach STRIDE), ADR-0012, ADR-0013 (Vorschlag, Contents nur lesen), Anleitung `docs/setup-own-repository.md`, Erklärnotiz `docs/notes/phase-6-remediation.md`. Offen: nächtlicher Kreislauf (braucht echte App); Nachtrag 22.12.2026: Fassung 1.0 mit T-20 bis T-25 (TLS, Datenbankrolle, Lieferkette, Freigabe, Secrets, Rückrollen); offen bleiben Rotation (AP-7.6) und der nächtliche Lauf (Variable `PUBLIC_URL`) |
| AP-7.1 | erledigt 17.12.2026 | Berichte byte-gleich (sortiert, UTC, UTF-8), JSON-Schemas unter `/api/v1/schemas/`, Behebungsbericht `GET /remediations/{id}/report` (FR-RA-05); Hypothesis-Test mit vertauschter Reihenfolge |
| AP-7.2 | erledigt 22.12.2026 | JSON-Logs ohne Query, Kopfzeilen und Cookies, Adresse auf /24 bzw. /48 gekürzt; `Retry-After` an der Tagesgrenze; Fehlerseite im Frontend; Tests für Kopfzeilen auf jeder Antwort, Tagesgrenze mit fester Uhr, Start ohne App-Schlüssel. Offen: `scripts/measure_memory.py` ausführen (braucht Basis-Images); Nachtrag 22.12.2026: Messung mit dem Release-Image 0.9.0 aus GHCR, höchstens 84 MiB (typescript 369 Pakete 82,2 MiB, fastapi-template 94 Pakete 82,1 MiB, flask 78 Pakete 83,5 MiB; Leerlauf etwa 81 MiB). Skript korrigiert: Datenbank-Host `db` im eigenen Netz, sonst greift die TLS-Pflicht |
| AP-7.3 | erledigt 17.12.2026 | TLS-Pflicht für Datenbankadressen außerhalb lokaler Hosts; `python -m gitv.tools.smoke` als Smoke-Test und wiederholbarer Seed; Rollen: Eigentümerrolle migriert, `gitv_app` ohne Schemarechte (Test seit AP-5.4) |
| AP-7.4 | erledigt 22.12.2026 | `deploy.yml` (Tag, Trivy, SBOM, GHCR, Freigabe, Migration, Deploy Hook mit Digest, Smoke, Rückrollen), `self-scan.yml` (nächtlich); Regeltests. Render baut den Commit des Tags statt des Images (ADR-0014, Änderung 22.12.2026). Erster echter Lauf 22.12.2026 mit `v0.9.0`: erster Push nach GHCR scheiterte mit `denied` (Paket ohne Actions-Zugriff, in den Paket-Einstellungen behoben), Neustart des Jobs, Trivy ohne kritische Funde, Release mit SBOM, Freigabe, Migration, Render baut Commit `857a25e`, `/health` meldet 0.9.0, Smoke-Test grün (npm 17 Funde statt 20 nach dem lodash-Update), kein Rückrollen; zweiter Lauf 24.12.2026 mit `v0.10.0`: ohne Nacharbeit grün, Freigabe durch den Inhaber, keine neue Migration, Render baut Commit `605e2bd`, Deploy-Job 96 s, `/health` und `/ready` melden 0.10.0, Smoke-Test grün, OP-22 damit live |
| AP-7.5 | vorbereitet 17.12.2026 | `site/` ohne Skripte mit `_headers`, Beispielbericht, Impressum und Datenschutz mit Platzhaltern (OP-3), `site.yml`; OP-14 entschieden (Limit-Zähler 48 h). Offen: Cloudflare-Projekt, eigene Angaben |
| AP-7.6 | Entwurf 17.12.2026 | `docs/operations.md` (Variablen, Grenzen, Ausliefern, Rückrollen, Rotation, Störungen, Aufbewahrung), ADR-0014 mit Ausweichplan. Offen: Grenzen im Konto prüfen (OP-7), Rotation durchführen |
| AP-7.7 | erledigt 24.12.2026 für die Live-Instanz | `docs/security-review.md`: Kopfzeilen und Fehlerantworten der Live-Instanz geprüft (alle erfüllt). Offen: Observatory, ZAP, Wiederholung nach Deploy; Nachtrag 22.12.2026: Wiederholung gegen 0.9.0 ohne Abweichung, Mozilla Observatory A+ (125, 12 von 12). Nachtrag 24.12.2026: ZAP Baseline 0 FAIL, 2 WARN (beide informativ, begründet), 60 PASS. Offen: Observatory für die Projektseite (nach AP-7.5) |
| AP-8.1 | fast fertig 22.12.2026 | README nach 06 Abschnitt 4 mit Ergebnissen (Datum je Wert), Architektur, Sicherheit, Schnellstart in drei Befehlen, English summary. Offen: Bildfolge, Projektseiten- und Videolink; Nachtrag 22.12.2026: Bildfolge mit drei Screenshots der echten Probe (`docs/images/`), Messwerte Speicher, Behebung, Observatory, Frischstart. Offen: Projektseiten- und Videolink |
| AP-8.2 | Drehbuch 17.12.2026 | Drehbuch in der Planung (`17_Portfolio-Texte.md`). Offen: Aufnahme |
| AP-8.3 | erledigt 22.12.2026 | `scripts/fresh-start.sh` (klonen, `docker compose --profile demo up`, Smoke-Test), Compose-Profil `demo` ohne Schlüssel, `links.yml` mit lychee. Offen: Lauf in leerem Ordner; Nachtrag 22.12.2026: Lauf aus GitHub in leeren Ordner grün (npm 52 Pakete und 20 Funde, python 16 und 18). Skript korrigiert: eigener Compose-Projektname, sonst hätte `down -v` das Datenbank-Volume eines lokalen Checkouts gelöscht |
| AP-8.4 | Entwurf 17.12.2026 | Lebenslaufzeilen deutsch und englisch, GitHub-Profil, Sprechtext für fünf Minuten, Stichworte zu den Gesprächsfragen (Planung, nicht im Repository). Offen: dreimal üben, einmal aufnehmen |
| AP-8.5 | vorbereitet 17.12.2026 | `CHANGELOG.md`, `docs/ai-assisted-development.md` mit Prüfweg und sechs Beispielen falscher Vorschläge. Offen: Release v1.0.0 nach den offenen Toren |
| AP-5.4 | erledigt 14.12.2026 (Integrationstests nur in CI, lokal kein Docker) | Migration 0003: Rolle `gitv_app` (NOLOGIN) mit Lese- und Schreibrechten, auf `audit_events` nur SELECT und INSERT; die App wechselt mit `GITV_DATABASE_ROLE=gitv_app` nach dem Verbinden in die Rolle, Migrationen laufen weiter als Eigentümer; API- und Integrationstests laufen als `gitv_app`; Bericht (JSON und Markdown) enthält die Prüfung der Hash-Kette mit erstem gebrochenem Eintrag; Warnung im Log, wenn die Rolle in Produktion fehlt; Nachtrag 22.12.2026: Auf Neon (PostgreSQL 18, Eigentümer ohne Superuser) bekam der Eigentümer in 0003 nur ADMIN ohne SET, daher scheiterte `SET ROLE gitv_app`, sobald `GITV_DATABASE_ROLE` gesetzt war; Migration 0006 vergibt SET, Test `test_app_role_owner.py` mit eigenem Cluster und Eigentümer wie bei Neon |
