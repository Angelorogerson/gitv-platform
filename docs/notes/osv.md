**Notiz AP-2.1: OSV von Hand erkundet (12.12.2026)**

- `POST https://api.osv.dev/v1/querybatch` mit `{"queries": [{"package": {"ecosystem", "name"}, "version"}]}`.
- Antwort: je Abfrage in gleicher Reihenfolge ein Eintrag `{"vulns": [{"id", "modified"}]}` oder `{}`; nur Kennungen, keine Details.
- Stapelgröße: 1000 Abfragen werden angenommen, 1001 ergeben 400 `too many queries`. GitV bleibt bei 500 (FR-VI-01 bestätigt).
- Folgeseiten: `next_page_token` erscheint je Abfrage, wenn sehr viele Meldungen zu einem Paket gehören. Bei den Demo-Repos kam keines; der Adapter fragt dann nur diese Abfrage mit `page_token` erneut.
- Details: `GET /v1/vulns/{id}` mit `aliases`, `severity` (`CVSS_V3`, `CVSS_V4`), `database_specific.severity` (zum Beispiel `MODERATE`), `affected[].ranges[].events` (`introduced`, `fixed`, `last_affected`), `withdrawn`.
- In den 54 Meldungen der Demo-Repos: 42 Vektoren CVSS 3.x, 24 Vektoren CVSS 4.0, drei Meldungen ohne Vektor; Bereichsarten SEMVER, ECOSYSTEM und GIT.
- Ergebnis Demo-npm 21 Kennungen, Demo-Python 33 Kennungen; beides gleich dem OSV-Scanner-Maßstab in `docs/baseline/`.
- Aufzeichnung: `backend/scripts/record_osv.py` schreibt `tests/fixtures/osv/`.
