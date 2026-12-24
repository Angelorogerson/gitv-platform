**GitV – Architektur (Arbeitskopie im Repository)**

Zusammengesetzt aus dem Planungspaket: 03 Software-Architektur, 10 Datenmodell, 11 API-Spezifikation. Änderungen hier zuerst eintragen und im Planungspaket nachziehen.

**GitV – 03 Software-Architektur (SAD)**

Stand: 11.12.2026. Version 1.1. Datenmodell, API und Sicherheit sind in eigene Dokumente umgezogen: 10, 11 und 12. Dieses Dokument beschreibt Aufbau, Abläufe, Technologien, Deployment und CI/CD.

**1. Grundsätze**

- *Ports und Adapter:* Der Kern (`domain`) kennt weder FastAPI noch PostgreSQL noch GitHub. Jeder Außenkontakt steckt hinter einer Schnittstelle (`ports`) mit einem echten Adapter und einer Attrappe für Tests.
- *Ein Ursprung:* Das Backend liefert das gebaute Frontend selbst aus. Es gibt nur eine Adresse, also kein CORS und keine Fremd-Cookies. Das ist sicherer und einfacher als zwei Dienste.
- *Kein fremder Code:* GitV lädt Dateien als Text und wertet sie aus. Paketmanager laufen nie auf dem GitV-Server.
- *Alles zu einem Commit:* Jede Aussage eines Scans bezieht sich auf genau einen Commit-SHA.

**2. Kontext**

```mermaid
flowchart LR
  U[Nutzer im Browser] --> G[GitV Web-App]
  G --> GH[GitHub REST API]
  G --> OSV[OSV API]
  G --> DB[(PostgreSQL bei Neon)]
  GH --> R[Ziel-Repository mit Workflow gitv-remediate]
  P[Projektseite, statisch] --> G
```

**3. Bausteine**

```mermaid
flowchart TB
  subgraph Schale
    API[api: FastAPI-Router]
    WEB[web: React-Build, statisch]
    JOB[jobs: Scan-Arbeiter]
  end
  subgraph Kern
    DI[dependencies: Parser, Normalisierung, Graph]
    VI[advisories: Gruppen, Schweregrad, Korrektur]
    PR[priority: Regeln und Begründung]
    RW[remediation: Zustände, Kandidat, Plan, Entwürfe]
    CV[verification: Check-Bewertung, Vorher-Nachher]
    RA[audit: Einträge, Kette, Berichte]
  end
  subgraph Ports
    P1[RepositoryHost]
    P2[AdvisorySource]
    P3[Store]
    P4[Clock]
  end
  subgraph Adapter
    A1[github]
    A2[osv]
    A3[postgres]
    A4[fakes und Aufzeichnungen]
  end
  API --> Kern
  JOB --> Kern
  Kern --> Ports
  Ports --> Adapter
```

**4. Ablauf eines Scans**

```mermaid
sequenceDiagram
  participant B as Browser
  participant A as API
  participant J as Scan-Arbeiter
  participant H as GitHub
  participant O as OSV
  participant D as Datenbank
  B->>A: POST /api/v1/scans {url}
  A->>H: Repository, Standard-Branch, Commit-SHA
  A->>D: vorhandenen Scan zum SHA suchen, sonst anlegen (queued)
  A-->>B: 202 mit Scan-ID (200 bei vorhandenem Scan)
  J->>D: nächsten Scan holen (SKIP LOCKED)
  J->>H: Dateibaum, Lockfiles zum SHA
  J->>J: parsen, normalisieren, Graph
  J->>O: Stapelabfrage, Details je Kennung
  J->>J: Gruppen, Schweregrad, Korrektur, Priorität
  J->>D: Pakete, Vorkommen, Funde, Audit
  B->>A: GET /api/v1/scans/{id} (alle 2 s)
  A-->>B: completed mit Zusammenfassung
```

**5. Ablauf einer Behebung**

```mermaid
sequenceDiagram
  participant N as Nutzer
  participant G as GitV
  participant H as GitHub
  participant W as Workflow im Ziel-Repo
  N->>G: Maßnahme update_direct bestätigen
  G->>H: workflow_dispatch gitv-remediate (Paket, Version, Branch)
  H->>W: Lauf startet
  W->>H: Update ausführen, Branch schieben
  G->>H: Lauf abfragen, dann Pull Request öffnen (GitHub App)
  H->>W: normale CI läuft am PR
  N->>G: Seite öffnen oder Aktualisieren
  G->>H: Check-Ergebnisse zum Kopf-Commit
  G->>G: Kopf-Commit scannen, FR-CV-03 und FR-CV-05 prüfen
  N->>H: Pull Request mergen
  G->>H: Standard-Branch scannen
  G->>G: Fund auf Fixed, Vorher-Nachher, Audit
```

