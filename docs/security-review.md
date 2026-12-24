**GitV – Prüfung der Live-Instanz (AP-7.7, SEC-19)**

Stand 24.12.2026. Prüfung von außen mit `curl` (17.12.2026 gegen 0.5.0, 22.12.2026 gegen 0.9.0), Mozilla HTTP Observatory (22.12.2026) und passivem ZAP-Lauf (24.12.2026), nur lesende Aufrufe.

**1. Geprüfte Instanz**

- https://gitv-platform.onrender.com, Version 0.5.0 (17.12.2026) und Version 0.9.0 (22.12.2026, `/health` meldet `0.9.0`).
- Kaltstart: 28,8 s bis zur ersten Antwort auf `/health` (17.12.2026).

**2. Ergebnisse**

| Prüfung | Erwartet | Ergebnis | Bewertung |
|---|---|---|---|
| HTTPS mit HSTS | `max-age=31536000; includeSubDomains` | vorhanden | erfüllt |
| Content-Security-Policy | nur eigene Quellen, kein `unsafe-inline`, `frame-ancestors 'none'` | vorhanden, wie erwartet | erfüllt |
| `X-Content-Type-Options`, `Referrer-Policy`, `X-Frame-Options`, `Permissions-Policy`, `Cross-Origin-Opener-Policy` | gesetzt | alle gesetzt | erfüllt |
| Interaktive API-Doku in Produktion | nicht erreichbar | `/api/v1/docs` 404 | erfüllt |
| Fehlerantworten | Problem Details ohne interne Angaben | 404 und 422 ohne Stacktrace; 422 nennt nur Ort und Art des Fehlers | erfüllt |
| Unbekannter Pfad wie `/.env` | keine Datei | liefert die Startseite der Oberfläche (SPA), keine Datei | erfüllt; ein Scanner meldet das eventuell als Hinweis |
| Kopfzeile `x-render-origin-server: uvicorn` | – | von Render gesetzt | gering; nicht abstellbar, verrät nur den Server-Typ; akzeptiert |
| `Server: cloudflare` | – | vom Proxy von Render | keine Wirkung |
| OpenAPI-Beschreibung | `/api/v1/openapi.json` öffentlich (Vorgabe in `docs/api.md`), keine interaktive Doku | 200, `/api/v1/docs` 404 | erfüllt; das Schema steht ohnehin im öffentlichen Repository |
| Ungültige Repository-Adresse wie `file:///etc/passwd` | 422 ohne Abruf | 422 `invalid_repository_url` | erfüllt |
| Mozilla HTTP Observatory (22.12.2026, Algorithmus 6) | mindestens Note B (SEC-19) | **A+**, 125 Punkte, 12 von 12 Tests bestanden | erfüllt |
| ZAP Baseline 2.17.1, passiv, 1 Minute Spider (24.12.2026) | keine Funde hoher Schwere | **0 FAIL, 2 WARN, 60 PASS**, 10 URLs; beide Warnungen nur informativ (siehe unten) | erfüllt |

Bewertung der ZAP-Warnungen:

- *10015 Re-examine Cache-control Directives* (informativ, gering) auf `/`, `/robots.txt`, `/sitemap.xml`: Die Seiten der Oberfläche kommen mit `Cache-Control: no-cache` und ETag. Das ist Absicht, damit nach einem Deploy sofort die neuen Dateinamen der Assets geladen werden; die Seiten enthalten keine Geheimnisse. Assets unter `/assets/` tragen Hash-Namen und `max-age=31536000, immutable`. Akzeptiert.
- *10109 Modern Web Application* (informativ): Hinweis, dass für eine Single-Page-App der AJAX-Spider mehr Seiten fände. Kein Sicherheitsfund; die API-Endpunkte sind über die Tests und Schemathesis abgedeckt. Akzeptiert.
- Nebenbefund ohne Wirkung: Eine 404-Antwort unter `/assets/` trägt ebenfalls `immutable`. Asset-Namen entstehen nur mit dem Build im selben Container, daher kann kein Browser eine gültige Datei vorher als 404 zwischenspeichern.

Aufruf: `docker run --rm -v <ordner>:/zap/wrk ghcr.io/zaproxy/zaproxy:stable zap-baseline.py -t https://gitv-platform.onrender.com -m 1 -J zap.json -r zap.html -I -z "-silent"`. Ohne `-silent` blieb ZAP beim Aktualisieren der Add-ons mehr als 15 Minuten hängen.

Wiederholung 22.12.2026 gegen 0.9.0: alle Zeilen oben mit demselben Ergebnis; die Kopfzeilen sind unverändert vorhanden.

Seit 0.9.0 live (vorher nur im Code): JSON-Logs ohne Query und mit gekürzter Adresse, `Retry-After` an der Tagesgrenze, TLS-Pflicht der Datenbankverbindung, Löschen der Limit-Zähler nach 48 Stunden, Fehlerseite der Oberfläche.

**3. Noch durchzuführen**

1. Erledigt 22.12.2026: dieselben Aufrufe gegen 0.9.0 wiederholt (Abschnitt 2).
2. Erledigt 22.12.2026 für `gitv-platform.onrender.com` (A+). Offen: dieselbe Prüfung für die Projektseite, sobald sie bei Cloudflare liegt (AP-7.5).
3. Erledigt 24.12.2026 (Abschnitt 2), ursprünglicher Plan: Passiver ZAP-Lauf (Baseline) gegen die Live-Instanz, zum Beispiel `docker run --rm -t ghcr.io/zaproxy/zaproxy:stable zap-baseline.py -t https://gitv-platform.onrender.com` (lädt das ZAP-Image, etwa 1,5 GB). Funde hoher Schwere beheben, die übrigen hier begründen.
4. Schlüsselrotation einmal durchführen und in `docs/operations.md` Abschnitt 6 protokollieren.

**4. Checkliste vor der öffentlichen Demo**

- Alle Variablen aus `docs/operations.md` Abschnitt 2 gesetzt, insbesondere `GITV_DATABASE_ROLE=gitv_app`.
- Keine Attrappen-Variablen (`GITV_FAKE_*`) bei Render; die App verweigert sonst den Start.
- Nächtlicher Lauf drei Tage in Folge grün.
- Impressum und Datenschutz ausgefüllt.
- App nur auf dem eigenen Konto installierbar, Rechte wie ADR-0013.
