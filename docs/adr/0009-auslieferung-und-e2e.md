**ADR-0009: Auslieferung als ein Image, Migration beim Start, E2E mit Attrappen**

Status: angenommen, 12.12.2026

*Kontext*

Der kostenlose Webdienst hat keinen eigenen Release-Schritt für Migrationen. Oberfläche und API sollen aus demselben Ursprung kommen (ADR-0003). End-to-End-Tests gegen das echte GitHub und OSV wären langsam und schwankend und würden das GitHub-Kontingent verbrauchen.

*Entscheidung*

- Das Image wird in drei Stufen gebaut: Frontend mit Node, Python-Umgebung mit uv, Laufzeit nur mit Python. Es läuft als Benutzer 10001, ohne Node und uv.
- Beim Start läuft `alembic upgrade head`, danach uvicorn. Die gebaute Oberfläche liegt unter `/app/static`; unbekannte Pfade außerhalb von `/api/` liefern `index.html`.
- Zwei Einstellungen `GITV_FAKE_REPOS_DIR` und `GITV_FAKE_OSV_DIR` ersetzen GitHub und OSV durch die Ordner-Attrappen. Mit `GITV_ENVIRONMENT=production` verweigert die App den Start, wenn eine davon gesetzt ist.
- Playwright startet die echte App mit echter PostgreSQL und diesen Attrappen (Workflow `e2e.yml`, OP-18).

*Folgen*

- Ein Deploy braucht nur das Image und `GITV_DATABASE_URL`.
- Zwei gleichzeitig startende Instanzen könnten dieselbe Migration versuchen; bei einer Instanz im kostenlosen Betrieb tritt das nicht auf.
- E2E prüft den ganzen Weg Oberfläche, API, Arbeiter, Datenbank, aber nicht die echten Fremd-APIs; die prüfen die Adapter-Tests mit Aufzeichnungen und der Online-Test nach dem Deploy.

*Wie überprüft*

`test_fakes_are_refused_in_production`, Job `image` in `e2e.yml` (Benutzer 10001, keine Werkzeuge), `docker compose --profile app up --build` lokal mit `/api/v1/ready` = 200.