**5a. Zustände eines Fundes (FR-RW-01, FR-RW-02, AP-5.1)**

Umgesetzt als reine Funktion in `backend/src/gitv/domain/remediation/workflow.py`: `transition(Zustand, Ereignis, Kontext)` ergibt den neuen Zustand mit den zu speichernden Angaben oder einen Fehler. Jeder Übergang, der hier fehlt, wird mit `invalid_transition` abgelehnt; fehlende Pflichtangaben mit `validation_error`. Die vollständige Matrix (8 Zustände, 13 Ereignisse, 2 Auslöser) steht in `tests/unit/test_workflow.py`.

```mermaid
stateDiagram-v2
    [*] --> Open
    Open --> Triaged: triage (Nutzer)
    Open --> RemediationPlanned: plan, Maßnahme (Nutzer)
    Triaged --> RemediationPlanned: plan, Maßnahme (Nutzer)
    Open --> AcceptedRisk: Begründung, Ablauf bis 180 Tage (Nutzer)
    Triaged --> AcceptedRisk: Begründung, Ablauf bis 180 Tage (Nutzer)
    RemediationPlanned --> AcceptedRisk: Begründung, Ablauf bis 180 Tage (Nutzer)
    Open --> FalsePositive: Begründung (Nutzer)
    Triaged --> FalsePositive: Begründung (Nutzer)
    RemediationPlanned --> ChangeProposed: PR-Nummer (Nutzer oder System)
    ChangeProposed --> ValidationRunning: Checks gelesen (System)
    ValidationRunning --> Fixed: Nachweise nach FR-CV-05 (System)
    ValidationRunning --> RemediationPlanned: failed, no_checks, not_resolved, scan_failed (System)
    ChangeProposed --> RemediationPlanned: PR ohne Merge geschlossen (System)
    ValidationRunning --> RemediationPlanned: PR ohne Merge geschlossen (System, OP-22)
    Fixed --> Open: Fund taucht wieder auf (System)
    FalsePositive --> Open: Fund taucht wieder auf (System)
    AcceptedRisk --> Open: abgelaufen oder Schweregrad gestiegen (System)
```

Nicht im Diagramm, um es lesbar zu halten: Aus jedem Zustand außer Fixed führt "Fund im Scan des Standard-Branches verschwunden" (System) nach Fixed, mit dem Vermerk "not confirmed by CI".

**6. Technologien**

| Bereich | Wahl | Begründung |
|---|---|---|
| Backend | Python 3.13, FastAPI, Pydantic v2 | Wie von dir vorgesehen; typisierte Schnittstellen, OpenAPI automatisch |
| Pakete | uv | Lockfile, schnell, und `uv.lock` ist zugleich Testobjekt |
| Datenbank | PostgreSQL 16+, SQLAlchemy 2, psycopg 3, Alembic | Eine Datenbank für Daten, Warteschlange und Audit |
| HTTP | httpx, respx für Aufzeichnungen | Zeitlimits, Wiederholung, testbar ohne Netz |
| Versionen | `packaging` (PEP 440), `semver` oder `nodesemver` | Nicht selbst nachbauen |
| CVSS | Bibliothek `cvss` | Basiswert aus Vektor |
| Frontend | React 19, TypeScript, Vite, TanStack Query, React Router | Wie von dir vorgesehen; Query übernimmt das Nachfragen des Scan-Status |
| Stil | Tailwind CSS mit wenigen eigenen Bausteinen | Kein großes UI-Paket nötig |
| Tests | pytest, Hypothesis, Testcontainers, Schemathesis, Vitest, Testing Library, Playwright | Siehe 04 je Phase |
| Qualität | ruff, mypy, ESLint, pre-commit, gitleaks | Ab Phase 0 |
| Betrieb | Docker (mehrstufig), GitHub Actions, Render, Neon, Cloudflare Pages | Abschnitt 9 |

Bewusst nicht: Celery oder Redis (ein Arbeiter mit PostgreSQL genügt), GraphQL, Microservices, ein fertiges Scanner-Paket als Kern.

**7. Ordnerstruktur**

