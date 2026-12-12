**Fortschritt**

Je Arbeitspaket: erledigt am, gemessene Zahlen, Abweichungen vom Plan.

**Phase 0 – Fundament und erste Online-Stellung (Plan: 12 h)**

| AP | Stand | Notiz |
|---|---|---|
| AP-0.1 | lokal erledigt | Repository, Lizenz, README, `docs/`; offen: GitHub-Repository, Branch-Schutz, Milestones und Issues (`scripts/create-github-issues.ps1`) |
| AP-0.2 | lokal erledigt | Backend-Gerüst |
| AP-0.3 | lokal erledigt | Frontend-Gerüst |
| AP-0.4 | lokal erledigt | Docker Compose, `ci.yml`; offen: erster grüner Lauf auf GitHub |
| AP-0.5 | lokal erledigt | Demo-Repos; OSV-Scanner-Ergebnis in `docs/baseline/` |
| AP-0.6 | vorbereitet | Dockerfile, `/health`; offen: Neon, Render, öffentliche Adresse |

Entscheidungen:

- OP-2: Repository-Namen `gitv-platform`, `gitv-demo-npm`, `gitv-demo-python`.
- Ablageort des OSV-Scanner-Maßstabs: `docs/baseline/` (Stand 12.12.2026: npm 21, Python 33 verschiedene Kennungen).
- TypeScript 6.0 statt 7.0: typescript-eslint unterstützt 7.0 noch nicht.
- Vite-Vorlage nutzt oxlint; ersetzt durch ESLint nach Plan.
- Offene Schritte von Hand: `docs/phase-0-online.md`.
