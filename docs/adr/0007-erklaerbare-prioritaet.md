**ADR-0007: Erklärbare Priorität mit kleiner Regeltabelle**

Status: angenommen, 12.12.2026

*Kontext*

Der offizielle Schweregrad allein sagt nicht, was zuerst zu beheben ist. Ein gewichteter Punktwert wäre schwer zu erklären und zu testen.

*Entscheidung*

Ausgangswert nach Schweregrad, eine Stufe höher bei direkter Produktionsabhängigkeit mit Korrektur, eine Stufe tiefer bei reiner Entwicklungsabhängigkeit, begrenzt auf P1 bis P4 (FR-PR-01 bis FR-PR-04). Jede Regel schreibt eine Begründungszeile als Schlüssel mit Parametern, immer in derselben Reihenfolge (FR-PR-05).

*Grenzen*

- Keine Erreichbarkeitsanalyse: Ob der verwundbare Code aufgerufen wird, prüft GitV nicht.
- Keine Ausnutzungsdaten (zum Beispiel EPSS oder KEV) im MVP.
- Bei mehreren Vorkommen eines Fundes entscheidet das dringendste.

*Wie überprüft*

Beispieltabelle aus 02 als parametrisierter Test (`test_fr_pr_example_table_from_02`); Prioritätsänderungen erscheinen im Audit (`test_fr_pr_07_priority_change_is_audited`).
