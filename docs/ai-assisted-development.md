**KI-gestützte Entwicklung**

Seit dem 12.12.2026 setzt Claude (Anthropic) auf Wunsch des Projektinhabers alle Arbeitspakete um, auch den fachlichen Kern.

*Was der Projektinhaber verantwortet*

- Fachregeln, Umfang und Abnahmekriterien in der Planungsdokumentation (Regeln FR-xx in `docs/rules.md`).
- Entscheidungen bei offenen Punkten und die Abnahme jedes Pakets.
- Das Verständnis des Kerns, belegt durch die Erklärnotizen in `docs/notes/` und deren Selbstprüfung.

*Was Claude macht*

- Tests zuerst, mit Regelkennung im Testnamen, danach den Code.
- Je Kernpaket eine Erklärnotiz: Was, Warum, Fallen, wie getestet.
- Abweichungen vom Plan werden in `PROGRESS.md` vermerkt.

*Regeln*

- Keine Geheimnisse im Repository; Testdaten nur aus öffentlichen Quellen mit Herkunftsangabe (`backend/tests/fixtures/README.md`).
- Jede Änderung läuft durch dieselbe CI wie handgeschriebener Code.

*Wie geprüft wird*

- Jede Regel aus `docs/rules.md` hat Tests mit ihrer Kennung im Namen; ein Paket gilt erst als fertig, wenn seine Abnahmekriterien aus der Planung als Test laufen.
- Ergebnisse werden gegen einen unabhängigen Maßstab gehalten: OSV-Scanner auf den Demo-Repos, ohne Abweichung (`docs/comparison-osv-scanner.md`).
- Vor jedem Commit laufen ruff, Formatierung und mypy (strict); in CI zusätzlich alle Tests, Schemathesis gegen die OpenAPI-Beschreibung, gitleaks über die ganze Historie und zwei End-to-End-Tests.
- Was nur im Browser sichtbar ist, wird im Browser geprüft (Anmeldung, Statuswechsel, Behebungsablauf, Projektseite).
- Nach außen wirkende Schritte (Pushen, Mergen, Konten, Secrets, Veröffentlichen) macht der Agent nur nach ausdrücklicher Zustimmung.

*Wo der Agent falsch lag (Beispiele)*

| Datum | Vorschlag des Agenten | Woran es aufgefallen ist | Was jetzt davor schützt |
|---|---|---|---|
| 17.12.2026 | Scans nach dem Merge mit einem neuen Auslöser `remediation` speichern | Die Datenbank lehnte den Wert ab: `ck_scans_trigger` kennt nur `manual` und `verification` (Datenmodell 10) | Constraint in der Datenbank; der Dienst nutzt `manual` und verwendet vorhandene Scans wieder |
| 17.12.2026 | CSS-Klassen `steps` für die Schritte der Behebung | Im Browser waren die Schritte doppelt nummeriert, weil die Klasse schon belegt war | Vor neuen Klassen wird nach vorhandenen gesucht; Präfix `fix-` |
| 17.12.2026 | Commit-SHA für `actions/download-artifact` aus dem Gedächtnis eingesetzt | Beim Gegenlesen: der Wert war nicht nachgeschlagen | SHAs werden nur über die GitHub-API ermittelt; ein Test prüft, dass jede Aktion per SHA gepinnt ist |
| 17.12.2026 | Projektseite: Priorität "aus Erreichbarkeit des Pfads" | Abgleich mit den Regeln: GitV macht keine Erreichbarkeitsanalyse | Texte nach außen werden gegen `docs/rules.md` geprüft; die Grenze steht ausdrücklich im README |
| 17.12.2026 | Tests mit `bash` unter Windows | Der Test hing, weil `bash` das Linux-Subsystem startete | Test nutzt Git Bash oder wird übersprungen, mit Zeitlimit |
| Phase 0 | Neon-Passwort in einer Ausgabe angezeigt | Sofort bemerkt; Passwort zurückgesetzt | Werte aus `.env.local` werden nur in Variablen gelesen, nie ausgegeben; gitleaks in CI |

*Was das für Bewerbungen heißt*

In Lebenslauf und Gespräch steht offen "mit KI-Unterstützung umgesetzt". Belegbar sind die Spezifikation (Regeln, Abnahmekriterien, Entscheidungen), die Prüfung (Tests, Vergleich, Sicherheitsprüfung) und das Verständnis (Erklärnotizen mit Selbstprüfungsfragen).
