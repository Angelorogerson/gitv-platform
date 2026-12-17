**ADR-0011: Anmeldung über die GitHub App, Sitzungen auf dem Server**

Status: angenommen, 17.12.2026 (umgesetzt ohne echte App; Prüfung mit der App steht aus, Schritt 31)

*Kontext*

Schreibende Funktionen (Zustand ändern, Update anstoßen) brauchen einen angemeldeten Nutzer und den Nachweis, dass das Repository ihm gehört (FA-38, SEC-04). Ein eigenes Konto mit Passwort ist nicht vorgesehen (US-06). GitV hat einen Ursprung für Oberfläche und API (ADR-0003).

*Entscheidung*

- Anmeldung über die Nutzer-Autorisierung der GitHub App (OAuth Web Flow) mit Client-ID und Client-Secret der App. Dafür ruft GitV neben `api.github.com` auch `github.com` auf (Autorisierungsseite, Tausch des Codes). SEC-01 ist dafür erweitert (12, B-18).
- Das Nutzer-Token liest einmal `/user` und wird verworfen (SEC-05). Ob ein Repository dem Nutzer gehört, fragt GitV mit dem App-JWT über `GET /repos/{owner}/{repo}/installation` und vergleicht die Konto-Kennung, nicht den Login und nicht die Eingabe.
- Sitzung auf dem Server: Cookie `gitv_session` mit 32 Zufallsbytes, in der Tabelle nur als SHA-256; 8 Stunden ohne Verlängerung; `HttpOnly`, `Secure`, `SameSite=Lax`.
- `state` als Zufallswert in einem kurzlebigen Cookie (10 Minuten, Pfad `/api/v1/auth`), beim Rückruf in konstanter Zeit verglichen. Rücksprung nur auf lokale Pfade.
- CSRF: Synchronizer-Token je Sitzung, im Kopf `X-CSRF-Token` bei jedem schreibenden Aufruf.
- Zusätzlich zu `GET /me` (401 ohne Sitzung) gibt es `GET /auth/session`, das immer 200 liefert. Die Oberfläche fragt dort, damit Besucher keinen Fehler in der Browserkonsole erzeugen (Tor Phase 4).
- Für Entwicklung und E2E: `GITV_FAKE_LOGIN` und `GITV_FAKE_INSTALLED_OWNERS`; in Produktion verweigert.

*Folgen*

- Ohne App-Daten startet GitV wie bisher; Anmeldung und Zustandswechsel melden `login_unavailable` beziehungsweise `installation_unavailable`, die Oberfläche blendet die Anmeldung aus.
- Jede schreibende Anfrage kostet eine Anfrage bei GitHub für die Eigentumsprüfung. Bei wenigen Nutzern unkritisch; ein Zwischenspeicher wäre möglich, würde aber eine entzogene Installation verzögert bemerken.

*Wie überprüft*

`tests/api/test_auth_api.py` (AK-06.1 bis AK-06.5, Cookie-Merkmale, Hash in der Tabelle, Ablauf), `tests/api/test_transitions_api.py` (AK-07.6), `tests/integration/test_github_app.py` (JWT, Code-Tausch, Token-Zwischenspeicher, gebaute Antworten nach der GitHub-Dokumentation). Mit der echten App neu aufzeichnen.
