**Erklärnotiz Phase 1: vom Repository zur Paketliste**

Diese Notiz erklärt den Kern von Phase 1 so, dass du ihn im Gespräch in wenigen Minuten wiedergeben kannst. Der Code entstand mit Claude (siehe `docs/ai-assisted-development.md`).

*AP-1.1 `RepoRef` (`domain/repository/ref.py`)*

- Was: prüft die eingegebene Adresse und gibt nur Owner und Repo weiter, nie die Adresse selbst.
- Warum: Die Eingabe darf nie als URL verwendet werden (FR-RC-02, SSRF).
- Wie: ein regulärer Ausdruck über die ganze Zeichenkette mit `\Z`; danach `.git` einmal abschneiden; `.`, `..` und Längen über 100 ablehnen.
- Falle: `$` in Python passt auch vor einem abschließenden Zeilenumbruch. Darum `\Z`; Test U22.
- Falle: `.git` allein ergibt nach dem Abschneiden einen leeren Namen und wird abgelehnt (U28).
- Die Fehlermeldung wiederholt die Eingabe nie (SEC-18).

*AP-1.2 GitHub-Adapter (`adapters/github/client.py`)*

- Was: vier Aufrufe, und zwar Repository, Branch, rekursiver Baum und Datei roh.
- Fester Host `api.github.com`. Weiterleitungen werden nur innerhalb dieses Hosts verfolgt; umbenannte Repositories antworten mit 301.
- Fehlerabbildung:
  - 404 ergibt `not_found_or_private`.
  - 403 oder 429 mit erschöpftem Kontingent ergibt `rate_limited`, mit der Rücksetzzeit aus `x-ratelimit-reset`.
  - Netzfehler ergeben `repository_host_unavailable`.
- Aufzeichnungen echter Antworten (octocat/Hello-World) liegen in `tests/fixtures/github/`; erzeugt mit `scripts/record_github.py`, ohne Token.

*AP-1.3 Suche (`domain/dependencies/discovery.py`)*

- Was: sortiert den Baum und überspringt `node_modules`, `vendor` und `.venv` als Ordner.
- Grenzen: höchstens 20 Lockfiles, 5 MB je Datei; jede Überschreitung wird als Hinweis gemeldet.
- `requirements.txt` neben `uv.lock` im selben Ordner wird übersprungen (FR-DI-12).
- Bekannte, aber nicht unterstützte Dateien wie `yarn.lock` und `poetry.lock` erscheinen in einer eigenen Liste (FR-RC-05).

*AP-1.4 `package-lock.json` (`npm_lock.py`)*

- Schlüssel in `packages` sind Installationspfade, zum Beispiel `node_modules/a/node_modules/b`. Derselbe Name kann in mehreren Versionen vorkommen.
- Direkt ist ein Paket nur, wenn es unter `node_modules/{name}` liegt und im Projekteintrag genannt ist. Eine verschachtelte Kopie mit gleichem Namen ist indirekt.
- Kanten werden wie bei Node aufgelöst: zuerst im eigenen `node_modules`, dann schrittweise nach oben (`_resolve`).
- `dev: true` ergibt Scope `dev`; `devOptional` gilt als `prod`, wie in FR-DI-07 festgelegt.

*AP-1.5 `uv.lock` und `requirements.txt`*

- Das Projekt ist jeder Eintrag mit lokaler Quelle: `editable`, `virtual`, `directory` oder `path`. So wird auch ein Workspace-Mitglied wie `backend/` erkannt.
- Laufzeitkanten des Projekts und Extras ergeben `prod`, `[package.dev-dependencies]` ergibt `dev`. Ein Paket, das über `prod` erreichbar ist, bleibt `prod`, auch wenn eine Entwicklungsgruppe es ebenfalls nennt.
- Eine Kante mit `extra = [...]` zieht die `optional-dependencies` des Zielpakets mit.
- `requirements.txt`: nur `name==version`. Fortsetzungszeilen werden verbunden, `--hash` entfernt. Alles andere wird gezählt und als `not_evaluated` gemeldet.

*AP-1.6 Normalisierung (`normalize.py`)*

- PyPI nach PEP 503, npm in Kleinbuchstaben mit Scope.
- Versionen werden geprüft: SemVer-Muster für npm, `packaging.Version` für PyPI. Nicht lesbare Versionen bleiben gespeichert, aber mit `parsable=False`.
- Package-URL: `@` als `%40`, `+` in Versionen als `%2B`.

*AP-1.7 Graph (`graph.py`)*

- Breitensuche von den direkten Paketen aus. Die Front wird je Ebene nach dem bisherigen Pfad sortiert, deshalb gewinnt bei gleicher Länge der alphabetisch erste Pfad.
- Präzisierung: `other_paths` zählt weitere erreichbare Eltern, nicht alle möglichen Pfade, denn deren Zahl wächst exponentiell. Das ist in 02 FR-DI-08 als "Anzahl weiterer Pfade" beschrieben.
- Zyklen enden, weil jeder Knoten nur einmal besucht wird. Ein Hypothesis-Test prüft, dass jeder Pfad bei einer Wurzel beginnt und beim Paket endet.

*Selbstprüfung (vor Phase 8)*

1. Warum ist `node_modules/a/node_modules/b` nicht direkt, obwohl `b` im Projekt steht?
2. Was passiert mit `https://github.com/octo/demo` plus Zeilenumbruch?
3. Wann ist ein Paket in `uv.lock` `dev`?
