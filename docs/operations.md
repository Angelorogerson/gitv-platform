**GitV – Betriebshandbuch (AP-7.6)**

Stand 17.12.2026. Gilt für die öffentliche Instanz https://gitv-platform.onrender.com und die Projektseite auf Cloudflare Pages. Entscheidung und Ausweichplan: ADR-0014.

**1. Überblick**

```mermaid
flowchart LR
  B[Browser] -->|HTTPS| P[Cloudflare Pages: Projektseite]
  B -->|HTTPS| R[Render Free: ein Container, API und Frontend]
  R -->|TLS, Rolle gitv_app| N[(Neon Free, AWS Frankfurt)]
  R -->|HTTPS| G[api.github.com, github.com]
  R -->|HTTPS| O[api.osv.dev]
  T[Tag v*] --> A[GitHub Actions: deploy.yml]
  A -->|Image, SBOM| C[GHCR]
  A -->|Migration, Eigentümerrolle| N
  A -->|Deploy Hook mit Commit des Tags| R
  A -->|Smoke-Test| R
  S[site.yml] --> P
  Q[nightly self-scan.yml] -->|Smoke-Test| R
```

**2. Umgebungsvariablen**

Render (Dienst `gitv-platform`). Werte stehen nur bei Render, nie im Repository.

| Variable | Pflicht | Inhalt |
|---|---|---|
| `GITV_ENVIRONMENT` | ja | `production`; schaltet Attrappen, interaktive Doku und Text-Logs ab, HSTS an |
| `GITV_DATABASE_URL` | ja | Neon-Adresse (gepoolt); ohne `sslmode` setzt GitV `require`, schwächere Modi werden abgelehnt |
| `GITV_DATABASE_ROLE` | ja | `gitv_app` (Migration 0003); ohne sie warnt das Log beim Start |
| `GITV_TRUSTED_PROXY_HOPS` | ja | `1` (Proxy von Render) |
| `GITV_GITHUB_TOKEN` | ja | Feingranulares Token, nur öffentliche Repositories lesen; Ablaufdatum in Abschnitt 6 |
| `GITV_PUBLIC_URL` | ab App | `https://gitv-platform.onrender.com`; baut die OAuth-Rücksprungadresse |
| `GITV_GITHUB_APP_ID`, `GITV_GITHUB_APP_PRIVATE_KEY` | ab App | Eigentumsprüfung und Installations-Token (ADR-0013) |
| `GITV_GITHUB_APP_CLIENT_ID`, `GITV_GITHUB_APP_CLIENT_SECRET` | ab App | Anmeldung (ADR-0011) |
| `GITV_SCANS_PER_HOUR_PER_IP`, `GITV_SCANS_PER_DAY`, `GITV_MAX_QUEUE` | nein | Grenzen, Standard 5, 200, 20 |

GitHub (Repository `gitv-platform`, Settings):

| Ort | Name | Inhalt |
|---|---|---|
| Repository-Variable | `PUBLIC_URL` | `https://gitv-platform.onrender.com` (Deploy und nächtlicher Lauf) |
| Environment `production`, Secret | `RENDER_DEPLOY_HOOK_URL` | Deploy Hook des Render-Dienstes |
| Environment `production`, Secret | `MIGRATE_DATABASE_URL` | Neon-Adresse mit Eigentümerrolle, direkte Verbindung (nicht gepoolt) |
| Environment `production` | Required reviewers | du selbst; jede Auslieferung braucht deine Freigabe |
| Repository-Secret | `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID` | Projektseite (`site.yml`); Token nur mit "Cloudflare Pages: Edit" |

**3. Grenzen der kostenlosen Dienste**

Werte laut Planung 03 Abschnitt 9. Vor dem ersten Tag im eigenen Konto prüfen und das Datum eintragen (OP-7).

| Dienst | Grenze | Laut Planung | Im Konto geprüft am |
|---|---|---|---|
| Render Free | 512 MB RAM, 0,1 CPU, 750 Instanzstunden im Monat, schläft nach 15 Minuten | 11.12.2026 | offen |
| Render Free | Aufwachen gemessen: 28,8 s bis `/health` (17.12.2026) | – | gemessen |
| Neon Free | 1 GB je Projekt, 100 CU-Stunden im Monat, Pause nach 5 Minuten | November 2026 | offen |
| Cloudflare Pages Free | 500 Builds im Monat, eigene Kopfzeilen über `_headers` | 05.09.2026 | offen |
| GitHub Actions, GHCR | kostenlos für öffentliche Repositories und Images | – | offen |
| GitHub-Token | 5.000 Anfragen je Stunde | – | – |

