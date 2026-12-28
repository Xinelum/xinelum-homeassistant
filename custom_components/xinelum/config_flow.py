"""Der Einrichtungsdialog.

SEIT 0.2.0 LEGT DIE APP XINELUM AN. Die Xinelum-App startet diesen Dialog
mit ihrem Zugang ueber die Schnittstelle von Home Assistant
(`POST /api/config/config_entries/flow`, Handler `xinelum`) und schickt im
Schritt `user` ihre Daten: eine selbst gewuerfelte, geheime Webhook-Kennung,
ihre Kennung im Haushalt, den Namen und ihre Version. Daraus entsteht ein
Eintrag mit Briefkasten (briefkasten.py). Dieselbe App nur einmal: die
unique_id ist ihre Kennung; legt sie neu an, gilt ihr neuer Briefkasten.

Ein Mensch, der „Integration hinzufuegen“ waehlt, sieht kein Feld, nur den
Satz, dass er Home Assistant in der Xinelum-App verbinden soll. Ein Fund im
Heimnetz fragt nie mehr ungefragt.

DER ALTE WEG (bis 0.1.0, heute nur noch im Reauth): ein Feld fuer eine
Webadresse, so wie die App sie im Tab Automation unter
„Fernstart per Webadresse“ zum Kopieren anbietet
(http://<geraet>:47474/xinelum/<schluessel>/starten).
Daraus kommen Adresse, Port und Schluessel; tippen muss niemand etwas.

Die wichtigste Aufgabe dieses Dialogs ist das ERKLAEREN, wenn es nicht klappt:

    adresse_unlesbar      Das ist keine Webadresse von Xinelum.
    nicht_erreichbar      Unter der Adresse antwortet nichts.
    abgelehnt             Xinelum antwortet, nimmt den Schluessel aber nicht.
    ruht                  Xinelum laeuft, fuehrt das Kino aber auf einem anderen Geraet.
    nicht_freigeschaltet  Xinelum antwortet, aber der Kauf fehlt.
    unbekannte_antwort    Da antwortet etwas, aber es ist kein Xinelum.

„nicht_freigeschaltet“ wird der haeufigste Fall sein. Die Integration ist frei
herunterladbar, der Kauf sitzt in der App: die „Erweiterte
Smarthome-Anbindung“ oder ein aktives Xinelum+. Dieser Fall verdient den
besten Text der ganzen Integration. Er steht in `translations/`.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST, CONF_PORT, CONF_TOKEN
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo

from .api import (
    XinelumAbgelehnt,
    XinelumAntwortUnbrauchbar,
    XinelumClient,
    XinelumNichtErreichbar,
    XinelumNichtFreigeschaltet,
    XinelumRuht,
    baue_basis,
)
from .const import (
    CONF_ADRESSE,
    CONF_APP_VERSION,
    CONF_GERAETENAME,
    CONF_KENNUNG,
    CONF_MODUS,
    CONF_WEBHOOK_ID,
    DOMAIN,
    GERAETENAME_GRENZE,
    KENNUNG_FORM,
    MODUS_APP,
    STANDARD_PORT,
    VERSION_GRENZE,
    WEBHOOK_FORM,
    instanzkennung,
    lies_adresse,
)

_LOGGER = logging.getLogger(__name__)

FEHLER_ADRESSE_UNLESBAR = "adresse_unlesbar"
FEHLER_NICHT_ERREICHBAR = "nicht_erreichbar"
FEHLER_ABGELEHNT = "abgelehnt"
FEHLER_RUHT = "ruht"
FEHLER_NICHT_FREIGESCHALTET = "nicht_freigeschaltet"
FEHLER_UNBEKANNTE_ANTWORT = "unbekannte_antwort"

SCHEMA_ADRESSE = vol.Schema({vol.Required(CONF_ADRESSE): str})
# Kein sichtbares Feld. Die App schickt ihre Daten trotzdem in diesem Schritt;
# `ALLOW_EXTRA` laesst sie durch, geprueft wird in `lies_app_daten`.
SCHEMA_AUS_DER_APP = vol.Schema({}, extra=vol.ALLOW_EXTRA)

ABBRUCH_IN_DER_APP = "in_der_app"
ABBRUCH_APP_DATEN_UNLESBAR = "app_daten_unlesbar"


def lies_app_daten(eingabe: dict[str, Any]) -> dict[str, Any] | None:
    """Die Daten der App, streng; unbekannte Felder fallen weg."""
    webhook_id = eingabe.get(CONF_WEBHOOK_ID)
    kennung = eingabe.get(CONF_KENNUNG)
    name = eingabe.get(CONF_GERAETENAME, "Xinelum")
    version = eingabe.get(CONF_APP_VERSION, "")
    if not isinstance(webhook_id, str) or not WEBHOOK_FORM.match(webhook_id):
        return None
    if not isinstance(kennung, str) or not KENNUNG_FORM.match(kennung):
        return None
    if not isinstance(name, str) or not 0 < len(name.strip()) <= GERAETENAME_GRENZE:
        return None
    if not isinstance(version, str) or len(version) > VERSION_GRENZE:
        return None
    return {
        CONF_MODUS: MODUS_APP,
        CONF_WEBHOOK_ID: webhook_id,
        CONF_KENNUNG: kennung,
        CONF_GERAETENAME: name.strip(),
        CONF_APP_VERSION: version,
    }


class XinelumConfigFlow(ConfigFlow, domain=DOMAIN):
    """Fuehrt durch die Einrichtung."""

    # 2 seit dem 19.10.2026: Webadresse aus der App statt Adresse und Kennung.
    VERSION = 2

    async def _pruefe(self, daten: dict[str, Any]) -> str | None:
        """Baut die Verbindung testweise auf.

        Antwortet mit dem Fehlerschluessel oder None, wenn alles stimmt.
        """
        client = XinelumClient(
            async_get_clientsession(self.hass),
            baue_basis(daten[CONF_HOST], daten[CONF_PORT]),
            daten[CONF_TOKEN],
        )
        try:
            await client.pruefe_einrichtung()
        except XinelumNichtErreichbar:
            return FEHLER_NICHT_ERREICHBAR
        except XinelumAbgelehnt:
            return FEHLER_ABGELEHNT
        except XinelumRuht:
            return FEHLER_RUHT
        except XinelumNichtFreigeschaltet:
            return FEHLER_NICHT_FREIGESCHALTET
        except XinelumAntwortUnbrauchbar:
            return FEHLER_UNBEKANNTE_ANTWORT
        return None

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Von der App gestartet: ihre Daten. Von Hand: nur der Satz."""
        if user_input is None:
            return self.async_show_form(step_id="user", data_schema=SCHEMA_AUS_DER_APP)
        if not user_input:
            # Ein Mensch hat abgeschickt. Verbunden wird in der App.
            return self.async_abort(reason=ABBRUCH_IN_DER_APP)
        daten = lies_app_daten(user_input)
        if daten is None:
            return self.async_abort(reason=ABBRUCH_APP_DATEN_UNLESBAR)
        await self.async_set_unique_id(daten[CONF_KENNUNG])
        self._abort_if_unique_id_configured(
            updates={
                CONF_WEBHOOK_ID: daten[CONF_WEBHOOK_ID],
                CONF_GERAETENAME: daten[CONF_GERAETENAME],
                CONF_APP_VERSION: daten[CONF_APP_VERSION],
            }
        )
        return self.async_create_entry(title=daten[CONF_GERAETENAME], data=daten)

    # ------------------------------------------------------------ Discovery

    async def async_step_zeroconf(
        self, discovery_info: ZeroconfServiceInfo
    ) -> ConfigFlowResult:
        """Xinelum hat sich im Heimnetz gemeldet (alter Weg).

        Die App meldet sich als `_xinelum-ha._tcp`, solange der Fernstart
        per Webadresse an ist und das Geraet das Kino fuehrt. Im TXT steht `id`,
        die Kennung des Haushalts (aus dem Schluessel gerechnet, ohne ihn zu
        verraten). Kennt ein alter Eintrag sie, bekommt er die neue Adresse.
        """
        host = str(discovery_info.ip_address)
        port = discovery_info.port or STANDARD_PORT
        kennung = discovery_info.properties.get("id") or f"{host}:{port}"

        await self.async_set_unique_id(kennung)
        self._abort_if_unique_id_configured(updates={CONF_HOST: host, CONF_PORT: port})

        # Seit 0.2.0 legt die App Xinelum an. Ein Fund im Heimnetz merkt nur
        # die neue Adresse eines alten Eintrags (oben) und fragt nie
        # ungefragt nach einer Webadresse.
        return self.async_abort(reason=ABBRUCH_IN_DER_APP)

    # --------------------------------------------------------------- Reauth

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Das Tor nimmt den Schluessel nicht mehr (erneuert in der App)."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Eine neue Webadresse entgegennehmen und pruefen."""
        eintrag = self._get_reauth_entry()
        fehler: dict[str, str] = {}
        if user_input is not None:
            gelesen = lies_adresse(user_input[CONF_ADRESSE])
            if gelesen is None:
                fehler["base"] = FEHLER_ADRESSE_UNLESBAR
            else:
                host, port, token = gelesen
                neu = {CONF_TOKEN: token}
                if host is not None and port is not None:
                    neu |= {CONF_HOST: host, CONF_PORT: port}
                grund = await self._pruefe({**eintrag.data, **neu})
                if grund is None:
                    return self.async_update_reload_and_abort(
                        eintrag,
                        unique_id=instanzkennung(token),
                        data_updates=neu,
                    )
                fehler["base"] = grund

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=SCHEMA_ADRESSE,
            errors=fehler,
            description_placeholders={"host": eintrag.data.get(CONF_HOST, "")},
        )
