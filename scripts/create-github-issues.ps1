# Creates milestones, labels and one issue per work package (AP) on GitHub.
# Prerequisites: GitHub CLI installed (winget install GitHub.cli) and logged in (gh auth login).
# Run once from the repository root after the repository exists on GitHub:
#   powershell -ExecutionPolicy Bypass -File scripts/create-github-issues.ps1
$ErrorActionPreference = 'Stop'
$repo = gh repo view --json nameWithOwner -q .nameWithOwner
Write-Host "Repository: $repo"
gh label create 'Du' --color '0e8a16' --description 'Core work, written by hand, test-first' --force | Out-Null
gh label create 'Agent' --color '1d76db' --description 'Built by a coding agent, reviewed line by line' --force | Out-Null
gh label create 'later' --color 'cccccc' --description 'Idea for after v1.0.0' --force | Out-Null
$existing = gh api "repos/$repo/milestones?state=all&per_page=100" | ConvertFrom-Json
function Get-Milestone([string]$title) {
  $m = $existing | Where-Object { $_.title -eq $title }
  if (-not $m) { $m = gh api "repos/$repo/milestones" -f title=$title | ConvertFrom-Json; $script:existing += $m }
  return $m.title
}
$ms = Get-Milestone 'Phase 0 - Fundament und erste Online-Stellung'
gh issue create --title 'AP-0.1: Repository, Lizenz, README-Gliederung, Branch-Schutz, Issues und Milestones' --label 'Du' --milestone $ms --body ('Arbeitspaket AP-0.1 (Du, 2 h).' + "`n`n" + 'Abnahme: Repository öffentlich; `main` geschützt; Milestones 0 bis 8 angelegt' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-0.1'
$ms = Get-Milestone 'Phase 0 - Fundament und erste Online-Stellung'
gh issue create --title 'AP-0.2: Backend-Gerüst mit uv, ruff, mypy, pytest, pre-commit, gitleaks' --label 'Agent' --milestone $ms --body ('Arbeitspaket AP-0.2 (Agent, 2 h).' + "`n`n" + 'Abnahme: `uv run pytest` grün; Hook blockiert eine Testdatei mit Schein-Schlüssel' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-0.2'
$ms = Get-Milestone 'Phase 0 - Fundament und erste Online-Stellung'
gh issue create --title 'AP-0.3: Frontend-Gerüst mit Vite, React, TypeScript, ESLint, Vitest' --label 'Agent' --milestone $ms --body ('Arbeitspaket AP-0.3 (Agent, 1,5 h).' + "`n`n" + 'Abnahme: `npm run build` und `npm test` grün' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-0.3'
$ms = Get-Milestone 'Phase 0 - Fundament und erste Online-Stellung'
gh issue create --title 'AP-0.4: Docker Compose mit PostgreSQL; `ci.yml`' --label 'Agent' --milestone $ms --body ('Arbeitspaket AP-0.4 (Agent, 2 h).' + "`n`n" + 'Abnahme: CI grün in unter 5 Minuten' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-0.4'
$ms = Get-Milestone 'Phase 0 - Fundament und erste Online-Stellung'
gh issue create --title 'AP-0.5: Zwei Demo-Repos mit alten Abhängigkeiten, Tests, eigener CI' --label 'Du' --milestone $ms --body ('Arbeitspaket AP-0.5 (Du, 2,5 h).' + "`n`n" + 'Abnahme: Je Repo mindestens 3 Schwachstellen laut OSV-Scanner, davon je eine direkt/prod, indirekt, dev; Ausgabe gesichert' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-0.5'
$ms = Get-Milestone 'Phase 0 - Fundament und erste Online-Stellung'
gh issue create --title 'AP-0.6: Dockerfile, Neon, Render, `/health` online' --label 'Du' --milestone $ms --body ('Arbeitspaket AP-0.6 (Du, 2 h).' + "`n`n" + 'Abnahme: Öffentliche Adresse antwortet; keine Geheimnisse im Repository' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-0.6'
$ms = Get-Milestone 'Phase 1 - Repository Connector und Dependency Intelligence'
gh issue create --title 'AP-1.1: `RepoRef` und URL-Prüfung (FR-RC-01, FR-RC-02)' --label 'Du' --milestone $ms --body ('Arbeitspaket AP-1.1 (Du, 2 h).' + "`n`n" + 'Abnahme: Tests für 20 gültige und ungültige Schreibweisen' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-1.1'
$ms = Get-Milestone 'Phase 1 - Repository Connector und Dependency Intelligence'
gh issue create --title 'AP-1.2: Port `RepositoryHost`, GitHub-Adapter lesend, Aufzeichnungen' --label 'Agent' --milestone $ms --body ('Arbeitspaket AP-1.2 (Agent, 5 h).' + "`n`n" + 'Abnahme: Metadaten, SHA, Baum, Dateien; Fehler nach FR-RC-06 und FR-RC-07; keine Token in Aufzeichnungen' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-1.2'
$ms = Get-Milestone 'Phase 1 - Repository Connector und Dependency Intelligence'
gh issue create --title 'AP-1.3: Lockfile-Suche und Ökosystem-Erkennung (FR-RC-04, FR-RC-05, FR-DI-12)' --label 'Du' --milestone $ms --body ('Arbeitspaket AP-1.3 (Du, 2 h).' + "`n`n" + 'Abnahme: Limits und übersprungene Ordner getestet' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-1.3'
$ms = Get-Milestone 'Phase 1 - Repository Connector und Dependency Intelligence'
gh issue create --title 'AP-1.4: Parser `package-lock.json` (FR-DI-05 bis FR-DI-08)' --label 'Du' --milestone $ms --body ('Arbeitspaket AP-1.4 (Du, 5 h).' + "`n`n" + 'Abnahme: Paketanzahl gleich `npm ls --all` für das Demo-Repo; direkt und dev korrekt' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-1.4'
$ms = Get-Milestone 'Phase 1 - Repository Connector und Dependency Intelligence'
gh issue create --title 'AP-1.5: Parser `uv.lock` und `requirements.txt` (FR-DI-09, FR-DI-10)' --label 'Du' --milestone $ms --body ('Arbeitspaket AP-1.5 (Du, 5 h).' + "`n`n" + 'Abnahme: Paketanzahl gleich `uv tree`; nicht ausgewertete Zeilen gemeldet; 02 nachgetragen' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-1.5'
$ms = Get-Milestone 'Phase 1 - Repository Connector und Dependency Intelligence'
gh issue create --title 'AP-1.6: Normalisierung und Package-URL (FR-DI-01 bis FR-DI-04)' --label 'Du' --milestone $ms --body ('Arbeitspaket AP-1.6 (Du, 2,5 h).' + "`n`n" + 'Abnahme: Beispiele aus 02; Hypothesis-Test idempotent' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-1.6'
$ms = Get-Milestone 'Phase 1 - Repository Connector und Dependency Intelligence'
gh issue create --title 'AP-1.7: Graph, kürzester Pfad, Zusammenführung, Prüfskript (FR-DI-08, FR-DI-11)' --label 'Du' --milestone $ms --body ('Arbeitspaket AP-1.7 (Du, 2,5 h).' + "`n`n" + 'Abnahme: Skript zeigt Tabelle für beide Demo-Repos' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-1.7'
$ms = Get-Milestone 'Phase 2 - Vulnerability Intelligence'
gh issue create --title 'AP-2.1: OSV von Hand erkunden, Aufzeichnungen, Stapelgröße und Folgeseiten prüfen' --label 'Du' --milestone $ms --body ('Arbeitspaket AP-2.1 (Du, 2 h).' + "`n`n" + 'Abnahme: Notiz in `docs/notes/osv.md`; FR-VI-01 bestätigt oder angepasst' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-2.1'
$ms = Get-Milestone 'Phase 2 - Vulnerability Intelligence'
gh issue create --title 'AP-2.2: Port `AdvisorySource`, OSV-Adapter (FR-VI-01, FR-VI-07)' --label 'Agent' --milestone $ms --body ('Arbeitspaket AP-2.2 (Agent, 6 h).' + "`n`n" + 'Abnahme: Stapel, Details, Nachladen, Wiederholung; Fehler führt nie zu leerem Ergebnis' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-2.2'
$ms = Get-Milestone 'Phase 2 - Vulnerability Intelligence'
gh issue create --title 'AP-2.3: Meldungsmodell und Schweregrad (FR-VI-05)' --label 'Du' --milestone $ms --body ('Arbeitspaket AP-2.3 (Du, 3,5 h).' + "`n`n" + 'Abnahme: Vektor 3.1, Vektor 4.0, nur Herstellerangabe, nichts' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-2.3'
$ms = Get-Milestone 'Phase 2 - Vulnerability Intelligence'
gh issue create --title 'AP-2.4: Zusammenführung über Aliasse, Anzeigename (FR-VI-03, FR-VI-04)' --label 'Du' --milestone $ms --body ('Arbeitspaket AP-2.4 (Du, 3 h).' + "`n`n" + 'Abnahme: Kette wird eine Gruppe; unabhängig von der Reihenfolge' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-2.4'
$ms = Get-Milestone 'Phase 2 - Vulnerability Intelligence'
gh issue create --title 'AP-2.5: Korrigierte Version (FR-VI-06)' --label 'Du' --milestone $ms --body ('Arbeitspaket AP-2.5 (Du, 3,5 h).' + "`n`n" + 'Abnahme: Mehrere Bereiche, keine Korrektur, Vorabversion' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-2.5'
$ms = Get-Milestone 'Phase 2 - Vulnerability Intelligence'
gh issue create --title 'AP-2.6: Zwischenspeicher `advisories`, Einrichtung von Alembic' --label 'Agent' --milestone $ms --body ('Arbeitspaket AP-2.6 (Agent, 2 h).' + "`n`n" + 'Abnahme: Zweiter Scan desselben Repos lädt keine Details neu; `alembic upgrade head` läuft' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-2.6'
$ms = Get-Milestone 'Phase 3 - Priorisierung, Speicherung, Scan-Vergleich'
gh issue create --title 'AP-3.1: Tabellen und Migrationen für Scans, Pakete, Funde, Vorkommen, Audit' --label 'Agent' --milestone $ms --body ('Arbeitspaket AP-3.1 (Agent, 3 h).' + "`n`n" + 'Abnahme: `alembic upgrade head` auf leerer Datenbank; eindeutige Indizes nach 10; offene Angaben aus OP-12 entschieden und in 10 nachgetragen' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-3.1'
$ms = Get-Milestone 'Phase 3 - Priorisierung, Speicherung, Scan-Vergleich'
gh issue create --title 'AP-3.2: Prioritätsregeln mit Begründung (FR-PR-01 bis FR-PR-08)' --label 'Du' --milestone $ms --body ('Arbeitspaket AP-3.2 (Du, 4 h).' + "`n`n" + 'Abnahme: Beispieltabelle aus 02 als parametrisierter Test' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-3.2'
$ms = Get-Milestone 'Phase 3 - Priorisierung, Speicherung, Scan-Vergleich'
gh issue create --title 'AP-3.3: `ScanService`, Arbeiter-Schleife, Wiederaufnahme' --label 'Agent' --milestone $ms --body ('Arbeitspaket AP-3.3 (Agent, 3,5 h).' + "`n`n" + 'Abnahme: Zwei Arbeiter holen nie denselben Scan; hängender Scan wird nach 5 Minuten wieder aufgenommen' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-3.3'
$ms = Get-Milestone 'Phase 3 - Priorisierung, Speicherung, Scan-Vergleich'
gh issue create --title 'AP-3.4: Identität des Fundes und Scan-Vergleich (FR-VI-08, FR-CV-06)' --label 'Du' --milestone $ms --body ('Arbeitspaket AP-3.4 (Du, 3 h).' + "`n`n" + 'Abnahme: Neu, behoben, unverändert, umbenannt' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-3.4'
$ms = Get-Milestone 'Phase 3 - Priorisierung, Speicherung, Scan-Vergleich'
gh issue create --title 'AP-3.5: Vergleich mit OSV-Scanner als Skript und Bericht' --label 'Du' --milestone $ms --body ('Arbeitspaket AP-3.5 (Du, 2,5 h).' + "`n`n" + 'Abnahme: `docs/comparison-osv-scanner.md` ohne unerklärte Abweichung; Scandauer je Demo-Repo gemessen und mit Z1 verglichen (OP-11)' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-3.5'
$ms = Get-Milestone 'Phase 4 - API, Oberfläche, öffentliche Stufe A'
gh issue create --title 'AP-4.1: Endpunkte Scans, Funde, Pakete, Repository, Vergleich; Problem Details; Rate-Limit' --label 'Agent' --milestone $ms --body ('Arbeitspaket AP-4.1 (Agent, 5 h).' + "`n`n" + 'Abnahme: Alle Endpunkte aus 11 (Stufe A); sechster Scan je Stunde ergibt 429; `openapi.json` ist ab hier verbindliche Quelle für Feldnamen, 11 nachgetragen (OP-13)' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-4.1'
$ms = Get-Milestone 'Phase 4 - API, Oberfläche, öffentliche Stufe A'
gh issue create --title 'AP-4.2: API-Tests und Schemathesis' --label 'Agent' --milestone $ms --body ('Arbeitspaket AP-4.2 (Agent, 3 h).' + "`n`n" + 'Abnahme: Jeder Fehlercode getestet; Schemathesis ohne 5xx' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-4.2'
$ms = Get-Milestone 'Phase 4 - API, Oberfläche, öffentliche Stufe A'
gh issue create --title 'AP-4.3: Oberfläche: Start, Scan-Status, Fundliste mit Filtern' --label 'Agent' --milestone $ms --body ('Arbeitspaket AP-4.3 (Agent, 6 h).' + "`n`n" + 'Abnahme: Filter in der Adresszeile teilbar; alle Zustände sichtbar' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-4.3'
$ms = Get-Milestone 'Phase 4 - API, Oberfläche, öffentliche Stufe A'
gh issue create --title 'AP-4.4: Oberfläche: Fund-Detail, Scan-Vergleich' --label 'Agent' --milestone $ms --body ('Arbeitspaket AP-4.4 (Agent, 5 h).' + "`n`n" + 'Abnahme: Pfad, Kennungen, Begründung in fester Reihenfolge; Vergleich zeigt behoben und neu' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-4.4'
$ms = Get-Milestone 'Phase 4 - API, Oberfläche, öffentliche Stufe A'
gh issue create --title 'AP-4.5: Sicherheitsgrundlagen: Zielhosts, Limits, Kopfzeilen, Text statt HTML' --label 'Du' --milestone $ms --body ('Arbeitspaket AP-4.5 (Du, 2,5 h).' + "`n`n" + 'Abnahme: Testreihe mit 15 bösartigen URL-Varianten; Kopfzeilen-Test' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-4.5'
$ms = Get-Milestone 'Phase 4 - API, Oberfläche, öffentliche Stufe A'
gh issue create --title 'AP-4.6: Zwei Playwright-Tests, Produktions-Image, Deploy v0.5.0' --label 'Du' --milestone $ms --body ('Arbeitspaket AP-4.6 (Du, 4,5 h).' + "`n`n" + 'Abnahme: Online-Scan gelingt nach Kaltstart; Image läuft als Nicht-Root' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-4.6'
$ms = Get-Milestone 'Phase 5 - Remediation Workflow und Audit'
gh issue create --title 'AP-6.1: GitHub App anlegen (nur auf eigenem Konto), auf beiden Demo-Repos installieren, zunächst nur Leserechte; Installations-Token. Vorgezogen aus Phase 6, Kennung bleibt (OP-9)' --label 'Du' --milestone $ms --body ('Arbeitspaket AP-6.1 (Du, 3 h).' + "`n`n" + 'Abnahme: Anmeldung über die App möglich; Token wird erzeugt; Rechteliste für Phase 5 in ADR-0013 begonnen' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-6.1'
$ms = Get-Milestone 'Phase 5 - Remediation Workflow und Audit'
gh issue create --title 'AP-5.1: Zustandsautomat (FR-RW-01, FR-RW-02)' --label 'Du' --milestone $ms --body ('Arbeitspaket AP-5.1 (Du, 4 h).' + "`n`n" + 'Abnahme: Vollständige Matrix als Test; ungültige Übergänge abgelehnt' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-5.1'
$ms = Get-Milestone 'Phase 5 - Remediation Workflow und Audit'
gh issue create --title 'AP-5.2: Update-Kandidat und Behebungsplan (FR-RW-03 bis FR-RW-05)' --label 'Du' --milestone $ms --body ('Arbeitspaket AP-5.2 (Du, 4 h).' + "`n`n" + 'Abnahme: Mehrere Funde, Hauptversionssprung, ohne Korrektur' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-5.2'
$ms = Get-Milestone 'Phase 5 - Remediation Workflow und Audit'
gh issue create --title 'AP-5.3: Vorlagen für Issue- und PR-Entwurf (FR-RW-06)' --label 'Du' --milestone $ms --body ('Arbeitspaket AP-5.3 (Du, 2 h).' + "`n`n" + 'Abnahme: Snapshot-Tests; keine fremden Erwähnungen oder Links aus Meldungstext' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-5.3'
$ms = Get-Milestone 'Phase 5 - Remediation Workflow und Audit'
gh issue create --title 'AP-5.4: Audit-Verlauf mit Hash-Kette und eingeschränkter Rolle (FR-RA-01 bis FR-RA-03)' --label 'Du' --milestone $ms --body ('Arbeitspaket AP-5.4 (Du, 3 h).' + "`n`n" + 'Abnahme: Änderung und Löschung werden erkannt; Rolle kann nicht ändern' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-5.4'
$ms = Get-Milestone 'Phase 5 - Remediation Workflow und Audit'
gh issue create --title 'AP-5.5: Anmeldung über GitHub, Sitzungen, CSRF' --label 'Agent' --milestone $ms --body ('Arbeitspaket AP-5.5 (Agent, 4 h).' + "`n`n" + 'Abnahme: Anmelden, Abmelden; falscher `state` abgelehnt; Cookie-Merkmale gesetzt' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-5.5'
$ms = Get-Milestone 'Phase 5 - Remediation Workflow und Audit'
gh issue create --title 'AP-5.6: Oberfläche: Zustand ändern, Plan, Entwürfe, Verlauf' --label 'Agent' --milestone $ms --body ('Arbeitspaket AP-5.6 (Agent, 3 h).' + "`n`n" + 'Abnahme: Pflichtfelder erzwungen; Verlauf zeigt jeden Wechsel' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-5.6'
$ms = Get-Milestone 'Phase 6 - GitHub App, CI-Validierung, Verifikation'
gh issue create --title 'AP-6.2: Schreibrechte der App nach SEC-06 ergänzen; Machbarkeitsprobe des Ablaufs von Hand' --label 'Du' --milestone $ms --body ('Arbeitspaket AP-6.2 (Du, 3 h).' + "`n`n" + 'Abnahme: Nachweis: Workflow schiebt Branch, App öffnet PR, CI startet; ADR-0012; Rechteliste in ADR-0013 vollständig begründet' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-6.2'
$ms = Get-Milestone 'Phase 6 - GitHub App, CI-Validierung, Verifikation'
gh issue create --title 'AP-6.3: Workflow-Vorlage `gitv-remediate.yml` für npm und uv' --label 'Du' --milestone $ms --body ('Arbeitspaket AP-6.3 (Du, 3 h).' + "`n`n" + 'Abnahme: Läuft in beiden Demo-Repos; Eingaben geprüft; Aktionen gepinnt' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-6.3'
$ms = Get-Milestone 'Phase 6 - GitHub App, CI-Validierung, Verifikation'
gh issue create --title 'AP-6.4: GitHub-Adapter schreibend und Check Runs' --label 'Agent' --milestone $ms --body ('Arbeitspaket AP-6.4 (Agent, 6 h).' + "`n`n" + 'Abnahme: Anstoßen, Lauf lesen, PR öffnen, Checks lesen; Fehlerfälle aus 04' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-6.4'
$ms = Get-Milestone 'Phase 6 - GitHub App, CI-Validierung, Verifikation'
gh issue create --title 'AP-6.5: Verifikationslogik und `RemediationService` (FR-CV-02 bis FR-CV-06)' --label 'Du' --milestone $ms --body ('Arbeitspaket AP-6.5 (Du, 4 h).' + "`n`n" + 'Abnahme: Jede Bedingung von Fixed einzeln verletzt ergibt nicht Fixed' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-6.5'
$ms = Get-Milestone 'Phase 6 - GitHub App, CI-Validierung, Verifikation'
gh issue create --title 'AP-6.6: Oberfläche: Behebung starten, Fortschritt, Checks, Vorher-Nachher' --label 'Agent' --milestone $ms --body ('Arbeitspaket AP-6.6 (Agent, 4 h).' + "`n`n" + 'Abnahme: Hauptversionssprung nur mit Bestätigung; Links zu PR und Checks' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-6.6'
$ms = Get-Milestone 'Phase 6 - GitHub App, CI-Validierung, Verifikation'
gh issue create --title 'AP-6.7: Nächtlicher Kreislauf und Bedrohungsmodell' --label 'Du' --milestone $ms --body ('Arbeitspaket AP-6.7 (Du, 3 h).' + "`n`n" + 'Abnahme: Drei Läufe in Folge grün; `docs/threat-model.md` vollständig' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-6.7'
$ms = Get-Milestone 'Phase 7 - Berichte, gehärtetes Deployment, Betrieb'
gh issue create --title 'AP-7.1: Berichte JSON und Markdown (FR-RA-04 bis FR-RA-06)' --label 'Du' --milestone $ms --body ('Arbeitspaket AP-7.1 (Du, 3 h).' + "`n`n" + 'Abnahme: Byte-gleich bei gleicher Eingabe; JSON entspricht Schema' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-7.1'
$ms = Get-Milestone 'Phase 7 - Berichte, gehärtetes Deployment, Betrieb'
gh issue create --title 'AP-7.2: Härtung: Kopfzeilen, Cookies, Limits, Fehlerseiten, Produktionsschalter; Speicher messen' --label 'Agent' --milestone $ms --body ('Arbeitspaket AP-7.2 (Agent, 3 h).' + "`n`n" + 'Abnahme: Kopfzeilen-Test für jede Antwort; Speicher unter 400 MB' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-7.2'
$ms = Get-Milestone 'Phase 7 - Berichte, gehärtetes Deployment, Betrieb'
gh issue create --title 'AP-7.3: Neon: Rollen, TLS-Pflicht, Migration im Deploy, Seed der Demo-Daten' --label 'Du' --milestone $ms --body ('Arbeitspaket AP-7.3 (Du, 2 h).' + "`n`n" + 'Abnahme: `gitv_app` hat keine Schemarechte; Seed wiederholbar' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-7.3'
$ms = Get-Milestone 'Phase 7 - Berichte, gehärtetes Deployment, Betrieb'
gh issue create --title 'AP-7.4: `deploy.yml`: Image, Trivy, SBOM, GHCR, Freigabe, Deploy-Hook, Smoke, Rückrollen' --label 'Agent' --milestone $ms --body ('Arbeitspaket AP-7.4 (Agent, 4 h).' + "`n`n" + 'Abnahme: Tag rollt ohne Handgriff außer Freigabe aus; fehlgeschlagener Smoke rollt zurück' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-7.4'
$ms = Get-Milestone 'Phase 7 - Berichte, gehärtetes Deployment, Betrieb'
gh issue create --title 'AP-7.5: Projektseite auf Cloudflare Pages mit `_headers`, Impressum, Datenschutz' --label 'Agent' --milestone $ms --body ('Arbeitspaket AP-7.5 (Agent, 2 h).' + "`n`n" + 'Abnahme: Seite erreichbar; Knopf weckt die Demo; Kopfzeilen gesetzt; Aufbewahrung und Löschung entschieden und in 12 nachgetragen (OP-14)' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-7.5'
$ms = Get-Milestone 'Phase 7 - Berichte, gehärtetes Deployment, Betrieb'
gh issue create --title 'AP-7.6: Betriebshandbuch, Schlüsselrotation durchführen, Ausweichplan' --label 'Du' --milestone $ms --body ('Arbeitspaket AP-7.6 (Du, 2,5 h).' + "`n`n" + 'Abnahme: Rotation einmal protokolliert; Limits mit Datum' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-7.6'
$ms = Get-Milestone 'Phase 7 - Berichte, gehärtetes Deployment, Betrieb'
gh issue create --title 'AP-7.7: Prüfung der Live-Instanz: Kopfzeilen-Prüfung, ZAP passiv, Checkliste' --label 'Du' --milestone $ms --body ('Arbeitspaket AP-7.7 (Du, 1,5 h).' + "`n`n" + 'Abnahme: `docs/security-review.md`; kein offener Fund hoher Schwere' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-7.7'
$ms = Get-Milestone 'Phase 8 - Portfolio-Feinschliff'
gh issue create --title 'AP-8.1: README deutsch und englisch, Diagramme' --label 'Du' --milestone $ms --body ('Arbeitspaket AP-8.1 (Du, 3 h).' + "`n`n" + 'Abnahme: Gliederung aus 06; jede Zahl aus einem wiederholbaren Lauf' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-8.1'
$ms = Get-Milestone 'Phase 8 - Portfolio-Feinschliff'
gh issue create --title 'AP-8.2: Video 3 bis 4 Minuten' --label 'Du' --milestone $ms --body ('Arbeitspaket AP-8.2 (Du, 2,5 h).' + "`n`n" + 'Abnahme: Zeigt den ganzen Kreislauf an einem Demo-Repo' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-8.2'
$ms = Get-Milestone 'Phase 8 - Portfolio-Feinschliff'
gh issue create --title 'AP-8.3: Frischstart-Probe, Link-Prüfung' --label 'Du' --milestone $ms --body ('Arbeitspaket AP-8.3 (Du, 1,5 h).' + "`n`n" + 'Abnahme: Fremder Ordner, drei Befehle, läuft' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-8.3'
$ms = Get-Milestone 'Phase 8 - Portfolio-Feinschliff'
gh issue create --title 'AP-8.4: Lebenslauf, GitHub-Profil, Fünf-Minuten-Erklärung' --label 'Du' --milestone $ms --body ('Arbeitspaket AP-8.4 (Du, 2 h).' + "`n`n" + 'Abnahme: Dreimal frei gesprochen, einmal aufgenommen' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-8.4'
$ms = Get-Milestone 'Phase 8 - Portfolio-Feinschliff'
gh issue create --title 'AP-8.5: Release v1.0.0, CHANGELOG, `docs/ai-assisted-development.md`' --label 'Du' --milestone $ms --body ('Arbeitspaket AP-8.5 (Du, 1 h).' + "`n`n" + 'Abnahme: Release mit Kennzahlen veröffentlicht' + "`n`n" + 'Details: 05_Arbeitspakete.md und 14_Umsetzungsleitfaden.md im Planungspaket.') | Out-Null
Write-Host 'created AP-8.5'
