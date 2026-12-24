**Erklärnotiz Phase 6: Update anstoßen, prüfen, Fixed (AP-6.3 bis AP-6.7, ohne echte App)**

*Was*

- `domain/remediation/verification.py`: Bewertung der Checks (FR-CV-03) und Fixed-Regel (FR-CV-05) als reine Funktionen.
- `ports/remediation_host.py`, `adapters/github/app.py` (`GitHubRemediation`): Workflow anstoßen, Lauf finden, Pull Request öffnen und lesen, Checks lesen; Fehler werden zu `workflow_missing`, `pull_request_exists`, `app_permission_missing`.
- `adapters/fakes/remediation_host.py`: dasselbe im Speicher für Tests und lokale Entwicklung.
- `adapters/postgres/remediations.py`, Migration 0005: ein Versuch je Zeile, höchstens ein offener je Fund.
- `services/remediation_service.py`: Start mit allen Prüfungen, dann Schritt für Schritt bei jedem "Check again".
- `api/remediation_routes.py`: Start, letzter Versuch eines Funds, ein Versuch, Aktualisieren.
- `workflows/gitv-remediate.yml`: Vorlage für das Ziel-Repository. Kopien liegen lokal in beiden Demo-Repos auf `feat/gitv-remediate`, noch nicht geschoben.
- Oberfläche: Abschnitt "Automatic update" mit sechs Schritten, Checks, Fehlergrund mit Link, Vergleich vorher und nachher.

*Ablauf*

```mermaid
sequenceDiagram
  participant U as Nutzer
  participant G as GitV
  participant H as GitHub (App)
  participant W as Workflow im Ziel-Repo
  U->>G: POST /findings/{id}/remediations
  G->>H: Installation gehört Nutzer?
  G->>H: workflow_dispatch(Paket, Version, Branch)
  H->>W: Lauf starten
  W->>H: Branch gitv/fix-… schieben
  U->>G: POST /remediations/{id}/refresh
  G->>H: Lauf gefunden und grün?
  G->>H: Pull Request öffnen (App-Token)
  H->>H: CI des Repos läuft
  G->>H: Checks am Kopf-Commit
  G->>G: Scan des Kopf-Commits (verification)
  U->>H: Merge
  G->>G: Scan des Standard-Branches
  G->>G: Fixed mit drei Nachweisen
```

*Warum so*

- Jede Prüfung als reine Funktion: "Jede Bedingung von Fixed einzeln verletzt ergibt nicht Fixed" ist ein parametrisierter Unit-Test, unabhängig von GitHub (Tor AP-6.5).
- Fortschritt nur auf Anfrage, nicht im Hintergrund: FR-CV-02, und es braucht keinen Webhook-Empfänger.
- `failed` bei einem roten Check, auch wenn andere noch laufen: das Ergebnis kann nicht mehr grün werden.
- Ein unbekannter Abschluss eines Checks zählt nicht als bestanden.
- Neue Commits im Pull Request setzen die Prüfung zurück, sonst gälte grüne CI eines alten Stands.
- Der Scan des Standard-Branches setzt einen Fund in Behebung nicht selbst auf Fixed ("not confirmed by CI"); das macht der Dienst mit Nachweisen.
- `scans.trigger` kennt nur `manual` und `verification` (10). Der Scan nach dem Merge ist ein normaler Scan des Standard-Branches; ein vorhandener Scan desselben Commits wird wiederverwendet.

*Fallen*

- Ein angestoßener Lauf meldet als Branch den Standard-Branch, nicht den neuen. Deshalb trägt der Titel des Laufs den Branch (`run-name`).
- Unter Windows startet `bash` das Linux-Subsystem; der Test der Workflow-Eingaben hing. Er nutzt jetzt Git Bash oder wird übersprungen, mit Zeitlimit.
- CSS-Klassen `steps` und `progress-steps` gab es schon; die Schritte heißen jetzt `fix-steps`.
- Gleich nach dem Start nicht automatisch aktualisieren: Der Lauf ist dann bei GitHub noch nicht sichtbar.

*Lücke im Plan*

B-19: Validation Running hat keinen Ausweg, wenn der Pull Request ohne Merge geschlossen wird oder der Scan den Fund weiter enthält. FR-RW-02 kennt dafür keinen Übergang; der Versuch endet, der Fund bleibt stehen. Vorschlag in OP-22. Entschieden 24.12.2026 (Option A): Der Fund geht zurück auf Remediation Planned, beim geschlossenen Pull Request mit `pull_request_closed`, sonst mit `validation_failed` und Grund `not_resolved` oder `scan_failed` (`_back_to_planned` in `remediation_service.py`; Tests `test_op_22_*`).

*Wie getestet*

- Unit: `test_verification.py` (25), `test_system_events.py` (neuer Fall), `test_workflow_template.py` (21, davon 14 Bash-Läufe).
- Integration: `test_github_remediation.py` (15, Antworten nach der GitHub-Dokumentation gebaut).
- API: `test_remediations_api.py` (14), darunter der ganze Kreislauf bis Fixed mit Vergleich vorher und nachher.
- Oberfläche: vier Tests im Block "automatic update"; von Hand im Browser mit Attrappe bis zum Scan des Branches.

*Selbstprüfung*

1. Warum öffnet nicht der Workflow den Pull Request?
2. Welche drei Nachweise stehen beim Übergang nach Fixed im Verlauf?
3. Was passiert, wenn nach grüner CI ein weiterer Commit in den Pull Request kommt?