**4. Ausliefern**

1. Version in `backend/src/gitv/__init__.py` und `backend/pyproject.toml` erhöhen, CHANGELOG ergänzen, über einen Pull Request nach `main`.
2. Tag setzen und schieben: `git tag v0.9.0` und `git push origin v0.9.0`.
3. `deploy.yml` baut das Image, prüft es mit Trivy (kritische Funde brechen ab), legt die SBOM an den Release und schiebt das Image nach GHCR.
4. Freigabe im Reiter Actions (Environment `production`).
5. Migration mit der Eigentümerrolle, dann Deploy Hook mit `ref` gleich dem Commit des Tags: Render baut genau diesen Commit (gleiches Dockerfile, Basis-Images per Digest), wartet auf die neue Version unter `/health`, dann Smoke-Test.
6. Scheitert ein Schritt nach dem Deploy Hook, liefert der Workflow den Commit des vorherigen Tags aus, aber nur, wenn der neue Tag keine Migration hinzufügt (siehe unten).

Voraussetzung: Der Render-Dienst bleibt an Git gebunden, Auto-Deploy ist aus (Abschnitt 9). Render baut selbst; ausgeliefert wird also der geprüfte Quellstand, nicht byte-genau das Image aus GHCR (ADR-0014).

Migrationen nur hinzufügend schreiben (neue Tabellen, neue Spalten mit Standardwert); eine Migration, die etwas entfernt, kommt frühestens eine Version nach dem Code, der es nicht mehr nutzt. Trotzdem startet eine ältere Version nicht auf einer Datenbank mit einer neueren Revision: `alembic upgrade head` beim Start kennt die Revision nicht und bricht ab. Deshalb rollt der Workflow nicht zurück, wenn der Tag Migrationen hinzufügt; dann wird vorwärts behoben (neuer Tag).

**5. Rückrollen von Hand**

1. Nur wenn seit dem letzten guten Stand keine Migration dazukam: Render, Dienst, Reiter Events, den letzten guten Deploy wählen, "Rollback". Sonst vorwärts beheben: Korrektur über einen Pull Request, neuer Tag.
2. `python -m gitv.tools.smoke https://gitv-platform.onrender.com` (im Ordner `backend`, mit `uv run`).
3. Ursache als Issue festhalten.

**6. Schlüssel und Token rotieren (SEC-19)**

Einmal wirklich durchführen und unten protokollieren.

| Geheimnis | Wo erzeugen | Wo eintragen | Ablauf |
|---|---|---|---|
| GitHub-Token (Lesen) | GitHub, Settings, Developer settings, Fine-grained tokens | Render `GITV_GITHUB_TOKEN` | 90 Tage; Datum eintragen |
| Privater Schlüssel der App | App-Einstellungen, "Generate a private key" | Render `GITV_GITHUB_APP_PRIVATE_KEY` | bei Verdacht und jährlich |
| Client-Secret der App | App-Einstellungen, "Generate a new client secret" | Render `GITV_GITHUB_APP_CLIENT_SECRET` | bei Verdacht und jährlich |
| Neon-Passwort | Neon, Roles, "Reset password" | Render `GITV_DATABASE_URL`, GitHub `MIGRATE_DATABASE_URL` | bei Verdacht |
| Render Deploy Hook | Render, Settings, Deploy Hook, "Regenerate" | GitHub `RENDER_DEPLOY_HOOK_URL` | bei Verdacht |
| Cloudflare-Token | Cloudflare, My Profile, API Tokens | GitHub `CLOUDFLARE_API_TOKEN` | jährlich |

Ablauf für den App-Schlüssel (ohne Ausfall):

1. Neuen Schlüssel erzeugen; der alte bleibt gültig.
2. Bei Render eintragen, speichern (Render startet neu).
3. Smoke-Test und eine Anmeldung prüfen.
4. Alten Schlüssel in den App-Einstellungen löschen.
5. Zeile im Protokoll unten ergänzen.

Protokoll:

| Datum | Geheimnis | Grund | Geprüft durch |
|---|---|---|---|
| (vor der öffentlichen Demo) | | erste Rotation, SEC-19 | |

