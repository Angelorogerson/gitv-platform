**Vergleich mit OSV-Scanner**

Stand 12.12.2026. Maßstab: OSV-Scanner (Docker-Image `ghcr.io/google/osv-scanner`, `scan source`) auf den Demo-Repos, Ausgabe in `docs/baseline/`.

| Demo-Repo | Pakete | Kennungen OSV-Scanner | Kennungen GitV | Nur GitV | Nur OSV-Scanner |
|---|---|---|---|---|---|
| gitv-demo-npm | 52 | 21 | 21 | 0 | 0 |
| gitv-demo-python | 16 | 33 | 33 | 0 | 0 |

- Keine Abweichung. Geprüft mit `backend/tests/integration/test_phase2_gate.py` gegen aufgezeichnete OSV-Antworten.
- GitV fasst die 21 Kennungen des npm-Repos zu 20 Funden zusammen (Aliasgruppen, FR-VI-03); OSV-Scanner zeigt Gruppen ebenfalls getrennt im Feld `groups`.

*Messung mit Zeitnahme (AP-3.5, Z1, OP-11)*

Gemessen am 12.12.2026 mit `backend/scripts/compare_osv_scanner.py` auf einem Windows-Laptop gegen die echten Dienste (GitHub ohne Token, OSV). Die Dauer umfasst Dateien lesen, parsen, OSV-Abfrage und alle Details, ohne Datenbank.

| Repository | Pakete | OSV-Scanner | GitV | Nur GitV | Nur OSV-Scanner | Dauer GitV |
|---|---|---|---|---|---|---|
| gitv-demo-npm (Ordner) | 52 | 21 | 21 | 0 | 0 | 5,9 s |
| gitv-demo-python (Ordner) | 16 | 33 | 33 | 0 | 0 | 10,4 s |
| facebook/create-react-app (URL) | 2.103 | – | 297 | – | – | 26,1 s |
| mozilla/pdf.js (URL) | 817 | – | 7 | – | – | 5,6 s |

- Z1 (Scan unter 60 Sekunden bei 1.500 Paketen): erfüllt, 2.103 Pakete in 26,1 s.
- Die Zeit des Python-Demo-Repos stammt überwiegend vom Durchsuchen des lokalen `.venv`-Ordners durch die Ordner-Attrappe, nicht vom Abgleich.
- `facebook/create-react-app` antwortet heute unter `react/create-react-app`; GitV folgt der Weiterleitung innerhalb von `api.github.com`.
- Der Vergleich über die URL der Demo-Repos folgt, sobald sie auf GitHub liegen.
