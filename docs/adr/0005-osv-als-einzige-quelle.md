**ADR-0005: OSV ist die einzige Quelle für Schwachstellen**

Status: angenommen, 12.12.2026

*Kontext*

GitV braucht je Paketversion die bekannten Schwachstellen mit Kennungen, Schweregrad und korrigierten Versionen, kostenlos und ohne Konto.

*Optionen*

- Mehrere Quellen (NVD, GitHub Advisory Database, PyPI Advisory Database) selbst zusammenführen.
- OSV abfragen, das diese Quellen bereits im gemeinsamen Format bündelt.

*Entscheidung*

Nur OSV (`api.osv.dev`). Ob eine Version betroffen ist, entscheidet OSV durch die Abfrage mit Version; GitV rechnet das nicht nach (FR-VI-02). Details werden 24 Stunden in der Tabelle `advisories` zwischengespeichert, die Abfrage selbst nie.

*Folgen*

- Fällt OSV aus, endet der Scan mit `advisory_source_unavailable` statt mit "keine Funde" (FR-VI-07).
- Ergebnisse sind direkt mit OSV-Scanner vergleichbar (`docs/comparison-osv-scanner.md`).

*Wie überprüft*

Gleiche Kennungsmengen wie OSV-Scanner für beide Demo-Repos (Test `test_same_ids_as_osv_scanner`).
