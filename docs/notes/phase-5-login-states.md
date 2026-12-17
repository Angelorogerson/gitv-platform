**Erklärnotiz Phase 5, zweiter Teil: Anmeldung und Zustandswechsel (AP-5.5, AP-5.6)**

*Was*

- `api/auth.py`: `GET /auth/login`, `GET /auth/callback`, `POST /auth/logout`, `GET /me`, `GET /auth/session`; Abhängigkeiten `current_session` (401) und `writing_session` (zusätzlich CSRF, 403).
- `adapters/github/app.py`: `GitHubOAuth` (Anmeldung) und `GitHubApp` (JWT, Installation eines Repositorys, Installations-Token mit Zwischenspeicher für Phase 6).
- `adapters/postgres/accounts.py`: Nutzer und Sitzungen. `adapters/postgres/states.py`: Zustand ändern mit genau einem Audit-Eintrag, dazu `risk_decisions`.
- `services/state_service.py`: Reihenfolge der Prüfungen: Fund vorhanden, Installation gehört dem Nutzer, Übergang erlaubt, Pflichtangaben da.
- `domain/remediation/system_events.py`: Zustandswechsel des Systems nach einem Scan des Standard-Branches (verschwunden, wieder aufgetaucht, Risiko abgelaufen, Schweregrad gestiegen).
- Oberfläche: Anmeldung im Kopf, Abschnitt "Status" auf der Fundseite mit den Pflichtfeldern je Zielzustand.

*Warum so*

- Die erlaubten nächsten Zustände liefert die API (`allowed_targets`), aus derselben Tabelle wie der Zustandsautomat. Die Oberfläche rechnet nichts nach (11).
- Die Systemwechsel nutzen dieselbe Funktion `transition` wie die Nutzerwechsel. Es gibt keine zweite Umsetzung der Tabelle FR-RW-02.
- "Wieder aufgetaucht" bei False Positive heißt: im vorigen Scan fehlte der Fund. Ein weiter gemeldeter False Positive bleibt, sonst wäre die Kennzeichnung nach jedem Scan weg.
- Scans eines Behebungs-Branches (Auslöser `verification`, Phase 6) ändern keine Zustände des Standard-Branches.
- Optimistische Prüfung beim Schreiben (`WHERE state = alter Zustand`): Zwei gleichzeitige Änderungen ergeben eine 409 `state_conflict` statt eines stillen Überschreibens.

*Fallen*

- `RedirectResponse` antwortet ohne Angabe mit 307; für die Anmeldung ist 302 richtig.
- Cookies mit `Secure` schickt der Testclient nur über `https://`; die API-Tests laufen deshalb mit `https://test`. Browser behandeln `http://localhost` als sicher, lokal geht es also auch.
- Ein Revert auf genau denselben Stand ist im Test derselbe Commit und wird aus dem Speicher beantwortet. In echt ist ein Revert ein neuer Commit.
- Die Browserkonsole zeigt 401 als Fehler. Deshalb fragt die Oberfläche `GET /auth/session` statt `GET /me`.
- Schemathesis wertet 503 als Serverfehler. Der Test-Container hat deshalb die Anmelde-Attrappen, damit die echten Pfade geprüft werden.

*Wie getestet*

- `tests/api/test_auth_api.py`, `tests/api/test_transitions_api.py`, `tests/api/test_system_states_api.py`, `tests/unit/test_system_events.py`, `tests/integration/test_github_app.py`.
- `frontend/src/App.test.tsx`, Block "status change": Besucher sieht Anmeldung, Risiko akzeptieren sendet CSRF-Kopfzeile und Pflichtfelder, fehlende Installation wird erklärt.
- Von Hand im Browser mit `GITV_FAKE_LOGIN`: anmelden, Risiko akzeptieren, Verlauf, abmelden; keine Konsolenfehler auf der Seite.

*Selbstprüfung*

1. Warum reicht es nicht, den Owner aus der URL mit dem Login des Nutzers zu vergleichen?
2. Was passiert mit einem Accepted Risk, dessen Fund im nächsten Scan fehlt?
3. Warum steht das CSRF-Token nicht in einem eigenen Cookie?
