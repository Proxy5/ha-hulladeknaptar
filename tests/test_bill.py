"""The bill: reading it, the coming one, and the upload. Every bill here is made up."""

from contextlib import contextmanager
from datetime import date
from unittest.mock import patch

from pypdf import PdfWriter
import pytest

from custom_components.hulladeknaptar.bill import Bill, BillError, add_bill, parse_bill, read_pdf, summary
from custom_components.hulladeknaptar.coordinator import async_load_bills, async_save_bills
from homeassistant.helpers import entity_registry as er

FILE_ID = "0b0e4d3c-3c0b-4e0e-9b0a-000000000001"
TEXT = """
Minta Márta
Szolgáltató neve: MOHU MOL Hulladékgazdálkodási Zrt.
Elszámolt időszak: 2026.10.01-2026.12.31.
\u00a0
Fizetendő összeg: 6 191 Ft
Fizetési határidő: 2027.02.07.
  -    ebben az elszámolási időszakban: 687           Ft
Felhasználási hely címe: 9999
Egyfalva, Minta utca 1
Hulladékgazdálkodási közszolgáltatási számla
Számla sorszáma: 100000001
Számla sorszáma: 100000001 Teljesítés kelte: 2027.02.07
Fizetési mód: Átutalás Számla kelte: 2027.01.19
Bruttó díj
(Ft)
Rezsicsökkentéssel érintett díjak
Ürítési díjak
Hulladékkezelési díj 120 L 13 Darab 375,00 Ft/Darab 4 875,00 27 1 316,25 6 191,25
Kerekítés 0,00 -0,25 -0,25
Bruttó számlaérték összesen* 4 875,00 1 316,00 6 191,00
Fizetendő összeg 6 191,00
"""
CALENDAR = "2026. évi hulladéknaptár- Egyfalva\nVegyes hulladékgyűjtési nap: KEDD\n"
BILL = parse_bill(TEXT, "Egyfalva")


def _bill(start, end, **more):
    data = {**BILL.as_dict(), "start": start, "end": end, **more}
    return Bill.from_dict(data)


def test_parse():
    assert Bill(
        start=date(2026, 10, 1), end=date(2026, 12, 31), issued=date(2027, 1, 19), due=date(2027, 2, 7),
        litres=120, count=13, unit_price="375.00", vat=27, gross=6191, payable=6191, savings=687,
    ) == BILL  # fmt: skip
    with_calendar = parse_bill(TEXT + CALENDAR, "Egyfalva")
    assert (with_calendar.calendar_year, with_calendar.weekday) == (2026, 1)
    assert Bill.from_dict(with_calendar.as_dict()) == with_calendar


def test_no_personal_data():
    saved = str(BILL.as_dict())
    assert not any(text in saved for text in ("Minta", "9999", "100000001"))


ITEM = "Hulladékkezelési díj 120 L 13 Darab"


@pytest.mark.parametrize(
    ("old", "new", "key"),
    [
        ("MOHU MOL", "Másik", "bill_other"),
        ("Egyfalva", "Kétfalva", "bill_town"),
        ("Számla sorszáma: 100000001 Telj", "Számla sorszáma: 100000002 Telj", "bill_unknown"),
        ("Elszámolt időszak", "Időszak", "bill_unknown"),
        ("2026.10.01", "2026.13.01", "bill_unknown"),
        ("Kerekítés", "Késedelmi kamat", "bill_items"),
        ("Ürítési díjak\n", "Ürítési díjak\nEseti díj 1 Darab\n", "bill_items"),
        (ITEM, ITEM.replace("13", "26"), "bill_items"),
        (ITEM, ITEM.replace("13", "12"), "bill_sums"),
        ("1 316,00 6 191,00", "1 316,00 6 291,00", "bill_sums"),
    ],
)
def test_refused(old, new, key):
    assert old in TEXT
    with pytest.raises(BillError) as err:
        parse_bill(TEXT.replace(old, new), "Egyfalva")
    assert err.value.key == key


def test_pdf(tmp_path):
    broken = tmp_path / "broken.pdf"
    broken.write_bytes(b"%PDF-1.7 not really")
    with pytest.raises(BillError, match="bill_not_pdf"):
        read_pdf(broken, "Egyfalva")
    empty = tmp_path / "empty.pdf"  # as a scanned picture: no text
    writer = PdfWriter()
    writer.add_blank_page(100, 100)
    writer.write(empty)
    with pytest.raises(BillError, match="bill_other"):
        read_pdf(empty, "Egyfalva")


def test_add():
    earlier, corrected = _bill("2026-07-01", "2026-09-30"), _bill("2026-10-01", "2026-12-31", count=12)
    assert add_bill([BILL], earlier) == [earlier, BILL]
    assert add_bill([earlier, BILL], corrected) == [earlier, corrected]


def test_summary():
    days = {"vegyes": [date(2027, 1, 5), date(2027, 1, 12), date(2027, 4, 6)]}
    assert summary([], days, date(2027, 1, 5)) is None
    found = summary([BILL], days, date(2027, 1, 5))
    # Today's collection is not done yet; without the calendar of 2026 its count is not known
    assert found["period"] == {"from": "2027-01-01", "to": "2027-03-31", "count": 2, "expected": 953, "done": 0}
    assert found["waiting"] == []
    assert found["last_bill"]["calendar_count"] is None
    found = summary([BILL], days, date(2027, 4, 7))
    assert found["period"] == {"from": "2027-04-01", "to": "2027-06-30", "count": 1, "expected": 476, "done": 1}
    assert found["waiting"] == [{"from": "2027-01-01", "to": "2027-03-31", "count": 2, "expected": 953}]
    assert summary([BILL], days, date(2028, 1, 2))["period"]["expected"] is None


