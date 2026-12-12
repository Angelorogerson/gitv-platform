**GitV – 11 API-Spezifikation**

Stand: 12.12.2026. Version 1.1 (Stufe A nach AP-4.1 nachgetragen, OP-13 für Stufe A erledigt). Herausgelöst aus dem früheren Abschnitt 9 des Architekturdokuments (03) und je Endpunkt um das ergänzt, was sich aus 02, 03 und 05 ableiten lässt. Die genauen Feldnamen der Antworten sind im Paket nicht festgelegt; sie entstehen in AP-4.1 als OpenAPI-Beschreibung. Hier steht deshalb der fachliche Inhalt, nicht ein erfundenes Schema. Ab AP-4.1 ist `openapi.json` die verbindliche Quelle für Feldnamen; dieses Dokument wird danach nachgetragen (OP-13).

**1. Grundregeln**

| Thema | Regel | Quelle |
|---|---|---|
| Präfix | `/api/v1` | 03 |
| Ursprung | API und Oberfläche unter einer Adresse; kein CORS | ADR-0003 |
| Fehlerformat | Problem Details nach RFC 9457 mit eigenem Feld `code` | 03 |
| Listen | seitenweise mit `limit` (höchstens 100) und `cursor` | 03 |
| Zeiten | UTC nach ISO 8601 | 03 |
| Beschreibung | OpenAPI unter `/api/v1/openapi.json`; in Produktion keine interaktive Dokumentation mit Testfunktion | 03, 12 |
| Anmeldung | Sitzungs-Cookie nach Anmeldung über GitHub | ADR-0011 |
| Schreibende Aufrufe | nur mit Sitzungs-Cookie und CSRF-Kopfzeile | 03 |
| Berechtigung | Schreibende Aufrufe nur für Repositories, deren App-Installation dem Nutzer gehört; geprüft bei GitHub, nicht aus der Eingabe | 12 |
| Limits | 5 Scans je Stunde und IP; 200 Scans je Tag gesamt; Warteschlange höchstens 20; Aktualisieren einer Behebung höchstens alle 30 Sekunden | 12, FR-CV-02 |

**2. Endpunkte der Stufe A (ohne Anmeldung)**

| Methode und Pfad | Zweck | Eingabe | Antwortinhalt | Fehler |
|---|---|---|---|---|
| `POST /scans` | Scan für eine Repository-Adresse anlegen | Adresse des Repositorys | 202 mit Scan und Kopfzeile `Location`; bei bereits untersuchtem Commit 200 mit dem vorhandenen Scan | 422 `invalid_repository_url`, `validation_error`; 404 `not_found_or_private`; 429 `rate_limit_exceeded` (mit `Retry-After`), `daily_limit_exceeded`; 503 `queue_full`, `rate_limited` (mit `reset_at`), `repository_host_unavailable` |
| `GET /scans/{id}` | Status und Zusammenfassung | – | Status, Repository, Commit-SHA, Zeiten, Hinweise, Zahl der Pakete, Funde nach Priorität | 404 |
| `GET /scans/{id}/findings` | Funde eines Scans | `priority` (mehrfach), `severity` (mehrfach), `scope`, `direct`, `state` (mehrfach), `sort` (`priority` oder `package`), `limit`, `cursor` | `items` mit den Angaben aus Z2 (je Fund das dringendste Vorkommen), `next_cursor`; sortiert nach FR-PR-06 | 404; 422 `validation_error`, `invalid_cursor` |
| `GET /scans/{id}/components` | Pakete des Scans | `limit`, `cursor` | Pakete mit Ökosystem, Name, Version, Package-URL, Lockfile, direkt, Scope, Pfad | 404 |
| `GET /scans/{id}/report?format=json\|md` | Scanbericht | Format | Bericht nach FR-RA-04 | 404; 409 `scan_not_finished` |
| `GET /repositories/{owner}/{repo}` | Übersicht eines Repositorys | – | Letzte Scans, offene Funde | 404 |
| `GET /repositories/{owner}/{repo}/compare?base=&head=` | Vergleich zweier Scans | zwei Scan-Kennungen | `fixed`, `new`, `unchanged`, `renamed`, `changed_packages` (FR-CV-06) | 404 (auch wenn ein Scan zu einem anderen Repository gehört); 422 `scan_not_comparable`, `validation_error` |
| `GET /findings/{id}` | Ein Fund | – | Paket, Kennungen mit Links zu OSV, Schweregrad mit Herkunft, Priorität mit Frist, Zustand, Vorkommen im letzten Scan (Version, Pfad, korrigierte Version, Begründung), Verlauf; der Plan folgt in AP-5.4 | 404 |
| `GET /findings/{id}/drafts` | Issue- und PR-Entwurf | – | Texte nach FR-RW-06; umgesetzt mit AP-5.3 (B-17) | 404 |
| `GET /health`, `GET /ready` | Betrieb | – | Lebendigkeit; Bereitschaft einschließlich Datenbank (beide auch unter `/api/v1/`) | 503 `database_unavailable` |

