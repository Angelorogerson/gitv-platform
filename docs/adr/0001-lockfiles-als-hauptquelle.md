**ADR-0001: Lockfiles sind die Hauptquelle, SBOM ist Zusatz**

Status: angenommen, 12.12.2026

*Kontext*

GitV braucht je Paket Name, Version, Art der Abhängigkeit (direkt oder indirekt), Scope (prod oder dev) und den Pfad vom Projekt zum Paket. GitHub bietet eine SBOM im SPDX-Format an.

*Optionen*

- SBOM von GitHub als Hauptquelle.
- Lockfiles (`package-lock.json`, `uv.lock`, gepinnte `requirements.txt`) selbst lesen.

*Entscheidung*

Lockfiles sind die Hauptquelle. Die SBOM enthält Pakete, aber keine verlässlichen Abhängigkeitspfade und keine Unterscheidung von prod und dev. Das Einlesen von SBOMs liegt in Phase 9 (OP-8).

*Folgen*

- Je Ökosystem ein eigener Parser; im MVP npm und PyPI.
- Andere Lockfile-Formate sind nicht unterstützt und erscheinen als Hinweis im Scan.

*Wie überprüft*

Paketanzahl der Demo-Repos gleich `npm ls --all` und `uv tree` (Tor Phase 1).
