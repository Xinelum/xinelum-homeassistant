"""Feste Werte der Xinelum-Integration.

Alles, was an mehr als einer Stelle gebraucht wird, steht hier. Insbesondere
die beiden Sonderwerte der App, an denen die Integration erkennt, dass der
Sensor gerade gar nichts weiss.

DER HAUPTWEG (seit 0.2.0): die App legt Xinelum als Geraet an und meldet in
einen Briefkasten (Abschnitt Briefkasten unten).

DER ALTE WEG (0.1.0, bleibt fuer bestehende Eintraege): Home Assistant liest
direkt bei der Xinelum-App, ueber den Fernstart per Webadresse und mit
dessen Schluessel. Nur das Geraet, das das Kino gerade fuehrt, antwortet.

    GET http://<geraet>:47474/xinelum/<schluessel>/zustand
    GET http://<geraet>:47474/xinelum/<schluessel>/katalog
    GET http://<geraet>:47474/xinelum/<schluessel>/ereignisse   (Server-Sent Events)
"""

from __future__ import annotations

import hashlib
import re
from datetime import timedelta
from typing import Final
from urllib.parse import urlsplit

DOMAIN: Final = "xinelum"

# Das eine Eingabefeld des Dialogs: eine Webadresse aus der App
# (oder, wenn Xinelum gefunden wurde, nur ihr Schluessel).
CONF_ADRESSE: Final = "adresse"

# Der Port, auf dem die App die Webadressen annimmt.
STANDARD_PORT: Final = 47474
PFAD_PRAEFIX: Final = "xinelum"
LESEWEG_ZUSTAND: Final = "zustand"
LESEWEG_KATALOG: Final = "katalog"
LESEWEG_EREIGNISSE: Final = "ereignisse"

# Die Version des Standes, die diese Integration liest.
STAND_VERSION: Final = 1

# Unter diesem Bonjour-Typ meldet sich die App im Heimnetz.
DIENST_TYP: Final = "_xinelum-ha._tcp"

# Der Bereich, den die „Erweiterte Smarthome-Anbindung“ oder ein aktives
# Xinelum+ freischaltet. So heisst er in der Antwort der App.
BEREICH_HOMEASSISTANT: Final = "homeassistant"
# Wie der Kauf in der App heisst (seit 18.10.2026). Steht in jeder Meldung,
# die einen fehlenden Kauf erklaert.
KAUF_NAME: Final = "Erweiterte Smarthome-Anbindung"

# Rueckfall, solange kein Push steht. Bewusst kurz: eine Kinophase, die
# 30 Sekunden zu spaet ankommt, ist fuer eine Lichtsteuerung wertlos.
POLL_INTERVALL: Final = timedelta(seconds=10)
# Wenn Push steht, wird nur noch als Sicherheitsnetz nachgefasst.
PUSH_INTERVALL: Final = timedelta(minutes=5)
# Das Tor schickt alle 25 Sekunden ein Lebenszeichen. Kommt so lange nichts,
# ist die Leitung tot, auch wenn TCP es noch nicht gemerkt hat.
STROM_LESEFRIST: Final = 70
# Neuer Versuch nach einem Abriss: erst nach einer, hoechstens nach 30 Sekunden.
STROM_WARTEN_MIN: Final = 1
STROM_WARTEN_MAX: Final = 30

# Sonderwerte der App. Steht einer davon in der Kinophase
# oder im Kinozustand, weiss Xinelum nichts - dann darf "Film laeuft" NICHT
# false und erst recht nicht der alte Wert sein, sondern unbekannt.
SENSOR_OFFLINE: Final = "Sensor offline"
UNBEKANNT: Final = "unbekannt"
SENSOR_WEG: Final = frozenset({SENSOR_OFFLINE, UNBEKANNT})

# Repair-Kennung fuer die weggefallene Freischaltung.
ISSUE_NICHT_FREIGESCHALTET: Final = "nicht_freigeschaltet"

# Notliste der Ausloeser-Schluessel, falls der Katalog der App beim
# Einrichten nicht lesbar war. Sie muss zum Katalog der App passen; ein
# zusaetzlicher Schluessel dort taucht nach dem naechsten Neuladen der
# Integration von selbst auf, weil dann der echte Katalog gilt.
# Ohne "sensor-offline": dieser Ausloeser ist seit dem 17.10.2026 nur noch
# intern und kommt im Katalog der App nicht mehr vor.
AUSLOESER_NOTLISTE: Final = (
    "menue",
    "filmstart",
    "pause",
    "abspann-1",
    "abspann-2",
    "post-credit",
    "filmende",
    "dunkel",
    "aufwachen",
    "kein-bild",
    "format-4-3",
    "format-16-9",
    "format-1-85",
    "format-2-0",
    "format-21-9",
)

