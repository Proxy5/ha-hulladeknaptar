"""The collections as all-day events."""

from __future__ import annotations

from datetime import datetime, timedelta

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .coordinator import HulladekConfigEntry
from .entity import HulladekEntity
from .reminder import TEXT
from .schedule import Pickup, pickups

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant, entry: HulladekConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add the calendar."""
    async_add_entities([HulladekCalendar(entry.runtime_data, "collections")])


class HulladekCalendar(HulladekEntity, CalendarEntity):
    """All the known days."""

    def _event(self, pickup: Pickup) -> CalendarEvent:
        text = TEXT["hu" if self.hass.config.language.startswith("hu") else "en"]
        kinds = ", ".join(text[k] for k in pickup.kinds)
        return CalendarEvent(start=pickup.day, end=pickup.day + timedelta(days=1), summary=kinds[0].upper() + kinds[1:])

    @property
    def event(self) -> CalendarEvent | None:
        """The current or the next one."""
        pickup = self.coordinator.next_pickup
        return self._event(pickup) if pickup else None

    async def async_get_events(self, hass: HomeAssistant, start_date: datetime, end_date: datetime) -> list[CalendarEvent]:
        """The events that touch the interval."""
        start, end = dt_util.as_local(start_date), dt_util.as_local(end_date)
        until = end.date() if end.time() == datetime.min.time() else end.date() + timedelta(days=1)
        return [self._event(p) for p in pickups(self.coordinator.data, start.date(), until)]
