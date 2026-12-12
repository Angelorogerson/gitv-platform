**ADR-0006: Zusammenführung über Aliasse, Identität ohne Version**

Status: angenommen, 12.12.2026

*Kontext*

Dieselbe Schwachstelle erscheint unter mehreren Kennungen (GHSA, PYSEC, CVE). Ein Fund soll ein Update überleben, das ihn nicht behebt.

*Entscheidung*

- Meldungen werden transitiv über `id` und `aliases` gruppiert (Union-Find); zurückgezogene fallen weg (FR-VI-03).
- Anzeigename: CVE, sonst GHSA, sonst die kleinste Kennung (FR-VI-04).
- Identität des Fundes: Repository, Ökosystem, normalisierter Paketname, Anzeigename; nicht die Version (FR-VI-08).

*Folgen*

- Ändert OSV später Aliasse, kann sich der Anzeigename ändern; der Scan-Vergleich erkennt das als "umbenannt", wenn sich die Kennungsmengen überschneiden (AP-3.4).

*Wie überprüft*

Test über alle Reihenfolgen einer Aliaskette (`test_fr_vi_03_alias_chain_becomes_one_group_in_any_order`).
