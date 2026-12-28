"""Diagnosedaten fuer eine Fehlersuche.

Ein Bildproblem in Xinelum wird zuerst an der Diagnose-Box gelesen und nicht
am Quelltext; dieselbe Haltung gilt hier. Was fehlt, soll dastehen.

Der Schluessel der Webadresse wird NIE ausgegeben: mit ihm laesst sich das
Kino starten. Ebenso nie die Kennung des Briefkastens: mit ihr liesse sich
ein falscher Kinozustand einwerfen.
"""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_HOST, CONF_PORT, CONF_TOKEN
from homeassistant.core import HomeAssistant

from .briefkasten import XinelumBriefkasten
from .const import CONF_APP_VERSION, CONF_KENNUNG, CONF_WEBHOOK_ID
from .coordinator import XinelumConfigEntry

ZU_SCHWAERZEN = {CONF_TOKEN, CONF_WEBHOOK_ID}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: XinelumConfigEntry
) -> dict[str, Any]:
    """Alles, was bei einer Fehlersuche hilft."""
    koordinator = entry.runtime_data
    daten = koordinator.data
    if isinstance(koordinator, XinelumBriefkasten):
        einrichtung: dict[str, Any] = {
            CONF_WEBHOOK_ID: entry.data.get(CONF_WEBHOOK_ID),
            CONF_KENNUNG: entry.data.get(CONF_KENNUNG),
            CONF_APP_VERSION: entry.data.get(CONF_APP_VERSION),
        }
        verbindung: dict[str, Any] = {
            "weg": "app",
            "letzte_meldung_vor_s": koordinator.letzte_meldung_vor_s,
            "gilt": koordinator.last_update_success,
        }
    else:
        einrichtung = {
            CONF_HOST: entry.data.get(CONF_HOST),
            CONF_PORT: entry.data.get(CONF_PORT),
            CONF_TOKEN: entry.data.get(CONF_TOKEN),
        }
        verbindung = {
            "weg": "abholen",
            "adresse": koordinator.konfigurationsadresse,
            "push_steht": koordinator.push_steht,
            "abfrage_intervall_s": (
                koordinator.update_interval.total_seconds()
                if koordinator.update_interval
                else None
            ),
            "letzter_abruf_erfolgreich": koordinator.last_update_success,
        }
    return {
        "einrichtung": async_redact_data(einrichtung, ZU_SCHWAERZEN),
        "verbindung": verbindung,
        "zustand": (
            {
                **asdict(daten.zustand),
                # Die beiden Ableitungen mitschreiben: an genau ihnen ist die
                # MQTT-Fassung gescheitert, sie gehoeren in jede Fehlersuche.
                "abgeleitet_sensor_weg": daten.zustand.sensor_weg,
                "abgeleitet_film_laeuft": daten.zustand.film_laeuft,
            }
            if daten is not None
            else None
        ),
        "ausloeser_katalog": sorted(koordinator.ausloeser_namen),
    }
