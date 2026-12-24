**GitV – Bedrohungsmodell (AP-6.7)**

Stand 22.12.2026, Fassung 1.0 (Entwurf 17.12.2026 für Phase 6, ergänzt um Auslieferung und Betrieb aus Phase 7). Grundlage: 12 Sicherheit und Datenschutz, ADR-0011 bis ADR-0014. Methode: Schutzgüter und Vertrauensgrenzen festlegen, je Grenze Bedrohungen nach STRIDE, dann Maßnahmen und Restrisiken.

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
- Build und Auslieferung (GitHub Actions, GHCR, Render).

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
| T-10 | GitV zu GitHub | Elevation | App hat mehr Rechte als nötig | Rechte je Aufruf, Contents nur lesen (ADR-0013) | umgesetzt; Probe AP-6.2 am 22.12.2026 mit echter App ohne fehlendes Recht |
| T-11 | GitV zu GitHub | Information Disclosure | Diebstahl des App-Schlüssels | Nur in Umgebungsvariablen des Hosters, nie im Repository (SEC-05, SEC-11); Rotation beschrieben (SEC-19) | teilweise; Rotation in Phase 7 |
| T-12 | GitV zu GitHub | Repudiation | Unklar, wer ein Update gestartet hat | Audit-Eintrag mit Login, Branch und Schritten in der Hash-Kette | umgesetzt |
| T-13 | Ziel-Repository | Tampering | Jemand schiebt nach dem Öffnen weitere Commits in den PR, die CI ist dann für den alten Stand grün | Kopf-Commit wird bei jedem Lesen verglichen; bei Änderung beginnt die Prüfung neu | umgesetzt |
| T-14 | Ziel-Repository | Spoofing | Gefälschte Checks lassen die Prüfung bestehen | Fixed verlangt zusätzlich Scan des Branches und des Standard-Branches (FR-CV-05) | umgesetzt; Restrisiko: Checks mit Schreibrecht fälschbar |
| T-15 | Browser | Denial of Service | Viele Aktualisierungen verbrauchen das Kontingent | Höchstens alle 30 Sekunden je Behebung, atomar (FR-CV-02) | umgesetzt |
| T-16 | Browser | Denial of Service | Viele Scans | Limits je IP und Tag, Warteschlange (SEC-03) | umgesetzt in Phase 4 |
| T-17 | OSV | Tampering | Meldungstext enthält Links oder Erwähnungen für den PR | PR-Text aus Vorlagen, Fremdtext als Code (SEC-08) | umgesetzt in Phase 5 |
| T-18 | Datenbank | Tampering | Änderung des Verlaufs | Rolle `gitv_app` nur `INSERT` und `SELECT` auf `audit_events`, Hash-Kette (SEC-09) | umgesetzt |
| T-19 | Datenbank | Information Disclosure | Auslesen von Sitzungen | Nur Hash der Sitzungskennung | umgesetzt |
| T-20 | Datenbank | Information Disclosure | Mitlesen der Verbindung zur Datenbank | TLS-Pflicht außerhalb lokaler Hosts, schwächere `sslmode` werden abgelehnt (AP-7.3) | umgesetzt, Unit-Tests |
| T-21 | Datenbank | Elevation | App läuft mit Eigentümerrechten, weil `SET ROLE` scheitert oder fehlt | `GITV_DATABASE_ROLE=gitv_app`; Migration 0006 gibt dem Eigentümer das Recht `SET` auf PostgreSQL 16 und neuer | umgesetzt, Integrationstest mit Eigentümer ohne Superuser wie bei Neon; live geprüft 22.12.2026 |
| T-22 | Auslieferung | Tampering | Manipuliertes Basis-Image oder Paket im Build | Basis-Images per Digest, Aktionen per SHA, `uv.lock` und `package-lock.json`; Trivy stoppt bei kritischen Funden; SBOM am Release | umgesetzt, Test `test_base_images_pinned_by_digest` |
| T-23 | Auslieferung | Elevation | Ungeprüfter Stand wird ausgeliefert | Deploy nur auf Tag, Umgebung `production` mit Freigabe durch den Eigentümer, Render baut genau den Commit des Tags, danach Smoke-Test | umgesetzt; erster Lauf v0.9.0 am 22.12.2026 |
| T-24 | Auslieferung | Information Disclosure | Deploy Hook oder Migrationsadresse werden bekannt | Nur als Secrets der Umgebung `production`, Jobs mit `permissions` je Job, Deploy Hook nie im Log | umgesetzt; Restrisiko: wer den Hook kennt, kann einen Neubau auslösen, aber keinen fremden Code |
| T-25 | Auslieferung | Denial of Service | Rückrollen auf eine Version, die mit dem neueren Schema nicht startet | Automatisches Rückrollen nur, wenn das Release keine Migration hinzufügt (ADR-0014) | umgesetzt, Regeltest |

**5. Restrisiken**

- Ein bösartiges Paket in der Zielversion: GitV prüft nur bekannte Meldungen. Der Pull Request macht die Änderung sichtbar; die Entscheidung bleibt beim Eigentümer.
- Wer Schreibrecht im Ziel-Repository hat, kann Checks und Branch beeinflussen. GitV vertraut dem Repository so weit wie dessen eigene CI.
- Validation Running ohne Ausweg (B-19): kein Sicherheitsproblem, aber ein Fund kann hängen bleiben, bis OP-22 entschieden ist.
- Die Attrappen (`GITV_FAKE_LOGIN`) melden jeden an; in Produktion verweigert die App den Start damit.
- Render setzt `x-render-origin-server: uvicorn`; verrät nur den Server-Typ und ist nicht abstellbar (`docs/security-review.md`).

**6. Offene Prüfungen**

- Erledigt 22.12.2026: Probe mit echter App und gekürzten Rechten (AP-6.2).
- Erledigt 22.12.2026: Kopfzeilen gegen 0.9.0 und Mozilla Observatory, Note A+ (`docs/security-review.md`).
- Offen: Rotation des App-Schlüssels einmal durchführen (SEC-19, AP-7.6; T-11 danach umgesetzt).
- Erledigt 24.12.2026: passiver ZAP-Lauf, 0 FAIL, zwei informative Warnungen (`docs/security-review.md`).
- Offen: nächtlicher Lauf `self-scan.yml`; er wird übersprungen, bis die Repository-Variable `PUBLIC_URL` gesetzt ist.
