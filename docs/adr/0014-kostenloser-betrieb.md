**ADR-0014: Kostenloser Betrieb mit Render, Neon und Cloudflare Pages; Auslieferung des geprüften Images**

Status: angenommen, 17.12.2026 (Umstellung des Render-Dienstes auf ein Image aus GHCR steht aus, `docs/operations.md` Abschnitt 9)

*Kontext*

Die öffentliche Instanz soll 0 Euro kosten, ohne Kreditkarte laufen und trotzdem nachvollziehbar und sicher ausgeliefert werden (03 Abschnitt 9, 04 Phase 7). Bis Phase 6 baut Render das Image selbst aus `main`. Damit ist das ausgelieferte Image nicht dasselbe, das in CI geprüft wurde, und ein Rückrollen auf einen bestimmten Stand ist Handarbeit.

*Entscheidung*

- Anwendung auf Render Free (ein Container, ADR-0003), Datenbank auf Neon Free, Projektseite auf Cloudflare Pages Free. Alle drei blockieren bei Überschreitung, statt abzurechnen.
- Ein Tag `v*` baut das Image genau einmal in GitHub Actions, prüft es mit Trivy, erzeugt eine SBOM und schiebt es nach GHCR. Render bezieht über den Deploy Hook genau dieses Image per Digest.
- Freigabe über das Environment `production`; Migration mit der Eigentümerrolle als eigener Schritt vor dem Deploy, die Anwendung läuft als `gitv_app`.
- Nach dem Deploy: Warten auf die neue Version unter `/health`, Smoke-Test, bei Fehlschlag automatisch das Image des vorherigen Tags.
- Ein nächtlicher Lauf prüft die Live-Instanz mit demselben Smoke-Test.

*Folgen*

- Der Render-Dienst muss einmal auf "Existing image" umgestellt werden; bis dahin liefert Render weiter aus `main` aus.
- Migrationen müssen rückwärtsverträglich sein, sonst kann das alte Image nach einem Rückrollen nicht laufen.
- Kaltstart von etwa 30 Sekunden (gemessen 28,8 s) bleibt; die Projektseite ist sofort da und weist darauf hin.

*Ausweichplan*

| Fall | Ausweichen auf | Aufwand |
|---|---|---|
| Render ändert den Free-Plan | Koyeb Free oder Fly.io (Image aus GHCR ist unabhängig vom Anbieter) | etwa 2 h: Dienst anlegen, Variablen, Deploy Hook ersetzen |
| Neon ändert den Free-Plan | Supabase Free oder ein PostgreSQL bei einem anderen Anbieter; Schema über Alembic, Daten über `pg_dump` | etwa 2 h |
| Cloudflare Pages fällt weg | GitHub Pages (statische Seite ohne Build); Kopfzeilen dann nur über `<meta>` | etwa 1 h |
| Kontingent im Monat erschöpft | Hinweis auf der Projektseite, Video und Beispielbericht bleiben erreichbar | – |

*Wie überprüft*

`backend/tests/unit/test_deploy_workflow.py` (Aktionen per Commit gepinnt, Trivy per Digest, keine Ausdrücke im Shell-Code, Rechte je Job, Reihenfolge Prüfung vor Push und Rückrollen bei Fehler), `backend/tests/unit/test_smoke_and_tls.py` (Smoke-Test wartet auf den Kaltstart, erkennt fehlende Berichte). Offen: erster echter Lauf mit Tag und Freigabe.
