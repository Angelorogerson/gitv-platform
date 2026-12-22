**ADR-0014: Kostenloser Betrieb mit Render, Neon und Cloudflare Pages; Auslieferung des geprüften Commits**

Status: angenommen, 17.12.2026; geändert 22.12.2026 (Auslieferung per Commit statt per Image, siehe *Änderung*)

*Kontext*

Die öffentliche Instanz soll 0 Euro kosten, ohne Kreditkarte laufen und trotzdem nachvollziehbar und sicher ausgeliefert werden (03 Abschnitt 9, 04 Phase 7). Bis Phase 6 baut Render das Image selbst aus `main`. Damit ist das ausgelieferte Image nicht dasselbe, das in CI geprüft wurde, und ein Rückrollen auf einen bestimmten Stand ist Handarbeit.

*Entscheidung*

- Anwendung auf Render Free (ein Container, ADR-0003), Datenbank auf Neon Free, Projektseite auf Cloudflare Pages Free. Alle drei blockieren bei Überschreitung, statt abzurechnen.
- Ein Tag `v*` baut das Image in GitHub Actions, prüft es mit Trivy, erzeugt eine SBOM und schiebt es nach GHCR. Render liefert über den Deploy Hook genau den Commit des Tags aus (`ref`) und baut ihn mit demselben Dockerfile und denselben, per Digest festgelegten Basis-Images.
- Freigabe über das Environment `production`; Migration mit der Eigentümerrolle als eigener Schritt vor dem Deploy, die Anwendung läuft als `gitv_app`.
- Nach dem Deploy: Warten auf die neue Version unter `/health`, Smoke-Test, bei Fehlschlag automatisch der Commit des vorherigen Tags, sofern der neue Tag keine Migration hinzufügt.
- Ein nächtlicher Lauf prüft die Live-Instanz mit demselben Smoke-Test.

*Folgen*

- Ausgeliefert wird der geprüfte Quellstand, nicht byte-genau das geprüfte Image. Abweichen kann nur, was zwischen den beiden Builds aus dem Netz kommt; Python- und npm-Pakete sind über Lockfiles mit Hashes festgelegt, Basis-Images über Digest. Die Pakete des Betriebssystems im Basis-Image sind damit ebenfalls fest.
- Auto-Deploy aus Git ist aus; ein Merge nach `main` liefert nicht aus.
- Eine ältere Version startet nicht auf einer Datenbank mit neuerer Revision (`alembic upgrade head` beim Start kennt sie nicht). Der Workflow rollt deshalb nur zurück, wenn der Tag keine Migration hinzufügt; sonst wird vorwärts behoben.
- Kaltstart von etwa 30 Sekunden (gemessen 28,8 s) bleibt; die Projektseite ist sofort da und weist darauf hin.

*Ausweichplan*

| Fall | Ausweichen auf | Aufwand |
|---|---|---|
| Render ändert den Free-Plan | Koyeb Free oder Fly.io; das Image aus GHCR ist unabhängig vom Anbieter, dort dann per Digest ausliefern | etwa 2 h: Dienst anlegen, Variablen, Deploy Hook ersetzen |
| Neon ändert den Free-Plan | Supabase Free oder ein PostgreSQL bei einem anderen Anbieter; Schema über Alembic, Daten über `pg_dump` | etwa 2 h |
| Cloudflare Pages fällt weg | GitHub Pages (statische Seite ohne Build); Kopfzeilen dann nur über `<meta>` | etwa 1 h |
| Kontingent im Monat erschöpft | Hinweis auf der Projektseite, Video und Beispielbericht bleiben erreichbar | – |

*Wie überprüft*

`backend/tests/unit/test_deploy_workflow.py` (Aktionen per Commit gepinnt, Trivy per Digest, keine Ausdrücke im Shell-Code, Rechte je Job, Reihenfolge Prüfung vor Push und Rückrollen bei Fehler), `backend/tests/unit/test_smoke_and_tls.py` (Smoke-Test wartet auf den Kaltstart, erkennt fehlende Berichte). Erster echter Lauf mit Tag und Freigabe: 22.12.2026, `v0.9.0`, grün (PROGRESS, AP-7.4).

*Änderung 22.12.2026*

Geplant war, dass Render das Image aus GHCR per Digest bezieht (`imgURL`). Render kann einen an Git gebundenen Dienst aber nicht auf ein Image umstellen; ein neuer Dienst hätte eine neue Adresse oder eine Ausfallzeit bedeutet, und an `gitv-platform.onrender.com` hängen die Callback-URL der GitHub App, `GITV_PUBLIC_URL` und alle Links. Entschieden (Option A): Dienst bleibt an Git gebunden, Auslieferung per `ref`. Verworfen (Option B): neuer Dienst aus dem Image, byte-genau, aber mit Adresswechsel. Dabei aufgefallen und behoben: Das Rückrollen hätte nach einer neuen Migration eine Version ausgeliefert, die nicht startet; der Workflow prüft das jetzt (`test_deploy_by_commit_and_no_rollback_over_new_migrations`).
