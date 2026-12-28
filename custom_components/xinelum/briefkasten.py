"""Der Briefkasten: die Xinelum-App meldet hinein, Home Assistant fragt nie.

DER HAUPTWEG SEIT 0.2.0. Die App hat Xinelum selbst als Geraet angelegt
(config_flow.py, Einrichtung aus der App) und dabei eine geheime
Webhook-Kennung uebergeben. Ab dann meldet sie an

    POST /api/webhook/<kennung>

vier Arten von Briefen, alle mit `typ`, `version` und `geraet` (der Kennung
des meldenden Geraets, kein Geheimnis):

    zustand    derselbe Stand wie beim Abholen: Freischaltung und Kinozustand.
               Kommt bei jeder Aenderung und alle zwei Minuten als
               Lebenszeichen.
    ausloeser  ein gefeuerter Ausloeser (Filmstart, Pause, Abspann …).
    katalog    die Ausloeser, die es gibt; sie werden die Ereignisarten und
               die Geraetetrigger.
    abmeldung  das meldende Geraet fuehrt das Kino nicht mehr.

Die Antwort auf einen angenommenen Brief ist `{"xinelum": 1}`. Daran erkennt
die App, dass es das Geraet in Home Assistant noch gibt: fuer eine unbekannte
Kennung antwortet Home Assistant absichtlich mit einem leeren 200, damit
niemand Kennungen ausprobieren kann.

STRENG GELESEN. Was nicht in das Schema passt, wird mit 400 abgewiesen, was
zu gross ist mit 413. Unbekannte Felder werden verworfen und nie gespeichert;
ein Filmtitel etwa kaeme nie in eine Entitaet.

NEUSTART. Der letzte Stand liegt im Speicher von Home Assistant, ohne die
Kennung. Nach einem Neustart stehen die Werte sofort wieder da, aber nur,
solange die Lebensfrist noch nicht abgelaufen ist: einen laufenden Film von
gestern behauptet die Integration nicht.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any

from aiohttp import web
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import UpdateFailed
from homeassistant.util import dt as dt_util

from .api import XinelumAntwortUnbrauchbar, deute_stand
from .const import (
    AUSLOESER_FORM,
    BEREICH_HOMEASSISTANT,
    BRIEFKASTEN_GRENZE,
    DOMAIN,
    GERAET_FORM,
    KATALOG_GRENZE,
    LEBENSFRIST,
    NAME_GRENZE,
    SPEICHER_VERSION,
    STAND_VERSION,
)
from .coordinator import XinelumBasis, XinelumConfigEntry
from .modelle import XinelumDaten, XinelumZustand

_LOGGER = logging.getLogger(__name__)

# Die Felder eines Kinozustands, die gespeichert werden. Alles andere, was im
# Brief steht, wird verworfen.
ZUSTANDSFELDER = (
    "kinozustand",
    "kinozustandSchluessel",
    "kinophase",
    "filmLaeuft",
    "bildformat",
    "bildformatSchluessel",
    "spielzeitS",
    "konfidenzProzent",
    "bildsignal",
    "quelle",
    "gemeldetAm",
)

# Ein Zustand wird nicht bei jeder Meldung sofort geschrieben, sondern
# gesammelt: die Spielzeit aendert sich im Sekundentakt.
SPEICHER_VERZOEGERUNG = 10

TYP_ZUSTAND = "zustand"
TYP_AUSLOESER = "ausloeser"
TYP_KATALOG = "katalog"
TYP_ABMELDUNG = "abmeldung"


class BriefUnlesbar(Exception):
    """Der Brief passt nicht in das Schema."""


@dataclass(frozen=True, slots=True)
class Brief:
    """Ein gelesener Brief der App, nur mit bekannten Feldern."""

    typ: str
    geraet: str | None
    freigeschaltet: bool = False
    zustand: XinelumZustand | None = None
    # Der Stand zum Speichern, ohne fremde Felder.
    stand: dict[str, Any] | None = None
    ausloeser: str | None = None
    name: str | None = None
    von: str | None = None
    katalog: dict[str, str] = field(default_factory=dict)


def _schluessel(roh: Any) -> str | None:
    return roh if isinstance(roh, str) and AUSLOESER_FORM.match(roh) else None


def _sauberer_stand(roh: dict[str, Any], freigeschaltet: bool) -> dict[str, Any]:
    zustand = roh.get("zustand")
    return {
        "version": STAND_VERSION,
        "freischaltungen": {BEREICH_HOMEASSISTANT: freigeschaltet},
        "zustand": (
            {k: zustand[k] for k in ZUSTANDSFELDER if k in zustand}
            if freigeschaltet and isinstance(zustand, dict)
            else None
        ),
    }


def lies_katalog(roh: Any) -> dict[str, str]:
    """Liest einen Katalog streng; ein unbrauchbarer Eintrag faellt weg."""
    if not isinstance(roh, list) or len(roh) > KATALOG_GRENZE:
        raise BriefUnlesbar("Der Katalog ist keine Liste oder zu lang")
    namen: dict[str, str] = {}
    for eintrag in roh:
        if not isinstance(eintrag, dict):
            continue
        schluessel = _schluessel(eintrag.get("schluessel"))
        if schluessel is None or schluessel in namen:
            continue
        name = eintrag.get("name")
        gueltig = isinstance(name, str) and 0 < len(name.strip()) <= NAME_GRENZE
        namen[schluessel] = name.strip() if gueltig else schluessel
    return namen


def lies_brief(roh: Any) -> Brief:
    """Liest einen Brief der App. Wirft `BriefUnlesbar`, wenn er nicht passt."""
    if not isinstance(roh, dict) or roh.get("version") != STAND_VERSION:
        raise BriefUnlesbar("Kein Brief in dieser Version")
    roh_geraet = roh.get("geraet")
    geraet = (
        roh_geraet
        if isinstance(roh_geraet, str) and GERAET_FORM.match(roh_geraet)
        else None
    )
    typ = roh.get("typ")
    if typ == TYP_ZUSTAND:
        try:
            zustand, frei = deute_stand(roh)
        except XinelumAntwortUnbrauchbar as fehler:
            raise BriefUnlesbar(str(fehler)) from fehler
        return Brief(
            typ=typ,
            geraet=geraet,
            freigeschaltet=frei,
            zustand=zustand,
            stand=_sauberer_stand(roh, frei),
        )
    if typ == TYP_AUSLOESER:
        ausloeser = roh.get("ausloeser")
        schluessel = (
            _schluessel(ausloeser.get("schluessel"))
            if isinstance(ausloeser, dict)
            else None
        )
        if schluessel is None or not isinstance(ausloeser, dict):
            raise BriefUnlesbar("Der Ausloeser hat keinen lesbaren Schluessel")
        name = ausloeser.get("name")
        return Brief(
            typ=typ,
            geraet=geraet,
            ausloeser=schluessel,
            name=(
                name.strip()
                if isinstance(name, str) and 0 < len(name.strip()) <= NAME_GRENZE
                else None
            ),
            von=_schluessel(ausloeser.get("von")),
        )
    if typ == TYP_KATALOG:
        return Brief(typ=typ, geraet=geraet, katalog=lies_katalog(roh.get("katalog")))
    if typ == TYP_ABMELDUNG:
        return Brief(typ=typ, geraet=geraet)
    raise BriefUnlesbar("Unbekannte Art von Brief")


def _fehler(status: int) -> web.Response:
    """Eine Abweisung ohne Erklaerung, die beim Raten hilft."""
    return web.json_response({"fehler": "unlesbar"}, status=status)


class XinelumBriefkasten(XinelumBasis):
    """Nimmt die Briefe der App an und haelt den Stand."""

    def __init__(self, hass: HomeAssistant, entry: XinelumConfigEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=None,
        )
        self._basis_init({})
        self._speicher: Store[dict[str, Any]] = Store(
            hass, SPEICHER_VERSION, f"{DOMAIN}.{entry.entry_id}"
        )
        self._stand: dict[str, Any] | None = None
        self._empfangen: float | None = None
        self._letztes_geraet: str | None = None
        self._frist_ab: CALLBACK_TYPE | None = None
        # Vor der ersten Meldung weiss die Integration nichts: nicht
        # verfuegbar, nicht „unbekannt“.
        self.last_update_success = False

    @property
    def letzte_meldung_vor_s(self) -> float | None:
        """Wie lange der letzte Brief her ist, fuer die Diagnose."""
        if self._empfangen is None:
            return None
        return round(dt_util.utcnow().timestamp() - self._empfangen, 1)

    # ------------------------------------------------------------ Speicher

    async def lade(self) -> None:
        """Holt Katalog und letzten Stand aus dem Speicher, falls frisch."""
        gemerkt = await self._speicher.async_load()
        if not isinstance(gemerkt, dict):
            return
        katalog = gemerkt.get("katalog")
        if isinstance(katalog, dict):
            liste = [{"schluessel": k, "name": v} for k, v in katalog.items()]
            try:
                self.ausloeser_namen = lies_katalog(liste)
            except BriefUnlesbar:
                self.ausloeser_namen = {}
        stand = gemerkt.get("stand")
        empfangen = gemerkt.get("empfangen")
        if not isinstance(stand, dict) or not isinstance(empfangen, (int, float)):
            return
        alter = dt_util.utcnow().timestamp() - empfangen
        if not 0 <= alter < LEBENSFRIST.total_seconds():
            return
        try:
            brief = lies_brief({**stand, "typ": TYP_ZUSTAND})
        except BriefUnlesbar:
            return
        geraet = gemerkt.get("geraet")
        self._letztes_geraet = geraet if isinstance(geraet, str) else None
        self._empfangen = float(empfangen)
        self._uebernimm_zustand(brief, speichern=False)
        self._starte_frist(LEBENSFRIST - timedelta(seconds=alter))

    def _zum_speichern(self) -> dict[str, Any]:
        return {
            "stand": self._stand,
            "empfangen": self._empfangen,
            "geraet": self._letztes_geraet,
            "katalog": self.ausloeser_namen,
        }

    async def schliesse(self) -> None:
        """Beim Entladen: Frist aus, Stand sofort sichern."""
        if self._frist_ab is not None:
            self._frist_ab()
            self._frist_ab = None
        await self._speicher.async_save(self._zum_speichern())

    async def entferne(self) -> None:
        """Der Eintrag wird geloescht: der Speicher geht mit."""
        await self._speicher.async_remove()

    # --------------------------------------------------------------- Frist

    @callback
    def _starte_frist(self, dauer: timedelta) -> None:
        if self._frist_ab is not None:
            self._frist_ab()
        self._frist_ab = async_call_later(self.hass, dauer, self._frist_abgelaufen)

    @callback
    def _frist_abgelaufen(self, _jetzt: Any) -> None:
        self._frist_ab = None
        self.async_set_update_error(UpdateFailed("Xinelum meldet sich nicht mehr"))

    @callback
    def _lebenszeichen(self, geraet: str | None) -> None:
        self._empfangen = dt_util.utcnow().timestamp()
        if geraet is not None:
            self._letztes_geraet = geraet
        self._starte_frist(LEBENSFRIST)

    # ---------------------------------------------------------------- Post

    async def bei_post(
        self, hass: HomeAssistant, webhook_id: str, request: web.Request
    ) -> web.Response:
        """Ein Brief der App. Die Kennung steht nie in einer Meldung."""
        if (
            request.content_length is not None
            and request.content_length > BRIEFKASTEN_GRENZE
        ):
            return _fehler(413)
        rumpf = await request.content.read(BRIEFKASTEN_GRENZE + 1)
        if len(rumpf) > BRIEFKASTEN_GRENZE:
            return _fehler(413)
        try:
            brief = lies_brief(json.loads(rumpf))
        except (ValueError, BriefUnlesbar) as fehler:
            _LOGGER.debug("Unlesbarer Brief abgewiesen: %s", fehler)
            return _fehler(400)
        await self._verarbeite(brief)
        return web.json_response({"xinelum": 1})

    async def _verarbeite(self, brief: Brief) -> None:
        if brief.typ == TYP_ZUSTAND:
            self._lebenszeichen(brief.geraet)
            self._uebernimm_zustand(brief, speichern=True)
        elif brief.typ == TYP_AUSLOESER:
            self._lebenszeichen(brief.geraet)
            # Ohne Freischaltung kein Ausloeser, auch wenn einer kaeme.
            if self.last_update_success and self.data is not None:
                self.melde_ausloeser(brief.ausloeser or "", brief.von, brief.name)
        elif brief.typ == TYP_KATALOG:
            self._lebenszeichen(brief.geraet)
            if brief.katalog and brief.katalog != self.ausloeser_namen:
                # Die Ereignisarten stehen beim Einrichten fest; ein neuer
                # Katalog heisst einmal neu laden.
                self.ausloeser_namen = brief.katalog
                await self._speicher.async_save(self._zum_speichern())
                self.hass.config_entries.async_schedule_reload(
                    self.config_entry.entry_id
                )
        elif brief.typ == TYP_ABMELDUNG:
            # Nur das Geraet, das zuletzt gemeldet hat, darf abmelden. Beim
            # Fuehrungswechsel meldet das neue Geraet oft schon, bevor die
            # Abmeldung des alten ankommt.
            if brief.geraet is None or brief.geraet != self._letztes_geraet:
                return
            if self._frist_ab is not None:
                self._frist_ab()
                self._frist_ab = None
            self._stand = None
            await self._speicher.async_save(self._zum_speichern())
            self.async_set_update_error(UpdateFailed("Xinelum hat sich abgemeldet"))

    @callback
    def _uebernimm_zustand(self, brief: Brief, *, speichern: bool) -> None:
        self._stand = brief.stand
        if speichern:
            self._speicher.async_delay_save(self._zum_speichern, SPEICHER_VERZOEGERUNG)
        if not brief.freigeschaltet or brief.zustand is None:
            self._melde_fehlende_freischaltung()
            self.async_set_update_error(
                UpdateFailed(
                    "Diese Xinelum-App hat die Anbindung nicht mehr freigeschaltet"
                )
            )
            return
        self._raeume_freischaltungs_hinweis_weg()
        self.async_set_updated_data(
            XinelumDaten(zustand=brief.zustand, freigeschaltet=True)
        )

    async def _async_update_data(self) -> XinelumDaten:
        """Gefragt wird nie; ein Neuladen von Hand liefert den letzten Stand."""
        if self.data is None or not self.last_update_success:
            raise UpdateFailed("Xinelum hat sich noch nicht gemeldet")
        return self.data
