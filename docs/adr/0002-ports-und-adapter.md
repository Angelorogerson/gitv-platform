**ADR-0002: Ports und Adapter, Kern ohne Framework**

Status: angenommen, 12.12.2026

*Kontext*

Der fachliche Kern (Parser, Regeln, Zustände) soll test-first, ohne Netz und ohne Datenbank testbar sein. Er ist zugleich die Eigenleistung, die im Gespräch erklärt werden muss.

*Optionen*

- Schichten nach Framework-Konvention (Router greifen direkt auf Datenbank und HTTP zu).
- Ports und Adapter: `domain` ohne Framework, Außenkontakte hinter Schnittstellen in `ports`, Umsetzungen und Attrappen in `adapters`.

*Entscheidung*

Ports und Adapter. `backend/src/gitv/domain` nutzt nur die Standardbibliothek und Versionsbibliotheken; keine Abhängigkeit zu FastAPI, SQLAlchemy oder httpx.

*Folgen*

- Etwas mehr Struktur am Anfang.
- Jeder Adapter bekommt eine Attrappe für Tests (`adapters/fakes`).

*Wie überprüft*

Code-Prüfung in jedem Pull Request; Tests des Kerns laufen ohne Netz und Datenbank.
