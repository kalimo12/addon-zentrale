# Addon-Zentrale

Übersicht über alle WoW-Addons von Kalimo: Downloads, Verlauf, Kommentare, Versionen und Änderungslisten.

App: https://kalimo12.github.io/addon-zentrale/

- `index.html` ist die ganze App, sie läuft im Browser und lässt sich auf den Startbildschirm legen.
- `update.py` holt die öffentlichen Daten von CurseForge. GitHub Actions startet es regelmäßig (`.github/workflows/daten.yml`).
- Die Daten liegen im Zweig `data`. Ein Klick auf „Run workflow“ unter Actions holt sie sofort.
- Keine Schlüssel, keine Zusatzdienste außer MyMemory für die Übersetzung öffentlicher Kommentare.