- `backend/src/gitv/domain/` – `dependencies/`, `advisories/`, `priority/`, `remediation/`, `verification/`, `audit/`; nur Standardbibliothek und die Versionsbibliotheken
- `backend/src/gitv/ports/` – `repository_host.py`, `advisory_source.py`, `store.py`, `clock.py`
- `backend/src/gitv/adapters/` – `github/`, `osv/`, `postgres/`, `fakes/`
- `backend/src/gitv/services/` – `scan_service.py`, `remediation_service.py`, `report_service.py`
- `backend/src/gitv/api/` – Router, Fehlerformat, Anmeldung, Rate-Limit, Sicherheitskopfzeilen
- `backend/src/gitv/jobs/` – Arbeiter-Schleife
- `backend/tests/` – `unit/`, `integration/`, `api/`, `fixtures/lockfiles/`, `fixtures/osv/`, `fixtures/github/`
- `backend/migrations/`
- `frontend/src/` – `pages/`, `components/`, `api/` (aus OpenAPI erzeugte Typen), `tests/`
- `e2e/` – Playwright
- `site/` – statische Projektseite
- `docs/` – `adr/`, `architecture.md`, `threat-model.md`, `operations.md`, `comparison-osv-scanner.md`
- `.github/workflows/` – `ci.yml`, `e2e.yml`, `deploy.yml`, `nightly-loop.yml`, `self-scan.yml`
- `remediation-workflow/gitv-remediate.yml` – Vorlage für Ziel-Repositories

**8. Qualitätsziele, Entscheidungen und zugehörige Dokumente**

Die Architektur dient vor allem diesen Qualitätsanforderungen aus 08:

| Qualitätsziel | Anforderung | Antwort der Architektur |
|---|---|---|
| Testbarkeit | NFA-08 | Ports und Adapter; Kern ohne Netz und Datenbank; Attrappen und Aufzeichnungen |
| Sicherheit | NFA-06 | Feste Zielhosts, kein fremder Code, ein Ursprung, GitHub App mit minimalen Rechten |
| Nachvollziehbarkeit | NFA-15 | Alles zu einem Commit; Audit nur anhängend; reproduzierbare Berichte |
| Portabilität und Kosten | NFA-12, NFA-14 | Ein Docker-Image, Zustand nur in PostgreSQL, kostenlose Dienste mit Ausweichplan |
| Robustheit im kostenlosen Betrieb | NFA-04, NFA-05 | Arbeiter im Web-Prozess mit Wiederaufnahme, Abfrage statt Webhooks |

- Entscheidungen: ADR-0001 bis ADR-0015, Liste mit Kurzbegründung in 06 Abschnitt 3.
- Datenmodell: 10. API: 11. Sicherheit und Datenschutz: 12. Teststrategie: 13.

**9. Deployment: kostenlos, sicher, öffentlich erreichbar**

*Zielbild*

| Teil | Dienst | Kostenlos laut Recherche (Datum) | Rolle |
|---|---|---|---|
| Web-App (API und Frontend in einem Image) | Render Free Web Service | 512 MB RAM, 0,1 CPU, 750 Instanzstunden je Monat, schläft nach 15 Minuten ohne Anfrage, Aufwachen etwa eine Minute, Dateisystem flüchtig (Render-Doku, Abruf 11.12.2026) | Die Anwendung |
| Datenbank | Neon Free | 1 GB je Projekt, 100 CU-Stunden je Monat, Pause nach 5 Minuten, kein Ablaufdatum, keine Überschreitungskosten (Neon-FAQ, Stand November 2026) | Alle Daten |
| Projektseite | Cloudflare Pages Free | 500 Builds je Monat, unbegrenzte Bandbreite, eigene Kopfzeilen über `_headers` (Cloudflare-Doku, Stand 05.09.2026) | Immer erreichbare Einstiegsseite mit Video, Beispielbericht und Knopf "Demo öffnen" |
| CI/CD | GitHub Actions | Kostenlos für öffentliche Repositories | Tests, Image, Deploy, nächtlicher Kreislauf |
| Image-Ablage | GitHub Container Registry | Kostenlos für öffentliche Images | Nachvollziehbare, signierbare Images |
| Demo-Repositories | GitHub | Kostenlos | Zwei öffentliche Repos mit absichtlich alten Abhängigkeiten |

Warum diese Aufteilung:

- Die Projektseite ist immer sofort da, auch wenn die Anwendung schläft. Ein Recruiter sieht in fünf Sekunden Video und Beispielbericht und kann die Demo öffnen, während sie aufwacht.
- Die Anwendung selbst hat genau einen Ursprung. Das vermeidet CORS-Fehler und Probleme mit Fremd-Cookies bei der Anmeldung.
- Keine Kreditkarte nötig. Kein Dienst kann unbemerkt Kosten erzeugen: Render und Neon blockieren bei Überschreitung, statt abzurechnen.

*Was der kostenlose Betrieb bedeutet und wie die Architektur darauf antwortet*

