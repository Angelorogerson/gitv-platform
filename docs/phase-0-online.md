**Phase 0: Schritte auf GitHub, Neon und Render (von Hand)**

Diese Schritte brauchen deine Konten und lassen sich nicht aus dem Repository erledigen. Reihenfolge einhalten.

*1. GitHub-Repositories*

1. GitHub CLI installieren und anmelden: `winget install GitHub.cli`, danach `gh auth login`.
2. Drei öffentliche Repositories anlegen und pushen, je aus dem Ordner unter `C:\Users\roger\Projekte\gitv\`:
   - `gh repo create gitv-platform --public --source . --push`, danach `git push origin --tags`
   - `gh repo create gitv-demo-npm --public --source . --push`, danach `git push origin baseline`
   - `gh repo create gitv-demo-python --public --source . --push`, danach `git push origin baseline`
3. In `gitv-platform`:
   - Settings, Branches: Regel für `main` (Pull Request vor dem Merge, Status-Checks `backend`, `frontend`, `secrets`, `playwright`, `image` müssen grün sein).
   - Settings, Code security: Secret Scanning mit Push Protection, Dependabot Alerts und Security Updates, CodeQL (Default Setup), Private Vulnerability Reporting einschalten.
   - Issues und Milestones: `powershell -ExecutionPolicy Bypass -File scripts/create-github-issues.ps1`
4. In beiden Demo-Repos: Dependabot Security Updates *ausschalten*, sonst behebt Dependabot die absichtlichen Schwachstellen.
5. Prüfen: CI in allen drei Repositories grün; CI-Badge ins README von `gitv-platform`.

*2. Neon (Datenbank)*

1. Bedingungen des kostenlosen Plans prüfen und mit Datum in `PROGRESS.md` notieren (OP-7).
2. Projekt `gitv` anlegen, Region nahe am Render-Dienst.
3. Verbindungsadresse kopieren. Sie kommt nur in die Umgebungsvariablen von Render, nie ins Repository.

*3. Render (Anwendung)*

1. Bedingungen des kostenlosen Plans prüfen und notieren (OP-7).
2. New, Web Service, Repository `gitv-platform`, Laufzeit Docker, Plan Free.
3. Umgebungsvariablen: `GITV_ENVIRONMENT=production`, `GITV_DATABASE_URL=<Neon-Adresse>`, `GITV_TRUSTED_PROXY_HOPS=1`, `GITV_GITHUB_TOKEN=<Token>`, `GITV_DATABASE_ROLE=gitv_app` (ab Migration 0003: die App schreibt dann ohne Eigentümerrechte, der Audit-Verlauf ist nur lesbar und erweiterbar, SEC-09). `PORT` setzt Render selbst.
   - Das Token ist Pflicht für den Betrieb: Ohne Token erlaubt GitHub 60 Anfragen je Stunde und IP-Adresse, und Render teilt seine ausgehenden Adressen mit vielen anderen Diensten. Das Kontingent ist dann fast immer leer, und jeder Scan endet mit "GitHub is limiting requests right now". Mit Token gelten 5.000 Anfragen je Stunde für dein Konto.
   - Token anlegen: GitHub, Settings, Developer settings, Personal access tokens, Fine-grained tokens, Generate new token. Name `gitv-render`, Ablaufdatum setzen (zum Beispiel 90 Tage, im Betriebshandbuch notieren), Repository access *Public repositories (read-only)*, keine weiteren Rechte.
   - Das Token nur bei Render eintragen, nie ins Repository oder in `.env.example`. Läuft es ab, scheitern Scans wieder mit derselben Meldung.
4. Health Check Path: `/health`.
5. Nach dem Deploy `https://<name>.onrender.com/health` aufrufen. Erwartet: `{"status":"ok","version":"0.5.0"}`. Danach `/ready` (200) und einen Scan über die Startseite.

*4. Abschluss*

1. In `PROGRESS.md` AP-0.1 bis AP-0.6 als erledigt markieren, öffentliche Adresse eintragen.
2. Tag `v0.1.0` auf den Phase-0-Commit setzen und pushen (die Tags `v0.2.0` bis `v0.5.0` gibt es schon).

Dauert Schritt 3 länger als 3 Stunden: auf den Beginn von Phase 4 verschieben und als Risiko R-05 vermerken (04 Phase 0).
