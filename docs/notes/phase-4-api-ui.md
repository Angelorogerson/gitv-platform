**Erklärnotiz Phase 4: API, Oberfläche, Auslieferung**

*Was*

- `api/routes.py`: Endpunkte der Stufe A unter `/api/v1` (11). `api/problems.py` macht aus jedem Fehler Problem Details mit `code`. `api/security.py` setzt die Kopfzeilen (SEC-12) und bildet den Schlüssel für das Rate-Limit aus einem Hash der Adresse.
- `adapters/postgres/read_model.py`: Lesemodell für Listen und Details; je Fund zeigt die Liste das dringendste Vorkommen (`DISTINCT ON`).
- `frontend/src`: React Router für vier Seiten, TanStack Query für Abfragen, Typen aus `openapi.json` (`npm run api:types`).

*Warum so*

- `POST /scans` löst Repository und Kopf-Commit sofort auf. Nur so kann es "Repository nicht gefunden" direkt als 404 melden und einen schon untersuchten Commit wiederverwenden (FR-RC-06). Der Arbeiter macht danach nur noch das Teure.
- Rate-Limit in der Datenbank (`rate_limits`), feste Fenster je Stunde und Tag: überlebt Neustarts, braucht keinen weiteren Dienst. Gespeichert wird nur ein gekürzter SHA-256 der Adresse (OP-14).
- Seitenweise Listen mit undurchsichtigem `cursor` (intern ein Versatz). Das reicht bei höchstens einigen hundert Funden je Scan und kann später ohne API-Änderung auf Schlüssel umgestellt werden.
- Begründungen werden in der Oberfläche aus strukturierten Daten gebaut, nie aus Text der Meldung (FR-PR-05, SEC-08).

*Fallen*

- Kennungen größer als bigint führten zu 500. Schemathesis hat das gefunden; jetzt begrenzen alle Pfad-Parameter auf 1 bis 2^63-1.
- `params` einer Begründung sind im OpenAPI nur ein Objekt ohne Felder. Die Oberfläche las zuerst falsche Namen (`fixed_version` statt `version`) und zeigte "No fix available" trotz Korrektur. Gefunden bei der Sichtprüfung im Browser, jetzt mit einem Test über alle vier Zeilen abgesichert.
- psycopg async läuft unter Windows nicht auf dem Proactor-Loop: lokal startet `python -m gitv.tools.serve` die App mit dem Selector-Loop. Im Linux-Image ist das egal.
- Content-Security-Policy ohne `unsafe-inline`: React-Attribute `style` sind verboten, alles steht in `index.css`.

*Wie getestet*

- `tests/api/test_scans_api.py`: jeder Endpunkt mit Erfolg und dokumentierten Fehlern, Rate-Limit (sechster Scan 429), Warteschlange voll (503), Filter, Cursor, Bericht in JSON und Markdown, Vergleich, Kopfzeilen, Auslieferung der Oberfläche.
- `tests/api/test_schemathesis.py`: alle Operationen aus der OpenAPI-Beschreibung, kein 5xx.
- `tests/api/test_security_basics.py`: 15 bösartige URL-Varianten.
- `frontend/src/App.test.tsx`: Zustände, Filter in der Adresszeile, Text statt HTML, Begründungszeilen, Vergleich.
- `frontend/e2e/scan.spec.ts`: zwei Playwright-Tests gegen die echte App mit Attrappen.

*Selbstprüfung*

- Warum gibt `POST /scans` manchmal 200 und manchmal 202?
- Was passiert, wenn hinter Render `trusted_proxy_hops` auf 0 bleibt?
- Warum zeigt die Fundliste je Fund nur ein Vorkommen, und welches?