| Grenze | Folge | Antwort |
|---|---|---|
| Dienst schläft | Erster Aufruf dauert etwa eine Minute | Hinweis auf Projektseite und Startseite; Knopf "Demo öffnen" weckt den Dienst; Smoke-Test in CI kennt die Wartezeit |
| Kein Hintergrunddienst | Kein dauernd laufender Arbeiter | Der Scan-Arbeiter läuft als Schleife im Web-Prozess; nach dem Aufwachen nimmt er liegengebliebene Scans wieder auf (Status `queued` oder `running` älter als 5 Minuten) |
| 512 MB RAM, 0,1 CPU | Große Lockfiles sind langsam | Limits aus FR-RC-04; ein Scan zur Zeit; Speicher im Container messen (AP-7.2) |
| Flüchtiges Dateisystem | Nichts lokal speichern | Alles in PostgreSQL; keine Dateien, keine SQLite |
| Datenbank pausiert | Erste Abfrage langsam | Verbindungsaufbau mit Wiederholung; `/ready` prüft die Datenbank |
| Keine Webhooks zuverlässig | Kein sofortiges Update | Abfrage auf Anforderung (FR-CV-02) |
| GitHub-Kontingent | Viele Scans erschöpfen das Token | Tagesgrenze, Speicher je Commit, klare Meldung `rate_limited` |

*Demo für Besucher*

- Ohne Anmeldung: beliebiges öffentliches Repository scannen (mit Limits) und den vollständigen, bereits durchlaufenen Kreislauf der beiden Demo-Repos ansehen (Funde, Plan, Pull Request, Checks, Vorher-Nachher, Verlauf).
- Mit Anmeldung, aber ohne App: Zustände und Entwürfe für eigene öffentliche Repositories nur ansehen; keine Schreibrechte.
- Echte Pull Requests: nur für Repositories mit installierter App. Die App ist nicht öffentlich installierbar ("Only on this account"), also praktisch nur deine Demo-Repos.
- Ein nächtlicher Workflow setzt ein Demo-Repo auf den alten Stand zurück und lässt den Kreislauf einmal durchlaufen. So ist die Demo jeden Tag frisch und zugleich ein End-to-End-Test der Live-Instanz.

*Sicherheit im Betrieb, Daten und Recht*

- Die Anforderungen an den sicheren Betrieb (HTTPS, Kopfzeilen, Geheimnisse, Datenbankrollen, Container, Deploy nur aus CI, Logs, Schlüsselrotation, Prüfung der Live-Instanz) stehen als SEC-12 bis SEC-19 in 12.
- Gespeicherte Daten, Impressum, Datenschutzerklärung und Datensicherung stehen als DS-01 bis DS-06 in 12.

*Ausweichplan, falls ein kostenloser Dienst wegfällt*

| Fällt weg | Ausweichen auf | Aufwand |
|---|---|---|
| Render Free | Google Cloud Run (dauerhaft kostenloses Kontingent laut Preisseite, aber Abrechnungskonto nötig; Budgetalarm setzen) oder Koyeb (Angebot vorher prüfen) | 2 bis 3 Stunden, weil alles im Docker-Image liegt |
| Neon Free | Supabase Free (pausiert nach einer Woche Inaktivität) | 1 Stunde, nur Verbindungsadresse und Rollen |
| Cloudflare Pages | GitHub Pages | 30 Minuten |
| Alles | Video und `docker compose up` aus dem README | bereits vorhanden |

Die Unabhängigkeit vom Hoster ist eine Architekturentscheidung: Ein Docker-Image, Konfiguration nur über Umgebungsvariablen, Zustand nur in PostgreSQL.

**10. CI/CD**

| Workflow | Auslöser | Inhalt |
|---|---|---|
| `ci.yml` | jeder Push und Pull Request | Backend: ruff, mypy, Unit, Integration (Testcontainers), API mit Schemathesis; Frontend: ESLint, Typprüfung, Vitest, Build; gitleaks; `pip-audit`, `npm audit` |
| `e2e.yml` | Pull Request auf `main` | Docker Compose mit Attrappen, Playwright |
| `self-scan.yml` | wöchentlich und bei Änderung der Lockfiles | GitV scannt das eigene Repository über die eigene Kernbibliothek; Ergebnis als Zusammenfassung; P1 lässt den Lauf scheitern |
| `deploy.yml` | Tag `v*`, Environment `production` mit Freigabe | Image bauen, Trivy, SBOM, nach GHCR schieben, Migration, Deploy-Hook, Smoke-Test, bei Fehler zurückrollen |
| `nightly-loop.yml` | täglich nachts, zusätzlich von Hand | Demo-Repo zurücksetzen, Kreislauf gegen die Live-Instanz, Ergebnis als Badge im README |
| `site.yml` | Änderung in `site/` | Projektseite nach Cloudflare Pages |
| CodeQL, Dependabot | laufend | Standardfunktionen von GitHub |

