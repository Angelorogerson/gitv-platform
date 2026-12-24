**GitV – 02 Umfang und Fachregeln**

Stand: 11.12.2026. Version 1.0. Diese Regeln sind die Spezifikation des Kerns. Jede Regel bekommt mindestens einen Unit-Test, der ihre Kennung im Namen trägt (zum Beispiel `test_fr_pr_03_dev_only_lowers_priority`).

**1. Umfang**

*Stufe A – Intelligence (bis v0.5.0), für jedes öffentliche GitHub-Repository*

- Repository per URL verbinden, Standard-Branch und Commit-SHA festhalten
- Lockfiles finden und lesen: `package-lock.json` (Version 2 und 3), `uv.lock`, `requirements.txt` (nur fest gepinnte Zeilen)
- Pakete normalisieren, direkt/indirekt und prod/dev unterscheiden, Abhängigkeitspfad zeigen
- Abgleich mit OSV, Zusammenführung doppelter Meldungen, Schweregrad, betroffene und korrigierte Versionen, Quellenlinks
- Priorität P1 bis P4 mit Begründung
- Scans speichern, zwei Scans vergleichen (neu, behoben, unverändert)
- Web-Oberfläche und REST-API, ohne Anmeldung nutzbar, mit Rate-Limit

*Stufe B – Remediation und Verification (bis v0.7.0)*

- Anmeldung mit GitHub
- Zustände je Fund mit Pflichtbegründung und Audit-Verlauf
- Behebungsplan und Update-Kandidat
- Issue- und Pull-Request-Entwurf als Text (für jedes Repository)
- Nur mit installierter GitHub App: Update-Workflow anstoßen, Pull Request öffnen, Check-Ergebnisse lesen, neuen Commit scannen, Fund verifizieren, Vorher-Nachher zeigen

*Bis v1.0.0*

- Berichte als JSON und Markdown
- Öffentliche Demo, Projektseite, Video

*Nicht im MVP, mit Grund*

| Funktion aus deiner Beschreibung | Entscheidung | Grund |
|---|---|---|
| Private Repositories | Phase 9 | Mehr Rechte, mehr Verantwortung für fremde Daten |
| Maven, Go, weitere Ökosysteme | Phase 9 | Maven hat kein Lockfile; Graph nur über Build oder SBOM |
| `poetry.lock`, `yarn.lock`, `pnpm-lock.yaml` | Phase 9 | Je Parser 4 bis 6 Stunden; zwei Ökosysteme reichen als Nachweis |
| Zweite Schwachstellenquelle | entfällt | OSV bündelt die relevanten Quellen bereits |
| Automatischer PR für indirekte Abhängigkeiten | Phase 9 | Braucht Overrides oder Update des Elternpakets; im MVP nur Plan-Text |
| Webhooks | Phase 9 | Der kostenlose Dienst schläft; Zustellung unzuverlässig |
| PDF-Bericht | Phase 9 | Markdown lässt sich drucken; PDF bringt keinen neuen Nachweis |
| Benachrichtigungen, geplante Scans | Phase 9 | Brauchen Dauerbetrieb |
| KI-Erklärungen | Phase 9 | Bewusst zuletzt; hinter Schnittstelle mit Attrappe |
| Kommandozeile `gitv` | Phase 9 | Die API deckt den Zweck ab |
| Teams und Rollen | entfällt | Kein Nachweiswert für den Aufwand |
| SBOM (SPDX) einlesen | Phase 9 | Lockfiles liefern Pfade und dev/prod verlässlich (ADR-0001); die SBOM ist der Weg für Maven in Phase 9 (OP-8) |
| Auswertung im Ziel-Repository getrennt nach Unit-, API- und End-to-End-Tests | Phase 9 | GitV bewertet Check-Ergebnisse (FR-CV-03); Checks tragen frei gewählte Namen, eine Zuordnung zur Testart bräuchte Vorgaben an das Ziel-Repository (OP-16) |

**2. Begriffe**