def test_summary_uses_the_weekday_on_the_bill():
    """For the last quarter when the calendar of that year is gone."""
    before = _bill("2026-07-01", "2026-09-30", calendar_year=2026, weekday=1)
    found = summary([before], {"vegyes": [date(2027, 1, 5)]}, date(2027, 1, 10))
    assert found["last_bill"]["calendar_count"] == 13
    assert found["waiting"] == [{"from": "2026-10-01", "to": "2026-12-31", "count": 13, "expected": 6191}]
    # The provider's own calendar comes first
    found = summary([before], {"vegyes": [date(2026, 10, 6)]}, date(2026, 12, 1))
    assert found["period"]["count"] == 1


def test_new_price():
    found = summary([_bill("2026-07-01", "2026-09-30", unit_price="350.00"), BILL], {}, date(2027, 1, 5))
    assert (found["previous_unit_price"], found["unit_price"]) == (350, 375)
    assert summary([_bill("2026-07-01", "2026-09-30"), BILL], {}, date(2027, 1, 5))["previous_unit_price"] is None


@pytest.fixture
def upload(tmp_path):
    """A file that Home Assistant has received; its text is what the test puts there."""
    text = {"text": TEXT}

    @contextmanager
    def process(hass, file_id):
        if file_id != FILE_ID:
            raise ValueError("File does not exist")
        yield tmp_path / "bill.pdf"

    flow = "custom_components.hulladeknaptar.config_flow"
    with (
        patch(f"{flow}.process_uploaded_file", process),
        patch(f"{flow}.read_pdf", lambda path, town: parse_bill(text["text"], town)),
    ):
        yield text


def _sensor(hass):
    return er.async_get(hass).async_get_entity_id("sensor", "hulladeknaptar", "egy_bill")


async def test_upload_and_delete(hass, source, entry, freezer, upload):
    freezer.move_to("2027-01-06 12:00:00+01:00")
    assert await hass.config_entries.async_setup(entry.entry_id)
    assert _sensor(hass) is None
    options = hass.config_entries.options
    result = await options.async_init(entry.entry_id)
    assert result["menu_options"] == ["reminders", "bill"]
    flow = result["flow_id"]
    result = await options.async_configure(flow, {"next_step_id": "bill"})
    result = await options.async_configure(flow, {"bill": FILE_ID.replace("1", "2")})
    assert result["errors"] == {"bill": "upload_failed"}
    upload["text"] = TEXT.replace("Egyfalva", "Kétfalva")
    result = await options.async_configure(flow, {"bill": FILE_ID})
    assert result["errors"] == {"bill": "bill_town"}
    upload["text"] = TEXT
    result = await options.async_configure(flow, {"bill": FILE_ID})
    assert result["step_id"] == "confirm"
    assert result["description_placeholders"]["gross"] == "6\u00a0191\u00a0Ft"
    assert await async_load_bills(hass, "egy") == []  # not before it is confirmed
    result = await options.async_configure(flow, {})
    assert result["menu_options"] == ["bill", "finish"]
    await hass.async_block_till_done()
    result = await options.async_configure(flow, {"next_step_id": "finish"})
    assert result["reason"] == "bills_saved"

    state = hass.states.get(_sensor(hass))
    assert state.state == "1429"  # three collections in the first quarter of the made-up calendar
    assert state.attributes["period"]["done"] == 1
    assert state.attributes["last_bill"]["gross"] == 6191

    result = await options.async_init(entry.entry_id)
    assert result["menu_options"] == ["reminders", "bill", "delete_bills"]
    await options.async_configure(result["flow_id"], {"next_step_id": "delete_bills"})
    result = await options.async_configure(result["flow_id"], {"bills": ["2026-10-01"]})
    assert result["reason"] == "bills_deleted"
    await hass.async_block_till_done()
    assert _sensor(hass) is None


async def test_removed_with_the_place(hass, source, entry, freezer, hass_storage):
    freezer.move_to("2027-01-06 12:00:00+01:00")
    await async_save_bills(hass, "egy", [BILL])
    assert await hass.config_entries.async_setup(entry.entry_id)
    assert "hulladeknaptar.egy.bills" in hass_storage
    await hass.config_entries.async_remove(entry.entry_id)
    assert not [key for key in hass_storage if key.startswith("hulladeknaptar")]


async def test_last_year_is_kept(hass, source, entry, freezer):
    """The bill of the last quarter comes in January."""
    freezer.move_to("2027-12-30 12:00:00+01:00")
    assert await hass.config_entries.async_setup(entry.entry_id)
    freezer.move_to("2028-01-02 12:00:00+01:00")
    await entry.runtime_data.async_refresh()
    assert date(2027, 1, 5) in entry.runtime_data.data["vegyes"]
    freezer.move_to("2029-01-02 12:00:00+01:00")
    source.get("https://ugyfelszolgalat-vertikalgroup.hu/media/hulladeknaptar/data-2029.json", status=404)
    await entry.runtime_data.async_refresh()
    assert not entry.runtime_data.data["vegyes"]