Hinweis: GitHub deaktiviert zeitgesteuerte Workflows in Repositories ohne Aktivität nach einiger Zeit (nach meinem Kenntnisstand 60 Tage). Der nächtliche Lauf erzeugt deshalb keinen Commit im GitV-Repository; im Betriebshandbuch steht, wie man ihn wieder einschaltet.

**GitV – 10 Datenmodell**

Stand: 11.12.2026. Version 1.0. Herausgelöst aus dem früheren Abschnitt 8 des Architekturdokuments (03) und um Beziehungen und Wertelisten ergänzt, soweit sie in 02 und 03 festgelegt sind. Spaltentypen und Längen sind im Paket nicht festgelegt und werden hier nicht erfunden; sie werden in AP-3.1 festgelegt und hier nachgetragen (OP-12).

**1. Grundsätze**

- Eine PostgreSQL-Datenbank für Fachdaten, Warteschlange und Audit. (ADR-0008, 03)
- Jeder Scan bezieht sich auf genau einen Commit-SHA. (FR-RC-03)
- Der Fund ist langlebig; das Vorkommen gehört zu einem Scan. (02 Abschnitt 2, FR-VI-08)
- Audit-Einträge werden nur angehängt. (FR-RA-02)
- Keine Dateien außerhalb der Datenbank; das Dateisystem des Hosters ist flüchtig. (03 Deployment)

**2. Beziehungen**

```mermaid
erDiagram
  users ||--o{ sessions : hat
  users ||--o{ risk_decisions : trifft
  repositories ||--o{ scans : hat
  repositories ||--o{ findings : hat
  repositories ||--o{ audit_events : betrifft
  scans ||--o{ components : enthaelt
  scans ||--o{ occurrences : enthaelt
  components ||--o{ occurrences : betroffen_in
  findings ||--o{ occurrences : tritt_auf_als
  findings ||--o{ remediations : wird_behoben_durch
  findings ||--o{ risk_decisions : hat
  findings ||--o{ audit_events : betrifft
  scans ||--o{ remediations : vorher_nachher
```

Abgeleitet aus den Fremdschlüsselspalten der Tabelle in Abschnitt 3. `advisories` und `rate_limits` haben keine Fremdschlüssel.

**3. Tabellen**

| Tabelle | Zweck | Spalten laut Paket | Schlüssel und Beziehungen |
|---|---|---|---|
| `users` | Angemeldete Nutzer | id, github_id, login, created_at | Primärschlüssel id |
| `sessions` | Serverseitige Sitzungen | id (Zufallswert, nur als Hash gespeichert), user_id, expires_at | verweist auf `users` |
| `repositories` | Verbundene Repositories | id, owner, name, default_branch, installation_id (leer ohne App) | Primärschlüssel id |
| `scans` | Ein Scan je Commit und Anlass | id, repository_id, commit_sha, status, trigger, started_at, finished_at, notices (JSON), gitv_version | verweist auf `repositories` |
| `components` | Pakete eines Scans | id, scan_id, ecosystem, name, version, purl, lockfile_path, is_direct, scope, path (JSON), other_paths_count; dazu je ein Merkmal für `optional` (FR-DI-07) und `unparsable` (FR-DI-03), Name und Typ in AP-3.1 (OP-12) | verweist auf `scans` |
| `advisories` | Zwischenspeicher der OSV-Details | osv_id, modified, payload (JSON), fetched_at | Primärschlüssel osv_id |
| `findings` | Der langlebige Fund | id, repository_id, ecosystem, package_name, group_key, aliases (JSON), state, severity, cvss_score, priority, first_seen_scan, last_seen_scan | verweist auf `repositories` und zweimal auf `scans` |
| `occurrences` | Fund in einem Scan | id, finding_id, scan_id, component_id, fixed_version, fix_available, priority, reasons (JSON) | verweist auf `findings`, `scans`, `components` |
| `remediations` | Ein Behebungsversuch | id, finding_id, action, target_version, major_update, branch, pr_number, workflow_run_id, validation, checks (JSON), before_scan_id, after_scan_id | verweist auf `findings` und zweimal auf `scans` |
| `risk_decisions` | Begründete Ausnahmen | id, finding_id, kind, reason, expires_at, user_id | verweist auf `findings` und `users` |
| `audit_events` | Verlauf, nur anhängend | id, repository_id, finding_id, at, actor, type, old_value, new_value, reason, refs (JSON), prev_hash, hash | verweist auf `repositories` und `findings` |
| `rate_limits` | Zähler für Limits, die einen Neustart überleben | key, window_start, count | – |