- *Scan:* eine Untersuchung eines Repositorys zu genau einem Commit-SHA.
- *Paket (Component):* Ökosystem, normalisierter Name, Version.
- *Meldung (Advisory):* ein Eintrag aus OSV, zum Beispiel `GHSA-…`, `PYSEC-…`.
- *Meldungsgruppe:* alle Meldungen, die über Aliasse dieselbe Schwachstelle beschreiben.
- *Fund (Finding):* eine Meldungsgruppe, die ein Paket eines Repositorys betrifft. Der Fund lebt über mehrere Scans.
- *Vorkommen (Occurrence):* der Fund in einem bestimmten Scan mit konkreter Version und Pfad.

**3. Repository Connector (FR-RC)**

- FR-RC-01: Angenommen werden nur `https://github.com/{owner}/{repo}` (optional mit `.git` oder abschließendem Schrägstrich). Owner und Repo müssen dem Muster `[A-Za-z0-9_.-]{1,100}` entsprechen. Alles andere wird mit Fehler `invalid_repository_url` abgelehnt. Ergänzt am 12.12.2026 (OP-19): `.` und `..` sind als Owner oder Repo nicht erlaubt; `.git/` ist erlaubt; Groß- und Kleinschreibung von Owner und Repo bleiben unverändert; Schema und Host nur klein geschrieben, kein `www`; Leerzeichen, Abfrageteil, Fragment, weitere Pfadteile, Port, Zugangsdaten und kodierte Zeichen ergeben den Fehler. Das Entfernen von Leerzeichen am Rand übernimmt die Oberfläche.
- FR-RC-02: GitV ruft ausschließlich `api.github.com` und `api.osv.dev` auf. Die Nutzereingabe wird nie als URL verwendet, sondern nur als Owner und Repo in feste Pfade eingesetzt.
- FR-RC-03: Zu Beginn eines Scans wird der Commit-SHA des Standard-Branches festgehalten. Alle Dateien werden zu genau diesem SHA gelesen.
- FR-RC-04: Gesucht werden Lockfiles im gesamten Dateibaum, höchstens 20 je Repository, höchstens 5 MB je Datei. Ordner `node_modules`, `vendor`, `.venv` werden übersprungen. Überschreitungen erscheinen als Hinweis im Scan, nicht als Fehler.
- FR-RC-05: Ein Repository ohne unterstütztes Lockfile ergibt einen abgeschlossenen Scan mit Status `no_supported_manifests` und einer Liste dessen, was gefunden und nicht unterstützt wurde.
- FR-RC-06: Private, archivierte oder nicht vorhandene Repositories ergeben unterscheidbare Fehler (`not_found_or_private`, `archived` als Hinweis).
- FR-RC-07: Ist das Anfragekontingent von GitHub erschöpft, endet der Scan mit `rate_limited` und nennt die Uhrzeit der Rücksetzung aus der Antwortkopfzeile.

**4. Dependency Intelligence (FR-DI)**

