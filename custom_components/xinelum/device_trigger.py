"""Geraetetrigger: „Filmstart“, „Pause“, „Abspann“ im Automationseditor.

Wer eine Automation anlegt, waehlt als Ausloeser „Geraet“, dann Xinelum, und
bekommt jeden Ausloeser des Katalogs zum Anklicken. Dahinter steht das
Ereignis `xinelum_ausloeser` auf dem Bus von Home Assistant, mit der Kennung
des Geraets und dem Schluessel des Ausloesers (coordinator.py).
"""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.components.device_automation import DEVICE_TRIGGER_BASE_SCHEMA
from homeassistant.components.homeassistant.triggers import event as event_trigger
from homeassistant.const import CONF_DEVICE_ID, CONF_DOMAIN, CONF_PLATFORM, CONF_TYPE
from homeassistant.core import CALLBACK_TYPE, HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.trigger import TriggerActionType, TriggerInfo
from homeassistant.helpers.typing import ConfigType

from .const import AUSLOESER_NOTLISTE, DOMAIN, EREIGNIS_AUSLOESER

TRIGGER_SCHEMA = DEVICE_TRIGGER_BASE_SCHEMA.extend(
    {vol.Required(CONF_TYPE): vol.All(str, vol.Length(min=1, max=48))}
)


def _arten(hass: HomeAssistant, device_id: str) -> list[str]:
    """Die Ausloeser des Katalogs, den das Geraet zuletzt gemeldet hat."""
    geraet = dr.async_get(hass).async_get(device_id)
    if geraet is None:
        return []
    for bereich, eintrag_id in geraet.identifiers:
        if bereich != DOMAIN:
            continue
        eintrag = hass.config_entries.async_get_entry(eintrag_id)
        koordinator = getattr(eintrag, "runtime_data", None) if eintrag else None
        namen = getattr(koordinator, "ausloeser_namen", None) or {}
        return list(namen) or list(AUSLOESER_NOTLISTE)
    return []


async def async_get_triggers(
    hass: HomeAssistant, device_id: str
) -> list[dict[str, Any]]:
    """Ein Trigger je Ausloeser."""
    return [
        {
            CONF_PLATFORM: "device",
            CONF_DOMAIN: DOMAIN,
            CONF_DEVICE_ID: device_id,
            CONF_TYPE: art,
        }
        for art in _arten(hass, device_id)
    ]


async def async_attach_trigger(
    hass: HomeAssistant,
    config: ConfigType,
    action: TriggerActionType,
    trigger_info: TriggerInfo,
) -> CALLBACK_TYPE:
    """Haengt sich an das Ereignis `xinelum_ausloeser` dieses Geraets."""
    ereignis = event_trigger.TRIGGER_SCHEMA(
        {
            event_trigger.CONF_PLATFORM: "event",
            event_trigger.CONF_EVENT_TYPE: EREIGNIS_AUSLOESER,
            event_trigger.CONF_EVENT_DATA: {
                CONF_DEVICE_ID: config[CONF_DEVICE_ID],
                CONF_TYPE: config[CONF_TYPE],
            },
        }
    )
    return await event_trigger.async_attach_trigger(
        hass, ereignis, action, trigger_info, platform_type="device"
    )