**4. Wertelisten**

| Spalte | Werte | Quelle |
|---|---|---|
| `scans.status` | `queued`, `running`, `completed` sowie die Ergebnisse `no_supported_manifests`, `rate_limited`, `advisory_source_unavailable`, `not_found_or_private` | 03 Ablauf eines Scans, FR-RC-05 bis FR-RC-07, FR-VI-07. Ob Fehlerergebnisse eigene Statuswerte oder ein eigenes Feld sind, ist nicht festgelegt: OP-12 |
| `scans.trigger` | `manual`, `verification` | 03 |
| `scans.notices` | Hinweise wie `unsupported_lockfile_version`, `not_evaluated`, `archived`, übersprungene Dateien, `unparsable` | FR-RC-04, FR-RC-06, FR-DI-03, FR-DI-05, FR-DI-10 |
| `components.ecosystem` | npm, PyPI | 02 Abschnitt 1 |
| `components.scope` | `prod`, `dev` | FR-DI-07 |
| `findings.state` | Open, Triaged, Remediation Planned, Change Proposed, Validation Running, Fixed, Accepted Risk, False Positive | FR-RW-01 |
| `findings.severity` | Critical, High, Medium, Low, Unknown | FR-VI-05 |
| `findings.priority`, `occurrences.priority` | 1 bis 4 (Anzeige P1 bis P4) | FR-PR-04 |
| `occurrences.reasons` | Begründungszeilen als Schlüssel und Parameter, nicht als fertiger Satz | 04 Phase 3 Schritt 2, FR-PR-05 |
| `remediations.action` | `update_direct`, `update_parent`, `no_fix_monitor`, `manual` | FR-RW-04 |
| `remediations.validation` | `pending`, `passed`, `failed`, `no_checks` | FR-CV-03 |
| `risk_decisions.kind` | `accepted_risk`, `false_positive` | FR-RW-02 |
| `audit_events.actor` | Nutzer oder `system` | FR-RA-01 |
| `audit_events.type` | Arten laut FR-RA-01 (Scan, Zustandswechsel, Prioritätsänderung, angestoßener Workflow, geöffneter Pull Request); die genauen Bezeichner sind nicht festgelegt: OP-12 | FR-RA-01 |

**5. Integritätsregeln**

- Eindeutig in `findings`: (`repository_id`, `ecosystem`, `package_name`, `group_key`). (03, FR-VI-08)
- Eindeutig in `scans`: (`repository_id`, `commit_sha`, `trigger`) für laufende und fertige Scans, damit derselbe Commit nicht mehrfach untersucht wird. (03)
- `audit_events`: Die Rolle der Anwendung hat nur `INSERT` und `SELECT`; jeder Eintrag trägt den SHA-256-Wert aus seinem Inhalt und dem Wert des Vorgängers. (FR-RA-02, FR-RA-03)
- `risk_decisions.expires_at` liegt bei `accepted_risk` höchstens 180 Tage in der Zukunft. (FR-RW-02)
- `advisories`: Einträge älter als 24 Stunden werden neu geladen. (04 Phase 2, 05 AP-2.6)
- Scans im Status `running`, die älter als 5 Minuten sind, werden wieder auf `queued` gesetzt. (03 Deployment, 05 AP-3.3)

**6. Rollen in der Datenbank**

| Rolle | Rechte | Quelle |
|---|---|---|
| `gitv_migrate` | Schemaänderungen, nur im Deploy | 12, 04 Phase 7 |
| `gitv_app` | Keine Schemarechte; auf `audit_events` nur `INSERT` und `SELECT` | FR-RA-02, 12 |

**7. Migrationen laut Plan**

| Zeitpunkt | Tabellen | Quelle |
|---|---|---|
| Phase 2 | Einrichtung von Alembic, `advisories` | 05 AP-2.6 |
| Phase 3 | `repositories`, `scans`, `components`, `findings`, `occurrences`, `audit_events`, `rate_limits` | 05 AP-3.1 |
| Phase 5 | `users`, `sessions` | 05 AP-5.5 |
| Phase 5 | `risk_decisions` | 05 AP-5.6 |
| Phase 6 | `remediations` | 05 AP-6.4 |

Zuordnung nach der Entscheidung vom 11.12.2026 (OP-10).

**8. Befunde der Prüfung zu diesem Dokument**