- FR-DI-01 (npm, Name): Namen bleiben unverändert, Vergleich in Kleinbuchstaben; Scope gehört zum Namen (`@scope/name`).
- FR-DI-02 (PyPI, Name): Normalisierung nach PEP 503: Kleinbuchstaben, Folgen aus `-`, `_`, `.` werden zu einem `-`. Beispiel: `Flask_SQLAlchemy` wird `flask-sqlalchemy`.
- FR-DI-03 (Version): npm nach SemVer, PyPI nach PEP 440 (Bibliothek `packaging`). Nicht lesbare Versionen werden gespeichert, als `unparsable` markiert und nicht abgeglichen; sie erscheinen im Scan als Hinweis.
- FR-DI-04 (Kennung): Jedes Paket erhält eine Package-URL, zum Beispiel `pkg:npm/%40babel/core@7.20.0` oder `pkg:pypi/flask-sqlalchemy@3.0.2`.
- FR-DI-05 (`package-lock.json`): Unterstützt sind `lockfileVersion` 2 und 3 über das Feld `packages`. Der Eintrag mit leerem Schlüssel ist das Projekt selbst. Einträge mit `link: true` (Workspaces) und ohne Version werden übersprungen. Version 1 wird mit Hinweis `unsupported_lockfile_version` abgelehnt.
- FR-DI-06 (direkt, npm): Direkt ist ein Paket, wenn sein Name in `dependencies`, `devDependencies` oder `optionalDependencies` des Projekteintrags steht und sein Pfad `node_modules/{name}` ist.
- FR-DI-07 (prod/dev, npm): `dev: true` bedeutet nur über Entwicklungsabhängigkeiten erreichbar (Scope `dev`). `devOptional` und alles ohne Kennzeichen gilt als `prod`. `optional: true` wird zusätzlich als Merkmal gespeichert.
- FR-DI-08 (Pfad, npm): Kanten entstehen aus dem Feld `dependencies` jedes Eintrags; aufgelöst wird wie bei Node: zuerst im eigenen `node_modules`, dann schrittweise nach oben. Gezeigt wird der kürzeste Pfad vom Projekt zum Paket; bei gleicher Länge der alphabetisch erste. Die Anzahl weiterer Pfade wird genannt. Präzisiert am 12.12.2026: gezählt werden weitere erreichbare Eltern des Pakets, nicht alle möglichen Pfade (deren Zahl wächst exponentiell).
- FR-DI-09 (`uv.lock`): Pakete aus den `[[package]]`-Einträgen; Kanten aus deren `dependencies`. Das Projekt selbst ist der Eintrag mit lokaler Quelle. Direkt ist, was das Projekt nennt; Scope `dev` hat, was nur über Entwicklungsgruppen erreichbar ist. Geprüft am 12.12.2026 an `uv.lock` (version 1, revision 5): Das Projekt ist der Eintrag mit `source = { editable = "." }` oder `source = { virtual = "." }`. Kanten stehen in `dependencies = [{ name = "…" }]`, optional mit `marker` und `extra`; Laufzeitkanten des Projekts sind dessen `dependencies` (direkt, `prod`), Entwicklungskanten stehen unter `[package.dev-dependencies]` je Gruppe (direkt, `dev`), Extras unter `[package.optional-dependencies]` (direkt, `prod`). `dev` hat, was nur über Entwicklungsgruppen erreichbar ist. Einträge mit anderer lokaler Quelle (`directory`, `path`) sind Workspace-Mitglieder und werden wie das Projekt behandelt, aber nicht als Paket abgeglichen.
- FR-DI-10 (`requirements.txt`): Gelesen werden nur Zeilen der Form `name==version` (Extras und Umgebungsmarker werden abgetrennt, Hash-Optionen ignoriert). Alle Pakete gelten als direkt und `prod`, ein Pfad ist nicht bekannt. Nicht gepinnte Zeilen, `-r`-Verweise und URLs werden gezählt und als Hinweis `not_evaluated` gemeldet.
- FR-DI-11: Kommt dasselbe Paket in derselben Version mehrfach vor (mehrere Lockfiles oder Pfade), wird es einmal abgeglichen; die Vorkommen bleiben je Lockfile erhalten.
- FR-DI-12: Liegen `uv.lock` und `requirements.txt` im selben Ordner, gilt nur `uv.lock`.

**5. Vulnerability Intelligence (FR-VI)**

