**ADR-0003: Ein Ursprung, ein Image**

Status: angenommen, 12.12.2026

*Kontext*

GitV hat eine API und eine Oberfläche und läuft auf kostenlosen Diensten, die sich ändern können (R-05).

*Optionen*

- Frontend und API getrennt hosten (zwei Ursprünge).
- Ein Docker-Image, das die API und das gebaute Frontend unter einer Adresse ausliefert.

*Entscheidung*

Ein Ursprung, ein Image. Konfiguration nur über Umgebungsvariablen (Präfix `GITV_`), Zustand nur in PostgreSQL.

*Folgen*

- Kein CORS, keine Fremd-Cookies bei der Anmeldung.
- Umzug zu einem anderen Hoster in wenigen Stunden möglich (Ausweichplan).
- In Phase 0 enthält das Image nur das Backend mit `/health`; das Frontend kommt in AP-4.6 dazu.

*Wie überprüft*

`docker build` und `/health` im Container; Smoke-Test nach jedem Deploy (ab AP-7.4).
