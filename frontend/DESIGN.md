**GitV – Design-Notiz der Weboberfläche**

Stand: 14.12.2026. Richtung "Prüfprotokoll" aus dem Redesign-Plan (Planungspaket, Dokument 16). Jeder neue Screen liest zuerst diese Notiz. Neue Werte kommen nur über diese Notiz und die Tokens in `src/index.css` dazu, nie direkt in einer Komponente.

**Leitidee**

Ein Scan wird wie ein Prüfprotokoll gelesen: oben, was geprüft wurde (Repository, Commit, Lockfiles), darunter das Ergebnis in der Reihenfolge, in der gehandelt wird. Jede Priorität ist eine nachvollziehbare Rechnung aus den Regeln FR-PR, keine bloße Farbe.

**Entscheidungen**

| Achse | Entscheidung |
|---|---|
| Farbe | Grund `--bg` #F6F7F4, Fläche `--surface` Weiß, Text `--ink` #161A20, Nebentext `--ink-muted` #545B66, Linien `--line` #D3D7D0, Rahmen von Bedienelementen `--control` #8A9089, ein Akzent `--accent` Petrol #1E4D63 nur für Aktionen, Links und Fokus |
| Bedeutung | P1 #A8261F, P2 #9A5A0B, P3 #4A5868 gefüllt; P4 als Umriss. Warten (Limits, Ausfälle ohne Schuld des Besuchers) in Ocker, nie rot. Fehler rot getönt |
| Typografie | IBM Plex Sans (400, 500, 600) für Text, IBM Plex Mono (400, 500) nur für Daten: SHA, Version, Kennung, Pfad, Lockfile. Selbst gehostet über `@fontsource`, Teilmenge latin. Skala 13, 15, 17, 21, 28 px; tabellarische Ziffern in Tabellen |
| Abstände | Basis 4 px (`--s1` bis `--s7`); in einer Gruppe höchstens 8 px, zwischen Gruppen mindestens 24 px |
| Radius | 4 px für alles Bedienbare; Tabellen und Abschnitte ohne Radius |
| Elevation | keine Schatten; Ebenen nur durch Fläche und 1-px-Linien |
| Icons | eigenes kleines Set in `components/ui.tsx`, 24er-Raster, Strich 1,5, ohne Füllung, immer neben Text |
| Bewegung | keine außer 1 px Druck auf Knöpfe; unter `prefers-reduced-motion` aus |
| Dichte | Fundliste dicht (Zeile 40 px), Fund-Detail luftig |
| Texte | Englisch, Satzschreibung, aktive Verben ("Scan repository", "Open result", "Compare scans") |

**Signature-Element**

Die Begründungsrechnung: In der Fundliste einzeilig unter dem Paket ("P2 base, −1 direct"), im Fund-Detail als Tabelle mit Basis, Zu- und Abschlägen und Ergebnis in der Reihenfolge von FR-PR-05.

**Strukturprinzip**

Gruppiert wird über Abstand und 1-px-Linien. Kästen nur für eigenständige Einheiten: Eingabeformular und Systemhinweis.

**Verbotsliste**

- Keine Kennzahlen-Kacheln gleicher Größe.
- Kein Rot für Zustände, an denen der Besucher keine Schuld hat.
- Keine Priorität nur als Farbe; immer "P1" bis "P4" als Text.
- Keine Diagramme außer dem Verteilungsbalken P1 bis P4.
- Kein farbiger Seitenrand an Kästen, keine Schatten, kein zweiter Akzent.
- Keine Monospace-Schrift für Überschriften oder Labels.
- Auf schmalen Bildschirmen wird nichts ausgeblendet; Tabellen werden zu gestapelten Zeilen.

**Kontraste (WCAG 2.2, nachgerechnet)**

Text auf Grund 16,2:1; Nebentext auf Grund 6,4:1; Akzent auf Weiß 9,1:1; Weiß auf P1, P2, P3 7,1, 5,5 und 7,3:1; P4-Umriss 6,9:1; Rahmen von Bedienelementen auf Weiß 3,3:1; Warten-Text auf Warten-Fläche 6,7:1; Fehler-Text auf Fehler-Fläche 6,3:1.
