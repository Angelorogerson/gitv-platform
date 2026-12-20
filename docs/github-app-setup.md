**GitHub App anlegen und anbinden (AP-6.1, AP-6.2)**

Klick-Anleitung, Stand 19.12.2026. Dauer etwa 30 Minuten. Rechte nach ADR-0013, Anmeldung nach ADR-0011. Schlüssel, Secrets und IDs kommen nur zu Render, nie ins Repository und nie in einen Chat.

**1. App registrieren**

GitHub, oben rechts Profilbild, Settings, ganz unten links Developer settings, GitHub Apps, New GitHub App.

| Feld | Eintrag |
|---|---|
| GitHub App name | `GitV Remediation` (muss auf GitHub einmalig sein; sonst zum Beispiel `GitV Angelorogerson`) |
| Description | `Scans lockfiles, opens update pull requests and verifies fixes. Learning and portfolio project.` |
| Homepage URL | `https://github.com/Angelorogerson/gitv-platform` |
| Callback URL | `https://gitv-platform.onrender.com/api/v1/auth/callback` |
| Expire user authorization tokens | angehakt lassen |
| Request user authorization (OAuth) during installation | nicht anhaken |
| Enable Device Flow | nicht anhaken |
| Setup URL | leer |
| Webhook, Active | Haken entfernen (GitV fragt auf Anfrage, ADR-0013) |

*Repository permissions* (alles andere bleibt "No access"):

| Recht | Stufe | Wofür |
|---|---|---|
| Actions | Read and write | Workflow `gitv-remediate.yml` anstoßen und seinen Lauf finden |
| Checks | Read-only | Ergebnisse der CI am Pull Request lesen |
| Contents | Read-only | Prüfen, ob der Branch schon existiert |
| Metadata | Read-only | Pflicht, wird automatisch gesetzt |
| Pull requests | Read and write | Pull Request öffnen und lesen |

*Account permissions*: keine. *Subscribe to events*: keine.

Where can this GitHub App be installed: **Only on this account**. Dann "Create GitHub App".

**2. IDs und Schlüssel**

Auf der Seite der neuen App (General):

1. *App ID* (Zahl) und *Client ID* (beginnt mit `Iv`) notieren. Beides ist nicht geheim.
2. Client secrets, "Generate a new client secret". Wird nur einmal angezeigt: direkt in Render eintragen (Schritt 4) oder in deinen Passwortmanager.
3. Private keys, "Generate a private key". Der Browser lädt eine Datei `….private-key.pem` herunter. Nach dem Eintragen bei Render in den Passwortmanager verschieben und aus dem Download-Ordner löschen.

**3. Installieren**

Links "Install App", bei deinem Konto "Install", dann **Only select repositories**: `gitv-demo-npm` und `gitv-demo-python`. Nicht `All repositories`.

**4. Render eintragen**

Render, Dienst `gitv-platform`, Environment, "Add Environment Variable":

| Variable | Wert |
|---|---|
| `GITV_PUBLIC_URL` | `https://gitv-platform.onrender.com` |
| `GITV_GITHUB_APP_ID` | App ID aus Schritt 2 |
| `GITV_GITHUB_APP_CLIENT_ID` | Client ID aus Schritt 2 |
| `GITV_GITHUB_APP_CLIENT_SECRET` | Client secret aus Schritt 2 |
| `GITV_GITHUB_APP_PRIVATE_KEY` | ganzer Inhalt der `.pem`-Datei, mit `-----BEGIN` und `-----END`; mehrzeilig einfügen. Falls das Feld nur eine Zeile annimmt: Zeilenumbrüche als `\n` schreiben, GitV wandelt sie zurück |

Dabei prüfen, dass `GITV_DATABASE_ROLE=gitv_app` gesetzt ist (Betriebshandbuch Abschnitt 2). "Save Changes" startet den Dienst neu.

**5. Prüfen**

1. https://gitv-platform.onrender.com/api/v1/auth/session aufrufen: `"login_available": true`.
2. Auf der Startseite "Sign in with GitHub", bei GitHub "Authorize". Oben rechts steht danach dein Login.
3. Einen Fund in `gitv-demo-npm` öffnen: Der Abschnitt "Status" bietet Zustände an. Bei einem fremden Repository steht dort, dass die App fehlt.

**6. Workflow in die Demo-Repos (AP-6.3)**

Damit "Open update pull request" funktioniert, muss `.github/workflows/gitv-remediate.yml` auf `main` der beiden Demo-Repos liegen. Die Commits liegen lokal fertig auf dem Branch `feat/gitv-remediate`. Ich pushe sie und öffne je einen Pull Request, sobald du zustimmst.

**7. Probe mit echter App (AP-6.2)**

1. In `gitv-demo-npm` den Fund lodash (P1) öffnen, "Open update pull request".
2. Nach einer halben Minute "Check again": Lauf bei GitHub sichtbar, dann Branch `gitv/fix-…`, dann Pull Request von der App.
3. CI des Demo-Repos läuft am Pull Request; "Check again" bis "Verified on branch".
4. Pull Request bei GitHub mergen, "Check again" bis "Fixed".
5. Ergebnis mir melden. Ich trage es in PROGRESS ein, nehme echte Antworten für die Tests auf und setze ADR-0013 auf "angenommen". Meldet GitV `app_permission_missing`, fehlt ein Recht: dann den Namen des Schritts nennen, wir passen die Tabelle in Schritt 1 an.

**Wenn etwas nicht klappt**

| Meldung | Ursache | Abhilfe |
|---|---|---|
| `login_unavailable` | Client ID oder Secret fehlt bei Render | Schritt 4 |
| GitHub: "redirect_uri is not associated with this application" | Callback URL weicht ab | Schritt 1, genau `…/api/v1/auth/callback`; `GITV_PUBLIC_URL` ohne Schrägstrich am Ende |
| `installation_required` | App nicht auf diesem Repository installiert | Schritt 3 |
| `installation_unavailable` | App ID oder Schlüssel fehlt oder ist falsch | Schritt 4, Schlüssel vollständig einfügen |
| `workflow_missing` | Workflow-Datei fehlt im Demo-Repo | Schritt 6 |
