**ADR-0004: Kein Ausführen von Paketmanagern oder fremdem Code auf dem Server**

Status: angenommen, 12.12.2026

*Kontext*

GitV liest Repositories beliebiger Personen. `npm install`, `uv sync` oder Build-Skripte würden fremden Code auf dem GitV-Server ausführen (NZ6, SEC-02).

*Optionen*

- Paketmanager auf dem Server aufrufen, um den Abhängigkeitsbaum zu erhalten.
- Lockfiles nur als Daten lesen (JSON, TOML, Textzeilen).

*Entscheidung*

GitV liest Lockfiles nur als Daten. Pakete werden weder installiert noch aufgelöst. Updates führt in Phase 6 ein Workflow im Ziel-Repository aus, nicht GitV.

*Folgen*

- Ohne Lockfile kennt GitV keine indirekten Abhängigkeiten. `requirements.txt` ohne Versionen und Paketmanifeste ohne Lockfile werden nur gemeldet.
- Grenzen je Lauf: höchstens 20 Lockfiles, 5 MB je Datei, Ordner `node_modules`, `vendor`, `.venv` übersprungen.
- Die Pfadauflösung für npm bildet die Node-Suche nach (eigenes `node_modules`, dann aufwärts), ohne Node auszuführen.

*Wie überprüft*

Paketanzahl gleich `npm ls --all` (52) und `uv tree` (16) für die Demo-Repos, gemessen am 12.12.2026; Tests `test_phase_1_gate_*`.
