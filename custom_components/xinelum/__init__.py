"""Xinelum fuer Home Assistant.

Xinelum erkennt am Bild, was im Heimkino gerade passiert - Filmstart, Pause,
Abspann, Bildformat - und meldet es hier als Entitaeten.

Zwei Wege, ein Geraet:

    Briefkasten (Hauptweg seit 0.2.0)  Die Xinelum-App legt Xinelum selbst
        als Geraet an und meldet in einen geheimen Webhook. Home Assistant
        muss die App nie erreichen, es darf auch auf einem Server laufen.
    Abholen (alter Weg, bleibt fuer bestehende Eintraege)  Home Assistant
        liest im Heimnetz bei der App, ueber den Fernstart per Webadresse.

Die Integration selbst ist frei. Ob die App ihre Daten herausgibt,
entscheidet der Kauf „Erweiterte Smarthome-Anbindung“ (oder ein aktives
Xinelum+) in der Xinelum-App. Fehlt er, sagt diese Integration das im
Klartext, statt einen unbekannten Fehler zu melden.
"""

from __future__ import annotations

import logging
from functools import partial

from aiohttp.hdrs import METH_POST
from homeassistant.components import webhook
from homeassistant.const import CONF_HOST, CONF_PORT, CONF_TOKEN, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import (
    XinelumAbgelehnt,
    XinelumClient,
    XinelumFehler,
    baue_basis,
)
from .briefkasten import XinelumBriefkasten
from .const import (
    CONF_MODUS,
    CONF_WEBHOOK_ID,
    DOMAIN,
    LESEWEG_EREIGNISSE,
    MODUS_APP,
)
from .coordinator import XinelumConfigEntry, XinelumKoordinator
from .push import XinelumTuerklingel

_LOGGER = logging.getLogger(__name__)

PLATTFORMEN: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.EVENT,
    Platform.SENSOR,
]


async def async_migrate_entry(hass: HomeAssistant, entry: XinelumConfigEntry) -> bool:
    """Version 1 stammt aus einer Vorabfassung mit einem anderen Weg zur App.

    Ein solcher Eintrag laesst sich nicht umschreiben, weil ihm der Schluessel der
    Webadresse fehlt: Home Assistant meldet ihn, und man richtet Xinelum
    einmal neu ein.
    """
    if entry.version == 1:
        _LOGGER.warning(
            "Dieser Xinelum-Eintrag stammt aus einer alten Fassung. "
            "Bitte entfernen und mit einer Webadresse aus der App neu einrichten"
        )
        return False
    return True


async def async_setup_entry(hass: HomeAssistant, entry: XinelumConfigEntry) -> bool:
    """Richtet Xinelum ein."""
    if entry.data.get(CONF_MODUS) == MODUS_APP:
        return await _richte_briefkasten_ein(hass, entry)
    sitzung = async_get_clientsession(hass)
    client = XinelumClient(
        sitzung,
        baue_basis(entry.data[CONF_HOST], entry.data[CONF_PORT]),
        entry.data[CONF_TOKEN],
    )

    # Der Ausloeser-Katalog wird EINMAL beim Einrichten gelesen: er bestimmt
    # die `event_types` der Ereignis-Entitaet, und die duerfen sich zur
    # Laufzeit nicht aendern. Ist er nicht lesbar, greift die Notliste.
    try:
        _, ausloeser_namen = await client.hole_katalog()
    except XinelumAbgelehnt as fehler:
        raise ConfigEntryAuthFailed(str(fehler)) from fehler
    except XinelumFehler:
        ausloeser_namen = {}

    koordinator = XinelumKoordinator(hass, entry, client, ausloeser_namen)

    # Der erste Abruf entscheidet, ob die Einrichtung ueberhaupt traegt. Er
    # wirft bei fehlender Freischaltung, bei falschem Schluessel und bei einer
    # stummen App jeweils etwas anderes - Home Assistant zeigt danach den
    # richtigen Grund an, nicht "unbekannter Fehler".
    await koordinator.async_config_entry_first_refresh()

    entry.runtime_data = koordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATTFORMEN)

    # Erst jetzt der Strom: seine Meldungen gehen an fertige Entitaeten. Die
    # Aufgabe gehoert dem Eintrag, Home Assistant beendet sie beim Entladen.
    koordinator.starte_push(
        XinelumTuerklingel(
            sitzung=sitzung,
            url=client.adresse(LESEWEG_EREIGNISSE),
            bei_stand=koordinator.melde_stand,
            bei_ausloeser=koordinator.melde_ausloeser,
            bei_verbindungswechsel=koordinator.melde_verbindungswechsel,
        )
    )
    return True


async def _richte_briefkasten_ein(
    hass: HomeAssistant, entry: XinelumConfigEntry
) -> bool:
    """Der Hauptweg: der Briefkasten fuer die App.

    `local_only=False`, weil die App von aussen meldet, wenn Home Assistant
    auf einem Server laeuft. Nur POST. Die Kennung ist das Geheimnis; sie
    steht nur im Eintrag und nie in einer Meldung.
    """
    koordinator = XinelumBriefkasten(hass, entry)
    await koordinator.lade()
    entry.runtime_data = koordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATTFORMEN)
    kennung = entry.data[CONF_WEBHOOK_ID]
    webhook.async_register(
        hass,
        DOMAIN,
        entry.title,
        kennung,
        koordinator.bei_post,
        local_only=False,
        allowed_methods=[METH_POST],
    )
    entry.async_on_unload(partial(webhook.async_unregister, hass, kennung))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: XinelumConfigEntry) -> bool:
    """Raeumt die Plattformen ab; der Strom endet mit dem Eintrag."""
    entladen = await hass.config_entries.async_unload_platforms(entry, PLATTFORMEN)
    if entladen and isinstance(entry.runtime_data, XinelumBriefkasten):
        await entry.runtime_data.schliesse()
    return entladen


async def async_remove_entry(hass: HomeAssistant, entry: XinelumConfigEntry) -> None:
    """Ein geloeschter App-Eintrag nimmt seinen gemerkten Stand mit."""
    if entry.data.get(CONF_MODUS) == MODUS_APP:
        await XinelumBriefkasten(hass, entry).entferne()