- B-03: erledigt am 11.12.2026; Zuordnung siehe Abschnitt 7. (OP-10)
- B-04: erledigt am 11.12.2026; die beiden Merkmale stehen in `components`, Name und Typ folgen in AP-3.1. (OP-12)
- B-05: Spaltentypen, Längen, Pflichtfelder, die Trennung von Status und Fehlerergebnis in `scans` und die Bezeichner der Audit-Arten werden in AP-3.1 festgelegt. (OP-12)
- Aufbewahrung und Löschung (zum Beispiel alte Scans, abgelaufene Sitzungen, Nutzerkonto) werden in AP-7.5 entschieden. (OP-14)

**GitV – 11 API-Spezifikation**

Stand: 11.12.2026. Version 1.0. Herausgelöst aus dem früheren Abschnitt 9 des Architekturdokuments (03) und je Endpunkt um das ergänzt, was sich aus 02, 03 und 05 ableiten lässt. Die genauen Feldnamen der Antworten sind im Paket nicht festgelegt; sie entstehen in AP-4.1 als OpenAPI-Beschreibung. Hier steht deshalb der fachliche Inhalt, nicht ein erfundenes Schema. Ab AP-4.1 ist `openapi.json` die verbindliche Quelle für Feldnamen; dieses Dokument wird danach nachgetragen (OP-13).

**1. Grundregeln**

| Thema | Regel | Quelle |
|---|---|---|
| Präfix | `/api/v1` | 03 |
| Ursprung | API und Oberfläche unter einer Adresse; kein CORS | ADR-0003 |
| Fehlerformat | Problem Details nach RFC 9457 mit eigenem Feld `code` | 03 |
| Listen | seitenweise mit `limit` (höchstens 100) und `cursor` | 03 |
| Zeiten | UTC nach ISO 8601 | 03 |
| Beschreibung | OpenAPI unter `/api/v1/openapi.json`; in Produktion keine interaktive Dokumentation mit Testfunktion | 03, 12 |
| Anmeldung | Sitzungs-Cookie nach Anmeldung über GitHub | ADR-0011 |
| Schreibende Aufrufe | nur mit Sitzungs-Cookie und CSRF-Kopfzeile | 03 |
| Berechtigung | Schreibende Aufrufe nur für Repositories, deren App-Installation dem Nutzer gehört; geprüft bei GitHub, nicht aus der Eingabe | 12 |
| Limits | 5 Scans je Stunde und IP; 200 Scans je Tag gesamt; Warteschlange höchstens 20; Aktualisieren einer Behebung höchstens alle 30 Sekunden | 12, FR-CV-02 |

**2. Endpunkte der Stufe A (ohne Anmeldung)**

| Methode und Pfad | Zweck | Eingabe | Antwortinhalt | Fehler |
|---|---|---|---|---|
| `POST /scans` | Scan für eine Repository-Adresse anlegen | Adresse des Repositorys | 202 mit Scan-Kennung; bei bereits untersuchtem Commit der vorhandene Scan | 422 `invalid_repository_url`; 429 bei Limit; 503 `queue_full` |
| `GET /scans/{id}` | Status und Zusammenfassung | – | Status, Repository, Commit-SHA, Zeiten, Hinweise, Zahl der Pakete, Funde nach Priorität | 404 |
| `GET /scans/{id}/findings` | Funde eines Scans | Filter Priorität, Schweregrad, Scope, direkt/indirekt, Zustand; Sortierung; `limit`, `cursor` | Liste der Funde mit den Angaben aus Z2, sortiert nach FR-PR-06 | 404, 422 |
| `GET /scans/{id}/components` | Pakete des Scans | `limit`, `cursor` | Pakete mit Ökosystem, Name, Version, Package-URL, Lockfile, direkt, Scope, Pfad | 404 |
| `GET /scans/{id}/report?format=json\|md` | Scanbericht | Format | Bericht nach FR-RA-04 | 404; 409 solange der Scan läuft |
| `GET /repositories/{owner}/{repo}` | Übersicht eines Repositorys | – | Letzte Scans, offene Funde | 404 |
| `GET /repositories/{owner}/{repo}/compare?base=&head=` | Vergleich zweier Scans | zwei Scan-Kennungen | neue, behobene, unveränderte Funde, geänderte Pakete (FR-CV-06) | 404, 422 |
| `GET /findings/{id}` | Ein Fund | – | Paket, Version, Pfad, Kennungen mit Links, Schweregrad mit Herkunft, Priorität mit Begründung, korrigierte Version, Zustand, Plan, Verlauf | 404 |
| `GET /findings/{id}/drafts` | Issue- und PR-Entwurf | – | Texte nach FR-RW-06 | 404 |
| `GET /health`, `GET /ready` | Betrieb | – | Lebendigkeit; Bereitschaft einschließlich Datenbank | 503 |

