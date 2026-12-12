**Erklärnotiz Phase 2: von Paketen zu Schwachstellen**

*AP-2.2 OSV-Adapter (`adapters/osv/client.py`)*

- Stapel zu 500 Abfragen. Nur Pakete mit lesbarer Version werden abgefragt.
- Kommt `next_page_token`, wird nur diese Abfrage erneut gestellt.
- Drei Versuche bei 429, 5xx, Zeitüberschreitung und Netzfehler, mit Wartezeiten 0,5 s und 1 s; danach `AdvisorySourceUnavailableError`.
- Eine Antwort ohne `results` oder mit falscher Länge gilt als Ausfall. Ein Ausfall wird nie zu "keine Funde".
- Details: höchstens 5 gleichzeitig; jede Kennung wird einmal geladen.

*AP-2.3 Schweregrad (`domain/advisories/severity.py`)*

- Reihenfolge: zuerst CVSS 4.0, dann CVSS 3.x (Bibliothek `cvss`), dann die Angabe der Quelle (`MODERATE` wird Medium), sonst Unknown.
- Ein ungültiger Vektor wird übersprungen, nicht als Fehler behandelt.
- In der Gruppe gilt die höchste Stufe; bei gleicher Stufe der höhere Wert. Die Herkunft (Methode und Kennung) bleibt erhalten und wird angezeigt.
- Präzisierung: Ein Wert von 0,0 ergibt Unknown, weil FR-VI-05 Low erst über 0 beginnen lässt.

*AP-2.4 Gruppen (`group.py`)*

- Union-Find über Kennung und Aliasse, daher transitiv und unabhängig von der Reihenfolge; ein Test prüft alle Permutationen.
- Der Anzeigename ist die kleinste CVE, sonst die kleinste GHSA, sonst die kleinste Kennung.

*AP-2.5 Korrigierte Version (`fixed.py`)*

- Alle `fixed`-Ereignisse aus passenden `affected`-Einträgen (Ökosystem gleich, Name normalisiert gleich, keine GIT-Bereiche).
- Davon die kleinste Version über der installierten.
- npm vergleicht nach SemVer-Vorrang (eigene Funktion `semver_key`), PyPI nach PEP 440.
- Vorabversionen zählen nach der Regel mit, zum Beispiel `2.0.0-rc.1` vor `2.0.0`.

*AP-2.6 Zwischenspeicher (`adapters/postgres/advisory_cache.py`)*

- Dekorierer um die Quelle: Er liest frische Einträge (jünger als 24 Stunden) aus `advisories` und lädt nur fehlende nach (Upsert).
- Die Uhr ist ein Port, damit der Test die Zeit vorstellen kann.
- Tests laufen gegen ein echtes PostgreSQL 17 aus Testcontainers.
- Windows-Falle: psycopg kann im asynchronen Modus die Proactor-Schleife nicht nutzen, darum stellt `conftest.py` lokal auf die Selector-Schleife um.

*Selbstprüfung*

1. Warum speichert GitV die Batch-Abfrage nicht zwischen?
2. Welche korrigierte Version gilt für `qs 6.7.0`, wenn die Fixes bei 6.2.4, 6.7.3 und 6.10.3 liegen?
3. Wie entsteht aus GHSA-a, PYSEC-b und CVE-1 eine Gruppe?
