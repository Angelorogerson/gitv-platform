**Vergleich mit OSV-Scanner**

Stand 12.12.2026. Maßstab: OSV-Scanner (Docker-Image `ghcr.io/google/osv-scanner`, `scan source`) auf den Demo-Repos, Ausgabe in `docs/baseline/`.

| Demo-Repo | Pakete | Kennungen OSV-Scanner | Kennungen GitV | Nur GitV | Nur OSV-Scanner |
|---|---|---|---|---|---|
| gitv-demo-npm | 52 | 21 | 21 | 0 | 0 |
| gitv-demo-python | 16 | 33 | 33 | 0 | 0 |

- Keine Abweichung. Geprüft mit `backend/tests/integration/test_phase2_gate.py` gegen aufgezeichnete OSV-Antworten.
- GitV fasst die 21 Kennungen des npm-Repos zu 20 Funden zusammen (Aliasgruppen, FR-VI-03); OSV-Scanner zeigt Gruppen ebenfalls getrennt im Feld `groups`.
- Scandauer und der Vergleich über die URL folgen in AP-3.5.