Eine frühere Rotation ist belegt: das Neon-Passwort wurde in Phase 0 nach einer versehentlichen Anzeige zurückgesetzt.

**7. Überwachung**

- Nächtlicher Lauf `self-scan.yml` (03:17 UTC): weckt die Instanz, scannt beide Demo-Repos und GitV selbst, prüft Bericht und Kopfzeilen. Badge im README; GitHub meldet Fehlschläge per E-Mail.
- Health Check von Render auf `/health`.
- Logs bei Render: eine JSON-Zeile je Anfrage (Methode, Pfad ohne Query, Status, Dauer, gekürzte Adresse). Keine Token, Cookies oder Inhalte.
- Verlauf: Der Bericht jedes Scans zeigt das Ergebnis der Hash-Kette.

**8. Störungen**

| Zeichen | Wahrscheinliche Ursache | Vorgehen |
|---|---|---|
| Erster Aufruf dauert bis zu einer Minute | Dienst schläft | normal; Hinweis steht auf Projekt- und Startseite |
| Scans enden mit `rate_limited` | GitHub-Token fehlt oder ist abgelaufen | Token erneuern (Abschnitt 6) |
| `/api/v1/ready` 503 | Neon pausiert oder Verbindungsdaten falsch | einmal neu laden; sonst `GITV_DATABASE_URL` und Neon-Status prüfen |
| Scans bleiben `queued` | Arbeiter hängt | Render-Dienst neu starten; liegengebliebene Scans werden nach 5 Minuten neu aufgenommen |
| `daily_limit_exceeded` | Tagesgrenze 200 erreicht | bis 00:00 UTC warten oder Grenze anheben |
| Bericht meldet "hash chain BROKEN" | Verlauf außerhalb der App verändert | Sicherheitsvorfall: Zugang zu Neon prüfen, Passwörter rotieren, Eintrag ab der Bruchstelle untersuchen |
| Monatskontingent von Render oder Neon erschöpft | Dienst blockiert bis Monatsende | Ausweichplan (ADR-0014) |

**9. Einmalige Umstellungen vor dem ersten Tag**

0. GitHub App anlegen, installieren und bei Render eintragen: [`docs/github-app-setup.md`](github-app-setup.md).
1. Render, Dienst `gitv-platform`, Settings: "Auto-Deploy" auf "No" (sonst liefert jeder Merge nach `main` ungeprüft aus). Der Dienst bleibt an Git gebunden.
2. Render, Settings, "Deploy Hook" kopieren.
3. GitHub, Repository, Settings, Environments, "New environment" `production`: "Required reviewers" mit dir; Secrets `RENDER_DEPLOY_HOOK_URL` (der Hook) und `MIGRATE_DATABASE_URL` (dieselbe URL wie `GITV_DATABASE_URL` bei Render, Eigentümerrolle).
4. GitHub, Settings, Secrets and variables, Actions, Reiter Variables: `PUBLIC_URL` = `https://gitv-platform.onrender.com`.
5. Nach dem ersten Lauf von `deploy.yml`: Paket `gitv-platform` bei GitHub, Package settings, "Manage Actions access": Repository `gitv-platform` mit Rolle Write; Sichtbarkeit Public. Ohne den Zugriff scheitert der Push mit `denied`.
6. Cloudflare Pages: Projekt `gitv` (Direct Upload) anlegen, Token und Konto-ID als Secrets eintragen, Impressum und Datenschutz ausfüllen (OP-3).

**10. Aufbewahrung und Löschung (OP-14)**

| Daten | Inhalt | Dauer |
|---|---|---|
| Scans, Funde, Komponenten | öffentliche Repositories und Pakete | unbegrenzt; keine personenbezogenen Daten |
| Zähler der Limits | SHA-256-Präfix der Adresse | 48 Stunden, dann beim nächsten Zugriff gelöscht |
| Sitzungen | Hash der Sitzungskennung, Nutzer, Ablauf | 8 Stunden; abgelaufene werden bei der nächsten Anmeldung gelöscht |
| Nutzerkonto | GitHub-Kennung und Login | bis zur Löschung auf Anfrage |
| Verlauf | Ereignisse mit Login als Akteur | unbegrenzt; nicht löschbar (FR-RA-02, SEC-09) |
| Logs bei Render | gekürzte Adresse, Pfad, Status | nach den Vorgaben von Render |
