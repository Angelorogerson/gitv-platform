**ADR-0008: PostgreSQL als Datenbank und Warteschlange, Arbeiter im Webprozess**

Status: angenommen, 12.12.2026

*Kontext*

Der kostenlose Betrieb erlaubt einen Webdienst und eine Datenbank. Ein eigener Warteschlangendienst (Redis, Broker) und ein zweiter Prozess kosten Geld oder Ressourcen.

*Entscheidung*

Scans sind Zeilen in `scans`. Der Arbeiter im Webprozess holt den nächsten mit `FOR UPDATE SKIP LOCKED` und setzt `running`; Scans, die länger als 5 Minuten `running` sind, gehen zurück auf `queued`, nach drei Versuchen enden sie mit `internal_error`.

*Folgen*

- Ein Neustart verliert keinen Scan.
- Höchstens ein Scan je Arbeiter gleichzeitig; für das Portfolio ausreichend (Warteschlange höchstens 20).

*Wie überprüft*

`test_two_workers_never_take_the_same_scan` (10 gleichzeitige Arbeiter, 5 Scans), `test_stale_running_scan_is_requeued`.
