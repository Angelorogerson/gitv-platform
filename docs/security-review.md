**GitV – Prüfung der Live-Instanz (AP-7.7, SEC-19)**

Stand 17.12.2026. Erste Prüfung von außen mit `curl`, nur lesende Aufrufe. Ausstehend: Mozilla Observatory und passiver ZAP-Lauf (Abschnitt 3); beides vor der öffentlichen Demo.

**1. Geprüfte Instanz**

- https://gitv-platform.onrender.com, Version 0.5.0 (Stand `main` vor den Phasen 5 bis 7).
- Kaltstart: 28,8 s bis zur ersten Antwort auf `/health`.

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

Neue Prüfungen im Code seit dieser Version (wirken nach dem nächsten Deploy): JSON-Logs ohne Query und mit gekürzter Adresse, `Retry-After` an der Tagesgrenze, TLS-Pflicht der Datenbankverbindung, Löschen der Limit-Zähler nach 48 Stunden, Fehlerseite der Oberfläche.

**3. Noch durchzuführen**

1. Nach dem Deploy von v0.9.0 dieselben Aufrufe wiederholen und die Tabelle ergänzen.
2. Mozilla Observatory für `gitv-platform.onrender.com` und die Projektseite; Ziel mindestens Note B (SEC-19). Erwartung nach den Kopfzeilen oben: A oder besser.
3. Passiver ZAP-Lauf (Baseline) gegen die Live-Instanz, zum Beispiel `docker run --rm -t ghcr.io/zaproxy/zaproxy:stable zap-baseline.py -t https://gitv-platform.onrender.com` (lädt das ZAP-Image, etwa 1,5 GB). Funde hoher Schwere beheben, die übrigen hier begründen.
4. Schlüsselrotation einmal durchführen und in `docs/operations.md` Abschnitt 6 protokollieren.

**4. Checkliste vor der öffentlichen Demo**

- Alle Variablen aus `docs/operations.md` Abschnitt 2 gesetzt, insbesondere `GITV_DATABASE_ROLE=gitv_app`.
- Keine Attrappen-Variablen (`GITV_FAKE_*`) bei Render; die App verweigert sonst den Start.
- Nächtlicher Lauf drei Tage in Folge grün.
- Impressum und Datenschutz ausgefüllt.
- App nur auf dem eigenen Konto installierbar, Rechte wie ADR-0013.