- FR-VI-01: Abgefragt wird OSV mit Ökosystem, Name und Version je Paket in Stapeln. Die Stapelantwort liefert nur Kennungen; Details werden je Kennung einmal geladen und zwischengespeichert. Liefert eine Antwort ein Folgeseiten-Token, wird nachgeladen, bis keines mehr kommt. Die Stapelgröße ist 500. Geprüft am 12.12.2026: OSV nimmt 1000 Abfragen an, 1001 ergeben Fehler 400.
- FR-VI-02: Ob eine Version betroffen ist, entscheidet OSV durch die Abfrage mit Version. GitV rechnet das nicht selbst nach. Begründung: keine zweite, abweichende Wahrheit.
- FR-VI-03 (Zusammenführung): Zwei Meldungen gehören zur selben Gruppe, wenn eine die andere in `aliases` nennt oder beide einen gemeinsamen Alias haben; das gilt transitiv. Zurückgezogene Meldungen (`withdrawn` gesetzt) werden verworfen.
- FR-VI-04 (Anzeigename der Gruppe): bevorzugt die CVE-Kennung, sonst GHSA, sonst die alphabetisch kleinste Kennung. Alle Kennungen der Gruppe werden mit Link gezeigt.
- FR-VI-05 (Schweregrad): Zuerst CVSS-Basiswert aus dem Vektor in `severity` (Version 4 vor 3.x), umgerechnet in Critical (ab 9,0), High (ab 7,0), Medium (ab 4,0), Low (über 0). Ein Wert von 0,0 ergibt Unknown. Fehlt ein Vektor, gilt die Angabe der Quelle in `database_specific.severity` (MODERATE wird Medium). Fehlt beides: Unknown. Bei mehreren Meldungen einer Gruppe gilt der höchste Wert; die Herkunft wird angezeigt.
- FR-VI-06 (korrigierte Version): Aus den `affected`-Einträgen, die zu Ökosystem und Paket passen, werden alle `fixed`-Ereignisse gesammelt. Die korrigierte Version eines Fundes ist die kleinste `fixed`-Version, die größer als die installierte Version ist. Gibt es keine, ist `fix_available` falsch.
- FR-VI-07 (Fehler): Zeitüberschreitung 10 Sekunden je Anfrage, drei Versuche mit wachsender Wartezeit bei 429 und 5xx. Scheitert der Abgleich endgültig, endet der Scan mit `advisory_source_unavailable`; es wird nie ein Ergebnis "keine Funde" gespeichert, wenn die Quelle nicht geantwortet hat.
- FR-VI-08 (Identität des Fundes): Repository, Ökosystem, normalisierter Paketname, Anzeigename der Gruppe. Die Version gehört nicht dazu, damit der Fund ein Update überlebt, das ihn nicht behebt. Bekannte Grenze: Ändert OSV nachträglich die Aliasse, kann ein Fund neu entstehen; das wird im Scan-Vergleich als "umbenannt" erkannt, wenn sich die Kennungsmengen überschneiden.

**6. Priorisierung (FR-PR)**

- FR-PR-01 (Ausgangswert nach Schweregrad): Critical 1, High 2, Medium 3, Low 4, Unknown 3.
- FR-PR-02 (anheben): Ist das Paket eine direkte Abhängigkeit im Scope `prod` und gibt es eine korrigierte Version, wird der Wert um 1 verringert.
- FR-PR-03 (absenken): Ist das Paket nur im Scope `dev` vorhanden, wird der Wert um 1 erhöht.
- FR-PR-04: Der Wert wird auf 1 bis 4 begrenzt und als P1 bis P4 angezeigt.
- FR-PR-05 (Begründung): Jede angewandte Regel erzeugt eine Zeile, immer in derselben Reihenfolge: Schweregrad mit Herkunft, Art der Abhängigkeit, Scope, Verfügbarkeit der Korrektur. Der aktuelle Bearbeitungsstand wird als Zusatzzeile gezeigt, beeinflusst die Priorität aber nicht.
- FR-PR-06 (Reihenfolge in Listen): Priorität, dann CVSS-Wert absteigend, dann Paketname.
- FR-PR-07: Die Priorität wird bei jedem Scan neu berechnet; eine Änderung erscheint im Audit-Verlauf mit altem und neuem Wert.
- FR-PR-08 (empfohlene Frist, eigene Festlegung, keine Norm): P1 7 Tage, P2 30 Tage, P3 90 Tage, P4 beim nächsten regulären Update.

Beispiele:

| Schweregrad | Abhängigkeit | Scope | Korrektur | Rechnung | Priorität |
|---|---|---|---|---|---|
| High | direkt | prod | ja | 2 − 1 | P1 |
| Critical | indirekt | dev | ja | 1 + 1 | P2 |
| Medium | indirekt | prod | ja | 3 | P3 |
| Critical | direkt | prod | ja | 1 − 1, begrenzt | P1 |
| Low | direkt | dev | nein | 4 + 1, begrenzt | P4 |
| High | direkt | prod | nein | 2 | P2 |

