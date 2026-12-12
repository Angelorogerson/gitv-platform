**Erklärnotiz Phase 3: Scan von Anfang bis Ende**

*AP-3.1 Tabellen (Migration 0002) und OP-12*

- `scans.status` ist der Lebenszyklus (`queued`, `running`, `finished`); `scans.outcome` ist das Ergebnis (`completed`, `no_supported_manifests`, `rate_limited`, `not_found_or_private`, `repository_host_unavailable`, `advisory_source_unavailable`, `internal_error`).
- Eindeutig ist (Repository, Commit, Anlass) nur für laufende und erfolgreiche Scans (Teilindex). Ein Scan, der am Kontingent scheiterte, darf wiederholt werden.
- `components.optional` und `components.unparsable` sind Wahrheitswerte.
- `audit_events` lehnt `UPDATE`, `DELETE` und `TRUNCATE` per Trigger ab. Das gilt unabhängig von den Rechten des Datenbanknutzers (FR-RA-02).
- Audit-Arten: `scan_finished`, `finding_detected`, `priority_changed`; später `state_changed`, `workflow_dispatched`, `pull_request_opened`.

*AP-3.2 Priorität (`domain/priority/rules.py`)*

- Rechnung: Basis plus Anhebung plus Absenkung, begrenzt auf 1 bis 4.
- Vier Begründungszeilen mit `delta`, damit die Oberfläche die Rechnung zeigen kann.
- Sortierung: Priorität, CVSS absteigend (fehlend zuletzt), Paketname.

*AP-3.3 Scan-Dienst und Arbeiter*

- `ScanService.run` spricht nur über Ports.
- Jeder erwartete Fehler wird zu einem `outcome`. Ein Ausfall von OSV speichert nie Funde.
- `append_audit` sperrt mit `pg_advisory_xact_lock`, liest den letzten Hash und hängt den neuen an. So bleibt die Kette auch bei gleichzeitigen Scans linear.

*AP-3.4 Identität und Vergleich*

- Ein Fund ist (Repository, Ökosystem, Paket, Anzeigename). Mehrere Lockfiles oder Versionen ergeben mehrere Vorkommen desselben Fundes.
- Vergleich: behoben, neu und unverändert über die Identität.
- Ein Fund, der verschwindet, während für dasselbe Paket ein neuer mit überlappenden Kennungen erscheint, heißt "umbenannt".

*AP-3.5 Vergleich und Messung*

- Skript `scripts/compare_osv_scanner.py`. Ergebnis und Z1-Messung stehen in `docs/comparison-osv-scanner.md`.

*Selbstprüfung*

1. Warum hat `scans` zwei Spalten für Zustand und Ergebnis?
2. Was verhindert, dass zwei Arbeiter denselben Scan holen?
3. Warum ist die Version nicht Teil der Identität eines Fundes?
