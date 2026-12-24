**ADR-0012: Das Update läuft im Ziel-Repository, den Pull Request öffnet die App**

Status: angenommen, 17.12.2026 (umgesetzt mit Attrappe; die Machbarkeitsprobe von Hand aus AP-6.2 steht aus, Schritt 31 und folgende)

*Kontext*

GitV soll für eine direkte Abhängigkeit einen Pull Request mit dem Update öffnen (FR-RW-07, FR-CV-01). Das Update braucht den Paketmanager. Auf dem GitV-Server laufen keine Paketmanager und kein fremder Code (ADR-0004, SEC-02). Ein Pull Request, den ein Workflow mit dem Standard-Token öffnet, startet keine weiteren Workflows; dann liefe die CI des Ziel-Repositorys nicht.

*Entscheidung*

- Das Ziel-Repository enthält den Workflow `gitv-remediate.yml` (Vorlage in `workflows/`). GitV stößt ihn über die App per `workflow_dispatch` an, mit Ökosystem, Paket, Zielversion, Branch `gitv/fix-{Fund}-{6 Hex}` und Ordner des Lockfiles.
- Der Workflow prüft jede Eingabe gegen ein festes Muster, nutzt sie nur über Umgebungsvariablen, führt `npm install --package-lock-only --ignore-scripts` beziehungsweise `uv lock --upgrade-package` aus, prüft die Version im Lockfile, committet nur Manifest und Lockfile und schiebt den neuen Branch. Ein vorhandener Branch wird nie überschrieben.
- GitV findet den Lauf über seinen Titel (`run-name: gitv <branch>`), weil ein angestoßener Lauf den Standard-Branch als Branch meldet.
- Den Pull Request öffnet GitV mit dem Installations-Token der App. Dadurch startet die normale CI am Pull Request.
- Danach liest GitV auf Anfrage Pull Request und Checks, scannt den Kopf-Commit (Auslöser `verification`) und nach dem Merge den Standard-Branch (Auslöser `manual`, ein vorhandener Scan desselben Commits wird wiederverwendet). Erst dann ist der Fund Fixed (FR-CV-05).

*Folgen*

- Wer GitV schreiben lassen will, muss die Datei einmal in sein Repository legen (Anleitung `docs/setup-own-repository.md`). Fehlt sie, meldet GitV `workflow_missing`.
- Das Update läuft mit den Rechten des Workflows im Ziel-Repository (`contents: write`), nicht mit denen von GitV. Ohne Skripte des Pakets läuft dabei kein fremder Code.
- `--save-exact` schreibt bei npm eine feste Version ins Manifest, auch wenn vorher ein Bereich stand.
- Endet ein Versuch, während der Fund in Validation Running steht (Pull Request ohne Merge geschlossen, Fund in einem Prüfscan noch vorhanden, Prüfscan gescheitert), geht der Fund mit Grund zurück auf Remediation Planned; ein neuer Versuch ist möglich. Bis 24.12.2026 blieb er dort stehen (B-19, entschieden mit OP-22).

*Wie überprüft*

`tests/api/test_remediations_api.py` (ganzer Kreislauf bis Fixed, Checks rot, keine Checks, Pull Request geschlossen, Lauf gescheitert, Hauptversion, fremdes Repository, Workflow fehlt), `tests/integration/test_github_remediation.py` (Anfragen an GitHub nach der Dokumentation gebaut), `tests/unit/test_workflow_template.py` (gepinnte Aktionen, Rechte, keine Eingabe im Shell-Code, 10 bösartige Eingaben werden in Bash abgelehnt). Offen: Probe mit echter App in einem Demo-Repo (AP-6.2) und das Tor aus 04 Phase 6 (dreimal ohne Eingriff).
