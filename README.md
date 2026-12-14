# Pendler Monitor 1.1 Cloud Edition

Wien Schwedenplatz nach Riedenthal Hausgartenweg, Montag bis Freitag, Abfahrt 15–19 Uhr (Europe/Vienna). Automatische Bewertung der gelieferten Verbindungen, ohne manuelle Wahl von Wolkersdorf oder Schleinbach.

## GitHub und Streamlit Community Cloud
1. Neues GitHub-Repository `pendler-monitor` erstellen.
2. ZIP entpacken und alle Dateien inklusive `.streamlit/config.toml` hochladen.
3. https://share.streamlit.io/ öffnen, GitHub verbinden und Create app wählen.
4. Repository, Branch `main`, Main file path `app.py` auswählen. Python 3.12 empfohlen.
5. Deploy wählen. Die zugewiesene HTTPS-Adresse am iPhone in Safari öffnen und über Teilen zum Home-Bildschirm hinzufügen.

## Lokal
`python -m pip install -r requirements.txt` und `python -m streamlit run app.py` oder Start.bat.

## Daten und Grenzen
VAO/HAFAS Demo-Endpunkt aus V1.0; keine API-Schlüssel vorgesehen. Live-Erreichbarkeit, Nutzungsbedingungen und Vollständigkeit sind nicht verifiziert. Die App fragt die vom Dienst gelieferten Routen ab; sie erzwingt keine separaten Via-Abfragen. Feiertage und Ferien hängen von den Fahrplandaten ab. Echtzeit nur soweit geliefert. Letzte Abfahrt bezieht sich nur auf das gewählte Zeitfenster und gefundene Verbindungen. Bei Fehlern offizielle Auskunft nutzen: https://anachb.vor.at/ . Automatische Aktualisierung nur bei geöffneter Sitzung; Cache fünf Minuten. Kostenloses Hosting kann schlafen gehen. Keine fiktiven Fahrplandaten.

## Version 1.2
Vier getrennte Fahrplanabfragen (Zug und Bus je Bahnhof), Vergleich anhand der Fahrt-ID bzw. gelieferten Haltefolge, Bus 515 direkt zum Hausgartenweg, Anschlussreserve und Verspätungssimulation. Für bereits angetretene Fahrten den Filter „Nur verbleibende Abfahrten“ deaktivieren. Die Busabfrage reicht bis 23 Uhr. Die Demo-Schnittstelle kann Ergebnisse auslassen; fehlende Alternativen sind keine bestätigten Ausfälle. Live-API und Cloud-Deployment wurden nicht getestet. Bei bestehendem GitHub-Repository app.py, compare.py und README.md ersetzen bzw. hinzufügen. Kein Vergleich mit dem alten Fahrplan.
