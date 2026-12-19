**GitV in einem eigenen Repository einrichten**

Für Scans ist nichts einzurichten: jedes öffentliche Repository lässt sich über seine Adresse prüfen. Die folgenden Schritte braucht nur, wer Zustände ändern oder Updates als Pull Request öffnen lassen will.

**1. Voraussetzungen**

- Öffentliches Repository mit `package-lock.json` (Version 2 oder 3) oder `uv.lock`.
- Eine CI, die bei Pull Requests läuft (zum Beispiel GitHub Actions mit `on: pull_request`). Ohne Checks wertet GitV nach 10 Minuten `no_checks`, das gilt als nicht bestanden.

**2. GitV-App installieren**

1. Die App der GitV-Instanz auf dem Repository installieren (nur das Repository auswählen, nicht alle).
2. In GitV mit GitHub anmelden. GitV prüft bei jeder Änderung, ob die Installation zu deinem Konto gehört.

**3. Workflow hinzufügen**

1. `workflows/gitv-remediate.yml` aus diesem Repository unverändert nach `.github/workflows/gitv-remediate.yml` im eigenen Repository kopieren.
2. Auf den Standard-Branch bringen. Ohne die Datei meldet GitV beim Start `workflow_missing`.
3. In den Einstellungen des Repositorys unter Actions muss "Read and write permissions" für das Workflow-Token erlaubt sein, oder die Datei behält ihre eigene Angabe `permissions: contents: write`, wenn die Organisation das zulässt.

**4. Ablauf**

1. Auf der Fundseite "Open update pull request" wählen. Bei einer neuen Hauptversion ist eine Bestätigung nötig.
2. GitV startet den Workflow. Er ändert nur Manifest und Lockfile und schiebt den Branch `gitv/fix-…`.
3. "Check again" (höchstens alle 30 Sekunden): GitV öffnet den Pull Request, liest die Checks und scannt den Kopf-Commit. Sind alle Checks grün und der Fund dort weg, zeigt GitV "Verified on branch".
4. Den Pull Request selbst prüfen und mergen. Nach dem nächsten "Check again" scannt GitV den Standard-Branch; ist der Fund weg, wird er Fixed mit Nachweisen.

**5. Was GitV nicht tut**

- GitV mergt nie selbst und schreibt keine Dateien mit eigenen Rechten.
- Indirekte Abhängigkeiten (Maßnahme `update_parent`) und Funde ohne korrigierte Version werden nicht automatisch geändert.
- Der Workflow führt keine Skripte der Pakete aus. Ob das Update funktioniert, entscheidet deine CI.
