**ADR-0013: GitHub App statt persönlichem Token, Rechte je Aufruf**

Status: angenommen, 22.12.2026 (Vorschlag vom 17.12.2026). Die App wurde mit genau diesen Rechten angelegt; die Probe in `gitv-demo-npm` (AP-6.2) lief von Auslösen bis behoben ohne weiteres Recht; OP-5.

*Kontext*

GitV liest öffentliche Repositories, meldet Nutzer an und öffnet in Phase 6 Pull Requests. Ein persönliches Token hätte die Rechte einer Person über alle ihre Repositories, liefe lange und wäre nicht auf installierte Repositories begrenzt. SEC-06 verlangt minimale Rechte und nennt eine Ausgangsliste zum Kürzen.

*Entscheidung*

- Eine GitHub App auf dem eigenen Konto, nur dort installierbar (SEC-04). Installations-Token gelten eine Stunde und liegen nur im Speicher (SEC-05).
- Rechte nach den Aufrufen, die der Code tatsächlich macht:

| Aufruf (Code) | Endpunkt | Recht |
|---|---|---|
| Eigentum prüfen (`installation_account`) | `GET /repos/{o}/{r}/installation` | keins, App-JWT |
| Branch frei (`branch_exists`) | `GET /repos/{o}/{r}/branches/{b}` | Contents: read |
| Workflow anstoßen (`dispatch_workflow`) | `POST .../actions/workflows/{f}/dispatches` | Actions: write |
| Lauf finden (`find_workflow_run`) | `GET .../actions/workflows/{f}/runs` | Actions: read (in write enthalten) |
| Pull Request öffnen und lesen | `POST /pulls`, `GET /pulls/{n}` | Pull requests: write |
| Checks lesen (`list_check_runs`) | `GET .../commits/{sha}/check-runs` | Checks: read |
| immer | – | Metadata: read |

- Gekürzt gegenüber SEC-06: Contents nur lesen statt schreiben. Den Branch schiebt der Workflow im Ziel-Repository mit seinem eigenen Token (ADR-0012), die App schreibt keine Dateien.
- Phase 5 (Anmeldung, Zustände) braucht nur Metadata: read; die Nutzer-Autorisierung braucht kein zusätzliches Recht.
- Webhooks bleiben aus; GitV fragt auf Anfrage (FR-CV-02).

*Folgen*

- Eine Installation erlaubt GitV keinen direkten Schreibzugriff auf Dateien. Wer die App entfernt, beendet jeden Zugriff sofort.
- Fehlt ein Recht, antwortet GitHub mit 403; GitV meldet `app_permission_missing`.
- Ob GitHub für `workflow_dispatch` zusätzlich Contents: write verlangt, ist nach der Dokumentation nicht eindeutig. Die Probe in AP-6.2 entscheidet; dann wird diese Tabelle angepasst.

*Wie überprüft*

`tests/integration/test_github_remediation.py` (403 wird `app_permission_missing`, keine Installation ebenso). Mit der echten App: Probe AP-6.2 mit genau diesen Rechten.
