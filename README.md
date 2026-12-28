# Xinelum für Home Assistant

Xinelum erkennt am Bild, was im Heimkino gerade passiert: Filmstart, Pause,
Abspann, Bildformat, Spielzeit. Mit dieser Integration erscheint Xinelum in
Home Assistant als **Gerät**, damit Licht, Vorhänge und Leinwand darauf
reagieren können.

**Die Xinelum-App meldet selbst.** Du installierst die Integration, verbindest
Home Assistant in der App, und Xinelum legt sich als Gerät an. Kein Dialog,
keine Adresse, kein MQTT-Broker. Es ist egal, ob Home Assistant in deinem
Heimnetz läuft oder auf einem Server.

**[In HACS öffnen](https://my.home-assistant.io/redirect/hacs_repository/?owner=Xinelum&repository=xinelum-homeassistant&category=integration)**

1. Über den Knopf oben in HACS als benutzerdefiniertes Repository hinzufügen
   (Typ *Integration*).
2. Xinelum in HACS installieren und Home Assistant neu starten.
3. In der Xinelum-App unter *Geräte, Home Assistant* den Zugang einrichten.
   Xinelum erscheint danach von selbst unter *Einstellungen, Geräte & Dienste*.

Anleitung mit Bildern: <https://xinelum.app/integration/>

## Die Integration ist kostenlos. Der Kauf sitzt in der App.

Diese Integration darf jeder herunterladen, installieren und lesen. Sie kostet
nichts und wird nie etwas kosten.

Ob Xinelum den Kinozustand herausgibt, entscheidet in der Xinelum-App der Kauf
**„Erweiterte Smarthome-Anbindung“** oder ein aktives **Xinelum+**, beides
unter *Erweiterungen*. Ohne einen davon meldet die App keinen Kinozustand,
und Home Assistant sagt unter *Reparaturen* im Klartext, warum, statt einen
unbekannten Fehler zu melden.

## Was du brauchst

- Xinelum auf dem Gerät, das dein Kino führt, am besten auf dem Mac. Er
  rechnet immer. Ein iPhone oder iPad meldet nur, solange Xinelum dort
  geöffnet ist.
- Home Assistant, im Heimnetz oder auf einem Server. Home Assistant muss die
  App nie erreichen; die App meldet sich bei Home Assistant.
- Einen Langzeit-Zugangsschlüssel eines Administrators. Die App führt dich in
  deinem Profil unter *Sicherheit* dorthin. Nur Administratoren dürfen in Home
  Assistant Geräte anlegen.
- Die Erweiterte Smarthome-Anbindung oder Xinelum+.

## Was du bekommst

Ein Gerät namens **Xinelum** mit sieben Entitäten:

| Entität | Art | Inhalt |
|---|---|---|
| `sensor.xinelum_kinozustand` | Sensor | „Filmstart“, „Pause“, „Abspann Phase 2“ … plus die Merkmale `kinophase` und `quelle` |
| `binary_sensor.xinelum_film_laeuft` | Ja-Nein, `running` | Läuft gerade ein Film |
| `sensor.xinelum_bildformat` | Sensor | 16:9, 21:9, 1.85:1 … |
| `sensor.xinelum_spielzeit` | Sensor, `duration`, Sekunden | Spielzeit laut Player-Overlay |
| `sensor.xinelum_konfidenz` | Sensor, Prozent | Wie sicher die Erkennung war |
| `binary_sensor.xinelum_bildsignal` | Ja-Nein, `connectivity` | Liegt am HDMI-Eingang ein Bild an |
| `event.xinelum_ausloeser` | Ereignis | Feuert bei jedem Auslöser, `event_type` ist der Schlüssel (`filmstart`, `abspann-1`, `format-21-9` …) |

Die Kennungen stehen so fest, wie sie hier stehen: sie hängen nicht an der
Sprache deiner Home-Assistant-Instanz, und Umlaute werden sauber übertragen
(`film_laeuft`, nicht `film_lauft`). Umbenennen darfst du trotzdem jederzeit.

„Film läuft“ und „Bildsignal“ können auch **unbekannt** sein. Meldet sich kein
Sensor mehr, behauptet die Integration nicht, es liefe noch ein Film.

**Sie liest nur.** Xinelum schaltet Beamer, Verstärker und Licht selbst; diese
Integration schickt keinen einzigen Befehl dorthin.

## Einbau

### Mit HACS

1. [In HACS öffnen](https://my.home-assistant.io/redirect/hacs_repository/?owner=Xinelum&repository=xinelum-homeassistant&category=integration), oder in HACS oben rechts *Benutzerdefinierte
   Repositories* wählen und `https://github.com/Xinelum/xinelum-homeassistant`
   eintragen, Typ *Integration*.
2. „Xinelum“ installieren.
3. Home Assistant neu starten.

### Ohne HACS, als Rückfall

1. `xinelum-homeassistant-<version>.zip` von <https://xinelum.app/integration/> laden.
2. Entpacken. Darin liegt genau ein Ordner: `xinelum`.
3. Diesen Ordner nach `config/custom_components/` legen, sodass es am Ende
   `config/custom_components/xinelum/manifest.json` gibt.
4. Home Assistant neu starten.

Gibt es `config/custom_components/` noch nicht, lege den Ordner an. `config`
ist das Verzeichnis, in dem auch deine `configuration.yaml` liegt. Updates
kommen so nicht von selbst; mit HACS schon.

## Einrichten

In Home Assistant ist nach dem Neustart nichts zu tun. Verbunden wird in der
App:

1. *Geräte, Home Assistant* öffnen. Xinelum findet Home Assistant im Heimnetz;
   läuft es auf einem Server, gibst du seine Adresse ein.
2. Den Langzeit-Zugangsschlüssel anlegen und in der App auf *Einsetzen*
   tippen.
3. Xinelum legt sich in Home Assistant als Gerät an. Unter *Xinelum in Home
   Assistant* steht danach „Xinelum ist ein Gerät in Home Assistant“.

Dabei übergibt die App eine geheime Kennung für ihren Briefkasten (einen
Webhook mit 256 Bit Zufall). Sie steht nur im Schlüsselbund der App und im
Eintrag in Home Assistant, nie in der Diagnose. Wer sie kennt, könnte einen
falschen Kinozustand einwerfen; schalten kann damit niemand etwas.

Mit dem Schalter *An Home Assistant melden* auf derselben Seite der App
pausierst du das Melden. Xinelum meldet sich dann ab, und die Entitäten sind
nicht verfügbar, bis du wieder einschaltest; dann kommt sofort alles neu.

Beginnst du in Home Assistant selbst mit *Integration hinzufügen → Xinelum*,
sagt der Dialog nur, dass du Home Assistant in der App verbinden sollst.

### Der alte Weg mit Webadresse

Wer Xinelum mit 0.1.0 über eine Webadresse aus dem Fernstart eingerichtet hat,
behält diesen Eintrag; er liest weiter im Heimnetz. Neu einrichten lässt sich
nur noch der Weg über die App.

## Wenn es nicht klappt

Die App sagt auf der Seite von Home Assistant, welcher Fall vorliegt:

| In der App | Was zu tun ist |
|---|---|
| „Xinelum in Home Assistant installieren“ | Die Integration fehlt. Installieren, Home Assistant neu starten, dann *Erneut prüfen*. |
| „Xinelum in Home Assistant aktualisieren“ | Es ist noch 0.1.0 installiert. In HACS aktualisieren, neu starten, *Erneut prüfen*. |
| „Home Assistant lässt Xinelum kein Gerät anlegen“ | Der Schlüssel gehört keinem Administrator. Einen neuen anlegen und einsetzen. |
| „Xinelum ist in Home Assistant nicht mehr als Gerät da“ | Das Gerät wurde in Home Assistant gelöscht. Mit *neu anlegen* kommt es zurück; ohne deine Zustimmung legt die App es nicht neu an. |
| „Home Assistant antwortet gerade nicht“ | Xinelum versucht es still weiter, erst nach 15 Sekunden, dann mit wachsendem Abstand. |

Fällt die Freischaltung weg (Erstattung, Kontowechsel, Xinelum+ beendet),
werden alle Entitäten **nicht verfügbar**, und Home Assistant zeigt unter
*Reparaturen* den Grund an. Sie bleiben ausdrücklich nicht auf ihrem letzten
Wert stehen.

Für alles Weitere: *Einstellungen → Geräte & Dienste → Xinelum → drei Punkte →
Diagnose herunterladen*. Darin stehen der Weg, wann Xinelum sich zuletzt
gemeldet hat, und der vollständige Zustand. Die Kennung des Briefkastens
steht dort **nicht** drin.

## Wie die Daten ankommen

Die App meldet jede Änderung sofort, jeden Auslöser sofort und alle zwei
Minuten ein Lebenszeichen. Bleibt es sieben Minuten aus, werden die Entitäten
nicht verfügbar: Home Assistant behauptet dann keinen laufenden Film mehr.

Nach einem Neustart von Home Assistant stehen die letzten Werte sofort wieder
da, solange die App sich in den letzten sieben Minuten gemeldet hat.

Übergibt das Kino an ein anderes Gerät (etwa vom iPhone an den Mac), meldet
sich das alte ab und das neue an. Eine verspätete Abmeldung des alten Geräts
wirft das neue nicht hinaus.

## Automatisieren

Am einfachsten im Automationseditor: *Auslöser hinzufügen → Gerät → Xinelum*
und dann „Filmstart“, „Pause“, „Abspann Phase 1“ oder einen anderen Auslöser
wählen. In YAML sieht das so aus:

```yaml
automation:
  - alias: "Licht aus beim Filmstart"
    triggers:
      - trigger: device
        domain: xinelum
        device_id: <die Kennung deines Xinelum-Geräts>
        type: filmstart
    actions:
      - action: light.turn_off
        target:
          entity_id: light.kino
```

Jeder Auslöser kommt außerdem als Ereignis `xinelum_ausloeser` mit `type`
(dem Schlüssel), `name` und `device_id`. Die Entitäten gehen genauso:

```yaml
automation:
  - alias: "Licht aus beim Filmstart"
    triggers:
      - trigger: state
        entity_id: event.xinelum_ausloeser
        attribute: event_type
        to: filmstart
    actions:
      - action: light.turn_off
        target:
          entity_id: light.kino

  - alias: "Licht hoch, wenn der Abspann anfängt"
    triggers:
      - trigger: state
        entity_id: sensor.xinelum_kinozustand
        to: "Abspann Phase 2"
    actions:
      - action: light.turn_on
        target:
          entity_id: light.kino
        data:
          brightness_pct: 40
```

Für „läuft gerade ein Film“ nimm `binary_sensor.xinelum_film_laeuft`, und
denk daran, dass er `unknown` sein kann. Eine Bedingung `is_state(..., 'on')`
ist deshalb sicherer als `not is_state(..., 'off')`.

## Fehler und Wünsche

<https://github.com/Xinelum/xinelum-homeassistant/issues>

## Lizenz

MIT, siehe `LICENSE`. Die Integration ist frei; der Kauf sitzt in der
Xinelum-App.

**Marken:** Der Name und das Logo „Xinelum“ sowie der Ordner `brand/` sind von
der MIT-Lizenz ausgenommen. Sie gehören Frank Müller (Xinelum), die Wortmarke
ist beim DPMA angemeldet. Home Assistant ist eine Marke der Open Home
Foundation. Apple, iPhone, iPad und Mac sind Marken der Apple Inc.
Kein offizielles Projekt von Home Assistant oder der Open Home Foundation,
keine Verbindung zu ihnen oder zu Apple.
