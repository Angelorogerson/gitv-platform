**GitV – Bedrohungsmodell (AP-6.7)**

Stand 17.12.2026, Entwurf für Phase 6. Grundlage: 12 Sicherheit und Datenschutz, ADR-0011 bis ADR-0013. Methode: Schutzgüter und Vertrauensgrenzen festlegen, je Grenze Bedrohungen nach STRIDE, dann Maßnahmen und Restrisiken.

**1. Schutzgüter**

- Repositories der Nutzer: Inhalt und Branches dürfen nur über einen vom Eigentümer gestarteten, prüfbaren Pull Request verändert werden.
- Geheimnisse von GitV: privater Schlüssel der App, Client-Secret, Datenbankpasswort, GitHub-Token für Lesezugriffe.
- Sitzungen angemeldeter Nutzer.
- Verlauf (Audit): nachvollziehbar und nicht unbemerkt änderbar.
- Verfügbarkeit der öffentlichen Instanz und das GitHub-Kontingent.

**2. Beteiligte und Angreifer**

- Besucher ohne Anmeldung: darf scannen und lesen.
- Angemeldeter Nutzer: darf Zustände und Updates nur für Repositories mit eigener Installation ändern.
- Angreifer im Internet ohne Konto; angemeldeter Fremder; Autor einer bösartigen Meldung oder eines bösartigen Pakets; Angreifer mit Schreibrecht im Ziel-Repository.

**3. Vertrauensgrenzen**

- Browser zu GitV (öffentliche API, Cookies).
- GitV zu GitHub (Lesen, App-Aufrufe) und zu OSV (Meldungen).
- GitV zum Workflow im Ziel-Repository (Eingaben über `workflow_dispatch`).
- Workflow zur Paketquelle (npm, PyPI).
- GitV zur Datenbank.

**4. Bedrohungen nach STRIDE**

| Nr. | Grenze | Art | Bedrohung | Maßnahme | Stand |
|---|---|---|---|---|---|
| T-01 | Browser | Spoofing | Fremder gibt sich als Eigentümer aus und startet ein Update | Anmeldung über GitHub; Eigentum per App-Installation und Konto-Kennung, nicht per Login oder URL (SEC-04) | umgesetzt, Test `foreign_repository_cannot_be_changed` |
| T-02 | Browser | Tampering | Fremde Seite löst schreibenden Aufruf aus (CSRF) | `SameSite=Lax`, CSRF-Kopfzeile je Sitzung, Vergleich in konstanter Zeit (SEC-07) | umgesetzt |
| T-03 | Browser | Spoofing | Gestohlenes Sitzungs-Cookie | `HttpOnly`, `Secure`, 8 Stunden, nur Hash gespeichert | umgesetzt; Restrisiko bis zum Ablauf |
| T-04 | Anmeldung | Spoofing | Angreifer schiebt seinen Code in den Rückruf (Login-CSRF) | `state` im kurzlebigen Cookie, Vergleich beim Rückruf | umgesetzt |
| T-05 | Anmeldung | Tampering | Offene Weiterleitung über `next` | Nur lokale Pfade | umgesetzt |
| T-06 | GitV zu Workflow | Tampering | Eingabe schleust Shell-Befehle in den Workflow ein (Paketname, Version, Branch, Ordner) | Strenge Muster im ersten Schritt; Eingaben nur als Umgebungsvariablen; Ordner ohne `..` | umgesetzt, 10 Fälle in Bash getestet |
| T-07 | Workflow zu Paketquelle | Elevation | Install-Skript des neuen Pakets läuft mit Schreib-Token | npm mit `--ignore-scripts --package-lock-only`, uv ohne Installation | umgesetzt; Restrisiko: Paket selbst bösartig, landet im PR |
| T-08 | Workflow | Tampering | Workflow überschreibt vorhandenen Branch | Prüfung vor dem Push, Push nur eines neuen Ref | umgesetzt |
| T-09 | Workflow | Elevation | Kompromittierte Aktion | Aktionen per Commit-SHA gepinnt, Test prüft das | umgesetzt |
| T-10 | GitV zu GitHub | Elevation | App hat mehr Rechte als nötig | Rechte je Aufruf, Contents nur lesen (ADR-0013) | Vorschlag, Probe AP-6.2 |
| T-11 | GitV zu GitHub | Information Disclosure | Diebstahl des App-Schlüssels | Nur in Umgebungsvariablen des Hosters, nie im Repository (SEC-05, SEC-11); Rotation beschrieben (SEC-19) | teilweise; Rotation in Phase 7 |
| T-12 | GitV zu GitHub | Repudiation | Unklar, wer ein Update gestartet hat | Audit-Eintrag mit Login, Branch und Schritten in der Hash-Kette | umgesetzt |
| T-13 | Ziel-Repository | Tampering | Jemand schiebt nach dem Öffnen weitere Commits in den PR, die CI ist dann für den alten Stand grün | Kopf-Commit wird bei jedem Lesen verglichen; bei Änderung beginnt die Prüfung neu | umgesetzt |
| T-14 | Ziel-Repository | Spoofing | Gefälschte Checks lassen die Prüfung bestehen | Fixed verlangt zusätzlich Scan des Branches und des Standard-Branches (FR-CV-05) | umgesetzt; Restrisiko: Checks mit Schreibrecht fälschbar |
| T-15 | Browser | Denial of Service | Viele Aktualisierungen verbrauchen das Kontingent | Höchstens alle 30 Sekunden je Behebung, atomar (FR-CV-02) | umgesetzt |
| T-16 | Browser | Denial of Service | Viele Scans | Limits je IP und Tag, Warteschlange (SEC-03) | umgesetzt in Phase 4 |
| T-17 | OSV | Tampering | Meldungstext enthält Links oder Erwähnungen für den PR | PR-Text aus Vorlagen, Fremdtext als Code (SEC-08) | umgesetzt in Phase 5 |
| T-18 | Datenbank | Tampering | Änderung des Verlaufs | Rolle `gitv_app` nur `INSERT` und `SELECT` auf `audit_events`, Hash-Kette (SEC-09) | umgesetzt |
| T-19 | Datenbank | Information Disclosure | Auslesen von Sitzungen | Nur Hash der Sitzungskennung | umgesetzt |

**5. Restrisiken**

- Ein bösartiges Paket in der Zielversion: GitV prüft nur bekannte Meldungen. Der Pull Request macht die Änderung sichtbar; die Entscheidung bleibt beim Eigentümer.
- Wer Schreibrecht im Ziel-Repository hat, kann Checks und Branch beeinflussen. GitV vertraut dem Repository so weit wie dessen eigene CI.
- Validation Running ohne Ausweg (B-19): kein Sicherheitsproblem, aber ein Fund kann hängen bleiben, bis OP-22 entschieden ist.
- Die Attrappen (`GITV_FAKE_LOGIN`) melden jeden an; in Produktion verweigert die App den Start damit.

**6. Offene Prüfungen**

- Probe mit echter App und gekürzten Rechten (AP-6.2).
- Rotation des App-Schlüssels einmal durchführen (SEC-19, Phase 7).
- ZAP-Lauf und Kopfzeilen-Prüfung vor der öffentlichen Demo (Phase 7).
