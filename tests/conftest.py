"""A made-up calendar in the provider's format."""

from http import HTTPStatus
from unittest.mock import patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.hulladeknaptar.const import DEFAULT_OPTIONS, DOMAIN, URL

DATA = {
    "year": 2027,
    "towns": [
        {"n": "Egyfalva", "s": 0},
        {"n": "Utcás", "u": [["Fő utca", [1]], ["Tó utca", [0, 1]], *([f"{n}. utca", [0]] for n in range(1, 6))]},
    ],
    "sch": [
        {"k": "Falu", "d": {"v": [105, 112, 119], "s": [105, 122], "z": [305], "f": [108]}},
        {"k": "Társasházak", "d": {"v": [104, 107], "s": [], "z": [], "f": []}},
    ],
}


@pytest.fixture(autouse=True)
def _integration(enable_custom_integrations):
    """Load the integration; the frontend itself is not needed."""
    with patch("custom_components.hulladeknaptar.add_extra_js_url") as add:
        yield add


@pytest.fixture(autouse=True)
async def _hass(hass):
    await hass.config.async_set_time_zone("Europe/Budapest")
    hass.config.components.add("frontend")


@pytest.fixture
def source(aioclient_mock):
    """The provider's site: only the file of 2027."""
    for year in (2026, 2028):
        aioclient_mock.get(URL.format(year=year), status=HTTPStatus.NOT_FOUND)
    aioclient_mock.get(URL.format(year=2027), json=DATA)
    return aioclient_mock


@pytest.fixture
def entry(hass):
    """A place in the village."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Egyfalva",
        data={"town": "Egyfalva", "street": None, "district": None},
        options=DEFAULT_OPTIONS,
        entry_id="egy",
    )
    entry.add_to_hass(hass)
    return entry