**3. Endpunkte der Stufe B**

| Methode und Pfad | Zweck | Anmeldung | Eingabe | Antwortinhalt | Fehler |
|---|---|---|---|---|---|
| `GET /auth/login` | Anmeldung bei GitHub beginnen | – | – | Weiterleitung mit `state` | – |
| `GET /auth/callback` | Rückruf von GitHub | – | Code, `state` | Sitzung, Weiterleitung | 400 bei falschem `state` |
| `POST /auth/logout` | Abmelden | ja | – | Sitzung beendet | 401 |
| `GET /me` | Angemeldeter Nutzer | ja | – | Login | 401 |
| `POST /findings/{id}/transitions` (AP-5.6) | Zustand ändern | ja, eigene Installation | Zielzustand und Pflichtangaben nach FR-RW-02 (Maßnahme, Begründung, Ablaufdatum, PR-Nummer) | neuer Zustand, erlaubte nächste Zustände | 401, 403, 409 `invalid_transition`, 422 |
| `POST /findings/{id}/remediations` (AP-6.6) | Update anstoßen | ja, mit App | Bestätigung bei Hauptversionssprung | Behebung mit Branch und Stand | 401, 403, 409, 422 `major_update_needs_confirmation` |
| `POST /remediations/{id}/refresh` (AP-6.6) | Workflow-Lauf, Pull Request und Checks neu lesen, gegebenenfalls scannen | ja | – | Stand der Behebung, Bewertung, Checks mit Ergebnis und Link | 401, 403, 429 |
| `GET /remediations/{id}/report?format=json\|md` | Behebungsbericht | nein | Format | Bericht nach FR-RA-05 | 404 |

Die erlaubten nächsten Zustände liefert die API; die Oberfläche berechnet sie nicht selbst. (05 AP-5.6)

**4. Katalog der fachlichen Codes**

| Code | Art | Bedeutung | Quelle |
|---|---|---|---|
| `invalid_repository_url` | Fehler, 422 | Adresse entspricht nicht dem Muster | FR-RC-01 |
| `queue_full` | Fehler, 503 | Warteschlange hat 20 Einträge | 12 |
| `invalid_transition` | Fehler, 409 | Zustandsübergang nicht erlaubt | FR-RW-02 |
| `major_update_needs_confirmation` | Fehler, 422 | Hauptversionssprung ohne Bestätigung | FR-RW-07 |
| `no_supported_manifests` | Scan-Ergebnis | Kein unterstütztes Lockfile gefunden | FR-RC-05 |
| `not_found_or_private` | Scan-Ergebnis | Repository nicht vorhanden oder privat | FR-RC-06 |
| `rate_limited` | Scan-Ergebnis | GitHub-Kontingent erschöpft, mit Uhrzeit der Rücksetzung | FR-RC-07 |
| `advisory_source_unavailable` | Scan-Ergebnis | OSV nach drei Versuchen nicht erreichbar | FR-VI-07 |
| `archived` | Hinweis im Scan | Repository ist archiviert | FR-RC-06 |
| `unsupported_lockfile_version` | Hinweis im Scan | `package-lock.json` Version 1 | FR-DI-05 |
| `not_evaluated` | Hinweis im Scan | Nicht gepinnte Zeilen, Verweise, URLs in `requirements.txt` | FR-DI-10 |
| `unparsable` | Markierung am Paket | Version nicht lesbar, nicht abgeglichen | FR-DI-03 |
| `major_update` | Markierung am Kandidaten | Kandidat in höherer Hauptversion | FR-RW-03 |

**5. Befunde der Prüfung zu diesem Dokument**

- B-06: Für 401, 403, 404, 429 und für die 409-Fälle der Behebung (zum Beispiel Branch oder Pull Request existiert bereits, 04 Phase 6 Tests) sind keine Werte für `code` festgelegt. (OP-13)
- B-07: Die Feldnamen der Antworten und die Form der Eingaben sind nicht festgelegt; verbindlich ist ab AP-4.1 die OpenAPI-Beschreibung. (OP-13)
- B-14: Die schreibenden Endpunkte der Stufe B waren keinem Arbeitspaket zugeordnet; seit 11.12.2026 stehen sie in AP-5.6 und AP-6.6. (OP-10)
- B-08: Der Adapter erhält in AP-6.4 `list_installation_repos(user)`; ein Endpunkt, der dem Nutzer seine Repositories mit Installation zeigt, ist nicht vorgesehen. Ob er gebraucht wird, ist nicht festgelegt. (OP-13)
