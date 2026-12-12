**KI-gestützte Entwicklung**

Seit dem 12.12.2026 setzt Claude (Anthropic) auf Wunsch des Projektinhabers alle Arbeitspakete um, auch den fachlichen Kern.

*Was der Projektinhaber verantwortet*

- Fachregeln, Umfang und Abnahmekriterien in der Planungsdokumentation (Regeln FR-xx in `docs/rules.md`).
- Entscheidungen bei offenen Punkten und die Abnahme jedes Pakets.
- Das Verständnis des Kerns, belegt durch die Erklärnotizen in `docs/notes/` und deren Selbstprüfung.

*Was Claude macht*

- Tests zuerst, mit Regelkennung im Testnamen, danach den Code.
- Je Kernpaket eine Erklärnotiz: Was, Warum, Fallen, wie getestet.
- Abweichungen vom Plan werden in `PROGRESS.md` vermerkt.

*Regeln*

- Keine Geheimnisse im Repository; Testdaten nur aus öffentlichen Quellen mit Herkunftsangabe (`backend/tests/fixtures/README.md`).
- Jede Änderung läuft durch dieselbe CI wie handgeschriebener Code.
