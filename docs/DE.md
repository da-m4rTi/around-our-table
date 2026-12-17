# Around Our Table auf Deutsch

Around Our Table ist ein gemeinsames Kochbuch mit Abstimmungen, Essensplanung und Einkaufsliste. Jede Installation gehört einem Haushalt. Wähle auf der Startseite Deutsch, um den ersten Administrator mit deutscher Oberfläche anzulegen.

![Tagesansicht mit Beispieldaten](today.png)

## Installation im Heimnetz

Vorausgesetzt werden ein Linux-Rechner, Docker Compose ab Version 2, OpenSSL und ein HTTPS-Reverse-Proxy für das private Netz oder VPN.

```sh
git clone https://github.com/da-m4rTi/around-our-table.git
cd around-our-table
cp .env.example .env
# In .env die eigene HTTPS-Adresse als ORIGIN eintragen
scripts/init.sh
docker compose up -d --build --wait
docker compose ps
```

Der Proxy leitet die konfigurierte Adresse an `127.0.0.1:8108` weiter. Den Hostnamen erhalten, X-Forwarded-Proto durch das tatsächliche Protokoll ersetzen und Bilder bis 9 MB zulassen. Nur vertrauenswürdige Geräte im Heimnetz oder VPN zulassen. Das Zertifikat muss auch auf den Geräten der Agenten vertrauenswürdig sein.

Die Schlüsseldateien liegen unter `$HOME/.config/around-our-table`. Bei einem anderen Speicherort dieselbe absolute Variable `SECRET_DIR` vor dem Aufruf des Skripts und von Docker Compose exportieren. Den einmaligen Einrichtungscode lokal aus der Datei `setup` ablesen und in der App eintragen. Im Repository liegen ausschließlich Beispiele und Testdaten.

### Vorgefertigtes Docker-Image

Auf Linux mit amd64 kannst du das öffentliche GitHub-Archiv verwenden. Die HTTPS-Adresse und die Schlüsseldateien wie oben einrichten. Für den geprüften Download werden zusätzlich curl und sha256sum benötigt.

```sh
git fetch --tags
git checkout v0.1.2
scripts/load-image.sh
AOT_IMAGE=around-our-table:v0.1.2 docker compose up -d --wait --no-build
```

Das Skript prüft die Archivprüfsumme und gleicht die Revision des geladenen Images mit dem ausgecheckten Git-Tag ab. Docker Compose lädt das Datenbankimage separat. Die Versionsangabe kann in der lokalen `.env` gespeichert werden.

## Die erste Woche

1. Unter **Mehr → Profil anlegen** Personen mit persönlichen Konten oder verwalteten Profilen anlegen. Unter **Einstellungen** Mahlzeiten und Zeitzone festlegen. Bei Bedarf den schnellen Wechsel aktivieren und am Familientablet über das Profilmenü eine Person wählen. Anschließend gelten die eingeschränkten Rechte. Für Freigaben wieder persönlich anmelden.
2. Im Kochbuch Rezepte anlegen oder die fünf optionalen Beispiele prüfen. Zutaten, Allergene und Ernährungsweise von Hand kontrollieren und die Prüfung im Editor bestätigen. Die automatische Prüfung kann unvollständige Angaben, Spuren und andere Bezeichnungen übersehen.
3. Gerichte zur Wahl stellen. Unter **Plan → Abstimmen** bewerten alle die Vorschläge. Eltern mit Planungsrechten können auch andere Gerichte auswählen.
4. Einen Tag auswählen, Teilnehmer und Portionen eintragen. Nicht jeder Tag braucht einen Eintrag. Übrige Portionen können an einem Folgetag als Reste dienen. Nach dem Kochen die tatsächliche Menge erfassen.
5. Den Entwurf prüfen und bestätigen. Die Einkaufsliste fasst passende Einheiten zusammen. Grundbedarf kann wochenweise entfallen. Manuell hinzugefügte Artikel bleiben erhalten.
6. Unter **Mehr → Feste und Menüs** einen Anlass anlegen. In der jeweiligen Woche Gäste, Gänge und Vorbereitungen festlegen. Die Gerichte gelangen über die Wochenfreigabe in die Einkaufsliste.

**Externe Agenten** übernehmen auf Wunsch das Erstellen und Importieren von Rezepten, Empfehlungen, Chatantworten und die Anbindung an Händler. Anfragen warten bis zur Abholung. Die App enthält keine Händlerzugänge. Bestellungen und Zahlungen erfolgen beim Händler. Die [MCP-Anleitung](MCP.md) erläutert die Einrichtung.

## Sicherung

```sh
umask 077
mkdir -p "$HOME/table-backups"
archive="$HOME/table-backups/haushalt-$(date -u +%Y%m%dT%H%M%SZ).zip"
docker compose exec -T app python manage.py household_backup export > "$archive"
unzip -t "$archive"
```

Das Archiv enthält persönliche Angaben, Passwort-Hashes und Fotos. Verschlüsselt aufbewahren. Eine vertrauenswürdige Sicherung vor der Ersteinrichtung in einer neuen Installation mit eigenen Volumes einspielen.

```sh
docker compose exec -T app python manage.py household_backup restore < "$archive"
```

Anschließend anmelden, Rezepte und Wochenplan prüfen und Agenten neu verbinden. Die alte Installation bis dahin behalten. Sitzungen, aktive Zugänge, offene Agentenaufträge und Warenkorbfreigaben werden zurückgesetzt.