Anzeige zum ersten Beispiel:

- Offizieller Schweregrad: High (CVSS 7,5, Quelle GHSA)
- Interne Priorität: P1
- Begründung: direkte Abhängigkeit; Produktionsabhängigkeit; korrigierte Version 4.17.21 verfügbar
- Stand: Behebung noch nicht begonnen

**7. Remediation Workflow (FR-RW)**

- FR-RW-01 (Zustände): Open, Triaged, Remediation Planned, Change Proposed, Validation Running, Fixed, Accepted Risk, False Positive.
- FR-RW-02 (erlaubte Übergänge):

| Von | Nach | Auslöser | Pflichtangabe |
|---|---|---|---|
| Open | Triaged | Nutzer | – |
| Open, Triaged | Remediation Planned | Nutzer wählt Maßnahme | Maßnahme |
| Open, Triaged, Remediation Planned | Accepted Risk | Nutzer | Begründung, Ablaufdatum (höchstens 180 Tage) |
| Open, Triaged | False Positive | Nutzer | Begründung |
| Remediation Planned | Change Proposed | Pull Request verknüpft (System oder Nutzer) | PR-Nummer |
| Change Proposed | Validation Running | System liest Checks zum PR-Commit | – |
| Validation Running | Fixed | System, Regel FR-CV-05 | Nachweise |
| Validation Running | Remediation Planned | System, Prüfung fehlgeschlagen | Grund aus FR-CV-04 |
| Change Proposed, Validation Running | Remediation Planned | System, PR ohne Merge geschlossen | – (Validation Running ergänzt mit OP-22, 24.12.2026) |
| jeder außer Fixed | Fixed | System, Fund im Scan des Standard-Branches verschwunden | Vermerk "nicht durch CI bestätigt" |
| Fixed, False Positive | Open | System, Fund taucht wieder auf | – |
| Accepted Risk | Open | System, Ablaufdatum erreicht oder Schweregrad gestiegen | – |

- Jeder nicht genannte Übergang wird abgelehnt (Fehler `invalid_transition`).
- FR-RW-03 (Update-Kandidat): Für ein Paket mit mehreren Funden ist der Kandidat die kleinste Version, die für alle Funde mit `fix_available` größer oder gleich der jeweiligen korrigierten Version ist. Liegt der Kandidat in einer höheren Hauptversion als die installierte, wird er als `major_update` markiert. Funde ohne Korrektur werden im Plan genannt, aber nicht gelöst.
- FR-RW-04 (Maßnahmen): `update_direct` (direkte Abhängigkeit anheben), `update_parent` (bei indirekter Abhängigkeit: Elternpaket aus dem Pfad nennen; im MVP nur Text), `no_fix_monitor` (keine Korrektur, beobachten), `manual` (freie Maßnahme).
- FR-RW-05 (Behebungsplan): enthält Paket, installierte Version, Kandidat, gelöste und ungelöste Funde, Maßnahme, Hinweis auf Hauptversionssprung, Abhängigkeitspfad, Befehl zum Nachvollziehen (zum Beispiel `npm install lodash@4.17.21`).
- FR-RW-06 (Entwürfe): Issue- und PR-Text werden aus festen Vorlagen erzeugt und enthalten Kennungen mit Links, Priorität mit Begründung, Plan und eine Prüfliste. Kein freier Text aus der Meldung wird ungefiltert als Markdown übernommen (Schutz vor eingeschleusten Links und Erwähnungen).
- FR-RW-07: Automatische Pull Requests gibt es nur für `update_direct`, nur ohne `major_update` (sonst ausdrückliche Bestätigung) und nur in Repositories mit installierter GitHub App, deren Installation zum angemeldeten Nutzer gehört.

**8. CI-Validierung und Verifikation (FR-CV)**