_SCHLUESSEL = re.compile(r"^[0-9a-f]{64}$")

# ------------------------------------------------------------------ Briefkasten
#
# DER HAUPTWEG SEIT 0.2.0: die Xinelum-App legt das Geraet selbst an, wie die
# Companion-App von Home Assistant. Sie startet mit ihrem Zugang zu Home
# Assistant den Einrichtungsdialog ueber die Schnittstelle von Home Assistant,
# uebergibt eine selbst gewuerfelte, geheime Webhook-Kennung und meldet ab
# dann in diesen Briefkasten:
#
#     POST /api/webhook/<kennung>      {"typ": "zustand" | "ausloeser" |
#                                       "katalog" | "abmeldung", ...}
#
# Home Assistant muss die App dafuer nie erreichen. Es ist egal, ob es im
# Heimnetz oder auf einem Server laeuft.

CONF_MODUS: Final = "modus"
# Ein Eintrag, den die App angelegt hat. Ohne `modus` ist es ein Eintrag des
# alten Weges (abholen im Heimnetz mit einer Webadresse aus der App).
MODUS_APP: Final = "app"
CONF_WEBHOOK_ID: Final = "webhook_id"
CONF_KENNUNG: Final = "kennung"
CONF_GERAETENAME: Final = "name"
CONF_APP_VERSION: Final = "version"

# Die Webhook-Kennung ist das Geheimnis des Briefkastens: mindestens 256 Bit
# Zufall, base64url oder hex. Wer sie kennt, kann Zustaende einwerfen.
WEBHOOK_FORM: Final = re.compile(r"^[A-Za-z0-9_-]{43,128}$")
# Die Kennung der App im Haushalt (eine UUID). Sie ist kein Geheimnis und die
# unique_id des Eintrags: dieselbe App legt Xinelum nur einmal an.
KENNUNG_FORM: Final = re.compile(r"^[A-Za-z0-9-]{8,64}$")
GERAETENAME_GRENZE: Final = 64
VERSION_GRENZE: Final = 32

# Groesste Meldung, die der Briefkasten annimmt. Ein Zustand hat unter 1 KB,
# ein Katalog wenige KB.
BRIEFKASTEN_GRENZE: Final = 16 * 1024
# Hoechstens so viele Ausloeser im Katalog, je Schluessel und Name begrenzt.
KATALOG_GRENZE: Final = 100
AUSLOESER_FORM: Final = re.compile(r"^[a-z0-9][a-z0-9_-]{0,47}$")
NAME_GRENZE: Final = 80
# Die Kennung des meldenden Geraets (fuer die Abmeldung beim Fuehrungswechsel).
GERAET_FORM: Final = re.compile(r"^[A-Za-z0-9_-]{4,40}$")

# Die App meldet alle zwei Minuten ein Lebenszeichen. Bleiben drei aus,
# gilt nichts mehr: dann behauptet die Integration keinen laufenden Film.
LEBENSFRIST: Final = timedelta(minutes=7)

# Ereignis auf dem Bus von Home Assistant bei jedem Ausloeser, mit
# `device_id`, `type` (dem Schluessel), `name` und `von`. Daran haengen die
# Geraetetrigger, und man kann es in Automationen als Ereignis waehlen.
EREIGNIS_AUSLOESER: Final = "xinelum_ausloeser"

# Wo der letzte Stand fuer einen Neustart von Home Assistant liegt.
SPEICHER_VERSION: Final = 1


def instanzkennung(token: str) -> str:
    """Eine Kennung des Haushalts: dieselbe fuer denselben Schluessel.

    Dieselbe Rechnung wie `Triggerpfad.instanzkennung` im Tor, das sie im
    Bonjour-TXT als `id` wirbt. Aus ihr laesst sich der Schluessel nicht
    gewinnen.
    """
    return hashlib.sha256(f"xinelum-ha:{token}".encode()).hexdigest()[:12]


def lies_adresse(eingabe: str) -> tuple[str | None, int | None, str] | None:
    """Liest eine Webadresse aus der App oder einen blanken Schluessel.

    Antwort: (Host, Port, Schluessel); Host und Port sind None beim blanken
    Schluessel. None, wenn die Eingabe weder das eine noch das andere ist.
    """
    text = eingabe.strip()
    if _SCHLUESSEL.match(text.lower()):
        return None, None, text.lower()
    try:
        teile = urlsplit(text)
        port = teile.port
    except ValueError:
        return None
    if teile.scheme != "http" or not teile.hostname:
        return None
    stuecke = [s for s in teile.path.split("/") if s]
    if len(stuecke) < 2 or stuecke[0] != PFAD_PRAEFIX:  # noqa: PLR2004
        return None
    schluessel = stuecke[1].lower()
    if not _SCHLUESSEL.match(schluessel):
        return None
    return teile.hostname, port or STANDARD_PORT, schluessel
