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

Admins können unter **Mehr → Familie** ein persönliches Profil öffnen und über **Konto verwalten** Rolle, Benutzername und Passwort ändern oder den Zugang deaktivieren und wieder aktivieren. Beim Deaktivieren enden persönliche Sitzungen; das Profil bleibt erhalten und der separat aktivierte Familientablet-Zugriff wird dadurch nicht eingeschränkt. Verwaltete Profile haben kein persönliches Konto. Mindestens ein aktives Administratorkonto muss erhalten bleiben.

Die Web-App prüft die Passwortstärke nicht. Verwende für jedes Konto ein langes, eigenes Passwort.

Familienchat und die Chats zu Woche, Rezept, Einkauf oder Fest sind getrennte Unterhaltungen. Öffne sie auf der jeweiligen Seite; eine Agenten-Rückfrage führt direkt zur passenden Unterhaltung.

**Externe Agenten** übernehmen auf Wunsch das Erstellen und Importieren von Rezepten, Empfehlungen, Chatantworten und die Anbindung an Händler. Anfragen warten bis zur Abholung. Die App enthält keine Händlerzugänge. Bestellungen und Zahlungen erfolgen beim Händler. Als Admin findest du die Zugänge unter **Mehr → KI-Assistenten**.

### Mit Bearer-Token verbinden

1. Kopiere die URL und trage sie in deinem Assistenten als MCP-Server ein. Verwende den Namen `around-our-table`, den Typ **Streamable HTTP** und bei **Auth** die Option **Bearer token**.
2. Wähle in Around Our Table **Bearer-Token erstellen**. Gib dem Zugang einen eigenen Namen, wähle die erlaubten Aufgaben und tippe auf **Token erstellen**.
3. Wähle **Token kopieren**, füge die Kopie unverändert ins Token-Feld des Assistenten ein und speichere. Lass **Headers** leer. Der Token ist nur in diesem Dialog verfügbar und gilt 365 Tage.

Unter **Zugang verwalten** kannst du Rechte mit sofortiger Wirkung ändern, den **Token ersetzen** oder den **Zugang entziehen**. Beim Ersetzen wird der alte Token sofort ungültig. Hinterlege die neue Kopie in deinem Assistenten. Teile Tokens nie im Chat.

Bei einem entfernten Assistenten muss der Rechner, auf dem der Agent läuft, die URL erreichen und dem HTTPS-Zertifikat vertrauen.

### Hermes automatisch benachrichtigen

Für Hermes kannst du unter **Mehr → KI-Assistenten → Zugang verwalten → Webhook einrichten** die Adresse einer Hermes-Webhook-Route und denselben langen HMAC-Schlüssel wie in Hermes eintragen. Für Hermes im vertrauenswürdigen Heimnetz ist HTTP nur mit privater IPv4-Adresse, Port `8644` und einer Standardroute wie `http://192.168.x.y:8644/p/<profil>/webhooks/<route>` erlaubt. HTTP ist unverschlüsselt; verwende es nur in einem vertrauenswürdigen Netzwerk und stelle sicher, dass der App-Container Hermes erreichen kann. Öffentliche Endpunkte müssen HTTPS verwenden. Die Route muss `signature: generic` sowie die Ereignisse `aot.task.available` und `aot.message.available` annehmen. Bei einem passenden Auftrag oder einer neuen Chatnachricht benachrichtigt ein Worker Hermes; der Agent liest Auftrag oder Unterhaltung anschließend über MCP. Den Zustellstatus siehst du im Chat oder unter **Agentenaufträge**. Details und ein Hermes-Konfigurationsbeispiel stehen in der [MCP-Anleitung](MCP.md).

Antworten des Agenten erscheinen im Chat unter dem Verbindungsnamen, den du beim Einrichten des MCP-Zugangs vergeben hast.

Bei `aot.task.available` muss Hermes die `task_id` aus dem Ereignis an `claim_task` übergeben. So holt der Agent genau den gemeldeten Auftrag ab und nicht einen älteren offenen Auftrag.

### Weitere Anmeldemöglichkeiten

Mit **OAuth** öffnet sich beim Verbinden der Browser. Melde dich dort als Admin an und bestätige nur Anfragen, die du selbst gestartet hast. Wähle die erlaubten Aufgaben aus und tippe auf **Zugriff erlauben**. Nach einer Änderung der Rechte verbindest du den Assistenten erneut.

Bestehende Zugangsdaten bleiben gültig. Falls ein Assistent ausdrücklich manuelle Zugangsdaten benötigt, wähle **Braucht dein Assistent manuelle Zugangsdaten? → Zugang erstellen**. Schütze die Kopie wie ein Passwort. **Zugangsdaten ersetzen** macht die bisherige Kopie sofort ungültig.

Die [MCP-Anleitung](MCP.md) enthält weitere Details zu den Werkzeugen und zur Einrichtung auf der Kommandozeile.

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