- FR-CV-01: GitV stößt im Ziel-Repository den Workflow `gitv-remediate.yml` mit Paket, Zielversion und Branchnamen `gitv/fix-{kurzkennung}` an. Der Workflow führt das Update mit dem Paketmanager aus und schiebt den Branch. GitV öffnet danach den Pull Request über die GitHub App, damit die normalen CI-Workflows starten (ein vom Workflow selbst mit dem Standard-Token geöffneter Pull Request startet keine weiteren Workflows).
- FR-CV-02: Zum Kopf-Commit des Pull Requests werden die Check-Ergebnisse gelesen. Abgefragt wird beim Öffnen der Seite und auf Knopfdruck, höchstens einmal je 30 Sekunden.
- FR-CV-03 (Bewertung): `passed`, wenn mindestens ein Check vorhanden ist, alle abgeschlossen sind und jeder mit `success`, `neutral` oder `skipped` endet. `failed`, sobald einer mit `failure`, `timed_out`, `cancelled` oder `action_required` endet. Sonst `pending`. Gibt es nach 10 Minuten keinen Check: `no_checks`, gilt als nicht bestanden.
- FR-CV-04: Bei `failed` oder `no_checks` geht der Fund zurück auf Remediation Planned; gespeichert werden Namen und Links der fehlgeschlagenen Checks. Ergänzt mit OP-22 (24.12.2026): ebenso, wenn ein Prüfscan des Branches oder des Standard-Branches den Fund weiter enthält (Grund `not_resolved`) oder nicht abgeschlossen wird (Grund `scan_failed`). Damit endet kein Versuch mehr mit einem Fund in Validation Running.
- FR-CV-05 (Fixed): Ein Fund wird Fixed, wenn alle drei Bedingungen gelten: Bewertung `passed` am Kopf-Commit; ein Scan dieses Commits enthält den Fund nicht mehr; der Pull Request ist gemergt und ein Scan des Standard-Branches bestätigt das. Vor dem Merge heißt der Zwischenstand in der Anzeige "verified on branch".
- FR-CV-06 (Vorher-Nachher): verglichen werden der Scan vor der Änderung und der Scan nach dem Merge: behobene, neue und unveränderte Funde, geänderte Pakete mit alter und neuer Version. Neue Funde durch das Update werden hervorgehoben und verhindern Fixed nicht, erscheinen aber im Bericht.
- FR-CV-07: "Fixed" bedeutet "vom Scan nicht mehr gemeldet und Pflichtprüfungen grün". Der Satz steht in Oberfläche und Bericht.

**9. Reporting und Audit (FR-RA)**

- FR-RA-01: Jeder Zustandswechsel, jede Prioritätsänderung, jeder Scan, jeder angestoßene Workflow und jeder geöffnete Pull Request erzeugt einen Audit-Eintrag mit Zeit (UTC), Akteur (Nutzer oder `system`), Art, altem und neuem Wert, Begründung und Verweisen (Scan, Commit, PR, Check).
- FR-RA-02: Audit-Einträge werden nur angehängt. Die Anwendung hat keinen Code zum Ändern oder Löschen; der Datenbanknutzer der Anwendung hat auf die Tabelle nur `INSERT` und `SELECT`.
- FR-RA-03: Jeder Eintrag enthält den SHA-256-Wert aus seinem Inhalt und dem Wert des Vorgängers. Der Bericht prüft die Kette und meldet eine Unterbrechung.
- FR-RA-04 (Scanbericht): Repository, Commit, Zeit, Lockfiles, Zahl der Pakete, Funde nach Priorität, Hinweise (nicht ausgewertete Zeilen, übersprungene Dateien), Version von GitV.
- FR-RA-05 (Behebungsbericht): Fund, Plan, Verlauf, Pull Request, Checks mit Ergebnis, Vorher-Nachher, Ergebnis der Kettenprüfung.
- FR-RA-06: Formate JSON (mit veröffentlichtem JSON-Schema) und Markdown. Gleiche Eingabe ergibt byte-gleiche Ausgabe (feste Sortierung, Zeiten in UTC).