- Alle Kennungen in Pfaden sind ganze Zahlen von 1 bis 2^63-1, Namen höchstens 100 Zeichen; sonst 422 `validation_error`.
- Abweichung vom Ablauf in 03 Abschnitt 4: `POST /scans` liest Standard-Branch und Kopf-Commit sofort bei GitHub. Nur so kann ein fehlendes Repository direkt als 404 gemeldet und ein untersuchter Commit wiederverwendet werden (FR-RC-06). Der Arbeiter liest danach nur Dateibaum und Lockfiles.

**3. Endpunkte der Stufe B**

| Methode und Pfad | Zweck | Anmeldung | Eingabe | Antwortinhalt | Fehler |
|---|---|---|---|---|---|
| `GET /auth/login` | Anmeldung bei GitHub beginnen | – | – | Weiterleitung mit `state` | – |
| `GET /auth/callback` | Rückruf von GitHub | – | Code, `state` | Sitzung, Weiterleitung | 400 bei falschem `state` |
| `POST /auth/logout` | Abmelden | ja | – | Sitzung beendet | 401 |
| `GET /me` | Angemeldeter Nutzer | ja | – | Login | 401 |
| `POST /findings/{id}/transitions` (AP-5.6) | Zustand ändern | ja, eigene Installation | Zielzustand und Pflichtangaben nach FR-RW-02 (Maßnahme, Begründung, Ablaufdatum, PR-Nummer) | neuer Zustand, erlaubte nächste Zustände | 401, 403, 409 `invalid_transition`, 422 |
| `POST /findings/{id}/remediations` (AP-6.6) | Update anstoßen | ja, mit App | Bestätigung bei Hauptversionssprung | Behebung mit Branch und Stand | 401, 403, 409, 422 `major_update_needs_confirmation` |
| `POST /remediations/{id}/refresh` (AP-6.6) | Workflow-Lauf, Pull Request und Checks neu lesen, gegebenenfalls scannen | ja | – | Stand der Behebung, Bewertung, Checks mit Ergebnis und Link | 401, 403, 429 |
| `GET /remediations/{id}/report?format=json\|md` | Behebungsbericht | nein | Format | Bericht nach FR-RA-05 | 404 |

Die erlaubten nächsten Zustände liefert die API; die Oberfläche berechnet sie nicht selbst. (05 AP-5.6)

**4. Katalog der fachlichen Codes**

