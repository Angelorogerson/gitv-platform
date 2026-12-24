**Changelog**

Format nach [Keep a Changelog](https://keepachangelog.com/de/1.1.0/), Versionen nach [Semantic Versioning](https://semver.org/lang/de/). Kennungen (AP, FR, ADR) verweisen auf die Planung und `docs/`.

**[Unreleased]**

**[0.10.0] – 2026-12-24 – OP-22 und Prüfungen der Phasen 7 und 8**

Bringt den Rückweg aus Validation Running live, damit die Gegenprobe im Video mit der Live-Instanz gezeigt werden kann.

*Geändert*

- FR-RW-02 und FR-CV-04 nach OP-22: Endet ein automatisches Update, während der Fund in Validation Running steht (Pull Request ohne Merge geschlossen, Fund in einem Prüfscan noch vorhanden, Prüfscan gescheitert), geht der Fund mit Grund zurück auf Remediation Planned; ein neuer Versuch ist möglich (B-19).

*Geprüft*

- Passiver ZAP-Lauf gegen die Live-Instanz: 0 FAIL, zwei informative Warnungen, begründet in `docs/security-review.md` (AP-7.7).

*Hinzugefügt*

- README: Bildfolge der echten Probe vom 22.12.2026 und Messwerte zu Speicher, Behebungsdauer, Observatory und Frischstart (AP-8.1).
- Bedrohungsmodell Fassung 1.0 mit Auslieferung und Betrieb (T-20 bis T-25, AP-6.7); Prüfung der Live-Instanz um 0.9.0 und Observatory A+ ergänzt (AP-7.7).

*Behoben*

- `scripts/fresh-start.sh` nutzt einen eigenen Compose-Projektnamen; vorher hätte das Aufräumen das Datenbank-Volume eines lokalen Checkouts gelöscht.
- `backend/scripts/measure_memory.py` erreicht die Datenbank wieder (Host `db`, TLS-Pflicht) und zeigt bei einem Fehlstart die Container-Logs.

**[0.9.0] – 2026-12-22 – Phasen 5 bis 8**

Erste Auslieferung über `deploy.yml`. Die Versionen 0.6.0 bis 0.8.0 wurden nicht einzeln getaggt; ihr Inhalt steht hier. 1.0.0 folgt nach Video und Abschluss der offenen Prüfungen.

*Hinzugefügt*

- Anmeldung über die GitHub App mit Sitzungen auf dem Server (AP-5.5, ADR-0011).
- Zustandswechsel je Fund mit Eigentumsprüfung und Systemwechseln nach Scans (AP-5.6).
- Automatisches Update direkter Abhängigkeiten: Workflow-Vorlage `gitv-remediate.yml`, Pull Request durch die App, Auswertung der Checks, Scan des Branches und nach dem Merge, *Fixed* mit Nachweisen (AP-6.3 bis AP-6.6, ADR-0012, ADR-0013).
- Behebungsbericht und JSON-Schemas der Berichte; Berichte sind byte-gleich bei gleicher Eingabe (AP-7.1).
- JSON-Logs ohne Geheimnisse, Fehlerseite, `Retry-After` an der Tagesgrenze, TLS-Pflicht der Datenbank (AP-7.2, AP-7.3).
- Smoke-Test und Seed `python -m gitv.tools.smoke`, Auslieferung aus Tags mit Trivy, SBOM, Freigabe und Rückrollen, nächtliche Prüfung der Live-Instanz (AP-7.4, ADR-0014).
- Projektseite `site/` mit Impressum und Datenschutz (Platzhalter), Link-Prüfung, Frischstart-Skript, Offline-Demo `docker compose --profile demo` (AP-7.5, AP-8.3).
- Bedrohungsmodell, Betriebshandbuch, Prüfung der Live-Instanz (AP-6.7, AP-7.6, AP-7.7).

*Geändert*

- Zähler der Limits werden nach 48 Stunden gelöscht (OP-14).
- Auslieferung per Commit des Tags statt per Image (Render-Dienst bleibt an Git gebunden), Basis-Images im Dockerfile per Digest, kein Rückrollen über neue Migrationen (ADR-0014).

*Behoben*

- `SET ROLE gitv_app` scheiterte auf Neon (Eigentümer ohne Superuser, PostgreSQL 16 und neuer); Migration 0006.

*Bekannt*

- Validation Running hat keinen Ausweg, wenn der Pull Request geschlossen wird oder der Fund bleibt (B-19, OP-22). Behoben in [Unreleased].

**[0.5.0] – 2026-12-12**

- Stufe A online: Scan über die Repository-Adresse, Fundliste mit Priorität, Fund-Detail mit Pfad und Plan, Vergleich zweier Scans, Bericht als JSON und Markdown, Limits und Warteschlange, Sicherheitskopfzeilen, End-to-End-Tests (Phase 4, ADR-0009).

**[0.4.0] – 2026-12-12**

- Datenmodell, Prioritätsregeln P1 bis P4, Scan-Dienst mit Arbeiter auf PostgreSQL, Identität der Funde und Vergleich, Messung gegen OSV-Scanner (Phase 3, ADR-0007, ADR-0008).

**[0.3.0] – 2026-12-12**

- OSV-Abgleich mit Stapeln und Details, Schweregrad aus CVSS 3.x und 4.0, Zusammenführung über Aliasse, Zwischenspeicher (Phase 2, ADR-0005, ADR-0006).

**[0.2.0] – 2026-12-12**

- Repository-Adresse prüfen, GitHub-Adapter, Lockfiles finden, Parser für `package-lock.json`, `uv.lock` und `requirements.txt`, Abhängigkeitsgraph mit kürzestem Pfad (Phase 1, ADR-0001 bis ADR-0004).