| Code | Art | Bedeutung | Quelle |
|---|---|---|---|
| `invalid_repository_url` | Fehler, 422 | Adresse entspricht nicht dem Muster | FR-RC-01 |
| `validation_error` | Fehler, 422 | Eingabe passt nicht zur OpenAPI-Beschreibung; Feld `errors` nennt die Stellen | AP-4.1 |
| `invalid_cursor` | Fehler, 422 | `cursor` nicht lesbar | AP-4.1 |
| `not_found` | Fehler, 404 | Scan, Fund, Repository oder Pfad unbekannt | AP-4.1 |
| `rate_limit_exceeded` | Fehler, 429 | Mehr als 5 Scans in dieser Stunde von dieser Adresse | 12 |
| `daily_limit_exceeded` | Fehler, 429 | 200 Scans an diesem Tag erreicht | 12 |
| `queue_full` | Fehler, 503 | Warteschlange hat 20 Einträge | 12 |
| `scan_not_finished` | Fehler, 409 | Bericht angefordert, Scan läuft noch | 11 |
| `scan_not_comparable` | Fehler, 422 | Vergleich mit einem Scan, der nicht `completed` ist | FR-CV-06 |
| `database_unavailable` | Fehler, 503 | Bereitschaftsprüfung erreicht die Datenbank nicht | 03 |
| `internal_error` | Fehler, 500, und Scan-Ergebnis | Unerwarteter Fehler; im Scan nach drei Versuchen | ADR-0008 |
| `invalid_transition` | Fehler, 409 | Zustandsübergang nicht erlaubt | FR-RW-02 |
| `major_update_needs_confirmation` | Fehler, 422 | Hauptversionssprung ohne Bestätigung | FR-RW-07 |
| `no_supported_manifests` | Scan-Ergebnis | Kein unterstütztes Lockfile gefunden | FR-RC-05 |
| `not_found_or_private` | Scan-Ergebnis | Repository nicht vorhanden oder privat | FR-RC-06 |
| `rate_limited` | Scan-Ergebnis, bei `POST /scans` Fehler 503 | GitHub-Kontingent erschöpft, mit Uhrzeit der Rücksetzung | FR-RC-07 |
| `repository_host_unavailable` | Scan-Ergebnis, bei `POST /scans` Fehler 503 | GitHub nicht erreichbar | FR-RC-07 |
| `advisory_source_unavailable` | Scan-Ergebnis | OSV nach drei Versuchen nicht erreichbar | FR-VI-07 |
| `archived` | Hinweis im Scan | Repository ist archiviert | FR-RC-06 |
| `unsupported_lockfile_version` | Hinweis im Scan | `package-lock.json` Version 1 | FR-DI-05 |
| `not_evaluated` | Hinweis im Scan | Nicht gepinnte Zeilen, Verweise, URLs in `requirements.txt` | FR-DI-10 |
| `unparsable` | Markierung am Paket | Version nicht lesbar, nicht abgeglichen | FR-DI-03 |
| `major_update` | Markierung am Kandidaten | Kandidat in höherer Hauptversion | FR-RW-03 |

**5. Befunde der Prüfung zu diesem Dokument**

- B-06: Für 404 und 429 der Stufe A seit 12.12.2026 festgelegt (Abschnitt 4). Offen bleiben 401, 403 und die 409-Fälle der Behebung (zum Beispiel Branch oder Pull Request existiert bereits, 04 Phase 6 Tests); sie werden in AP-5.5 und AP-6.6 nachgetragen. (OP-13)
- B-07: Erledigt für Stufe A am 12.12.2026: verbindlich ist `frontend/src/api/openapi.json` im Repository `gitv-platform`, aus dem Code erzeugt. (OP-13)
- B-17: `GET /findings/{id}/drafts` steht in Stufe A, die Vorlagen entstehen aber erst in AP-5.3 (Phase 5). Der Endpunkt kommt deshalb mit AP-5.3; Stufe A ohne Entwürfe ist im Phasenplan so vorgesehen (04 Phase 5). Neu am 12.12.2026.
- B-14: Die schreibenden Endpunkte der Stufe B waren keinem Arbeitspaket zugeordnet; seit 11.12.2026 stehen sie in AP-5.6 und AP-6.6. (OP-10)
- B-08: Der Adapter erhält in AP-6.4 `list_installation_repos(user)`; ein Endpunkt, der dem Nutzer seine Repositories mit Installation zeigt, ist nicht vorgesehen. Ob er gebraucht wird, ist nicht festgelegt. (OP-13)
