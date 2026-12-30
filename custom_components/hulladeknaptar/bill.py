"""The provider's bill: reading its PDF, and what the coming one will be.

Strict on purpose: a bill that is not understood, or whose sums do not add up, is refused. Nothing is guessed. The name, the
address and the customer numbers on the bill are never kept.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
import re
from typing import Any

from .schedule import Days

MAX_BYTES = 10 * 1024 * 1024
MAX_PAGES = 30
WEEKDAYS = ["HÉTFŐ", "KEDD", "SZERDA", "CSÜTÖRTÖK", "PÉNTEK", "SZOMBAT", "VASÁRNAP"]


class BillError(Exception):
    """The bill is refused. `key` is the message in the translations."""

    def __init__(self, key: str) -> None:
        """Keep the key; the text of the bill never gets into a message."""
        super().__init__(key)
        self.key = key


@dataclass(frozen=True, slots=True)
class Bill:
    """What is kept of a bill. Whole forints, except the unit price: that is the printed decimal, without VAT."""

    start: date
    end: date
    issued: date
    due: date
    litres: int
    count: int
    unit_price: str
    vat: int
    gross: int
    payable: int
    savings: int | None = None
    # From the yearly calendar that is sent with one of the bills: every `weekday` of `calendar_year` is a collection
    calendar_year: int | None = None
    weekday: int | None = None

    def as_dict(self) -> dict[str, Any]:
        """For the storage."""
        return {k: v.isoformat() if isinstance(v, date) else v for k, v in asdict(self).items()}

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Bill:
        """From the storage."""
        return cls(**{k: date.fromisoformat(v) if k in ("start", "end", "issued", "due") else v for k, v in data.items()})


def read_pdf(path: Path, town: str) -> Bill:
    """Read a bill from its PDF. Slow: not for the event loop."""
    from pypdf import PdfReader  # noqa: PLC0415 - only needed when a bill is uploaded

    try:
        if path.stat().st_size > MAX_BYTES:
            raise BillError("bill_not_pdf")
        reader = PdfReader(path)
        if len(reader.pages) > MAX_PAGES:
            raise BillError("bill_not_pdf")
        text = "\n".join(page.extract_text() for page in reader.pages)
    except BillError:
        raise
    except Exception as err:  # a damaged file can fail in any way
        raise BillError("bill_not_pdf") from err
    return parse_bill(text, town)


DAY = r"(\d{4}\.\d{2}\.\d{2})"
MONEY = r"(-?\d{1,3}(?: ?\d{3})*,\d{2})"
FORINT = r"(-?\d{1,3}(?: ?\d{3})*) ?Ft"
ITEM = re.compile(rf"Hulladékkezelési díj (\d+) L (\d+) Darab {MONEY} Ft/Darab {MONEY} (\d+) {MONEY} {MONEY}")
ROUNDING = re.compile(rf"Kerekítés {MONEY} {MONEY} {MONEY}")
TOTAL = re.compile(rf"Bruttó számlaérték összesen\* {MONEY} {MONEY} {MONEY}")
HEADINGS = {"Rezsicsökkentéssel érintett díjak", "Ürítési díjak"}


def _date(text: str) -> date:
    try:
        return date.fromisoformat(text.replace(".", "-"))
    except ValueError as err:
        raise BillError("bill_unknown") from err


def _money(text: str) -> Decimal:
    return Decimal(text.replace(" ", "").replace(",", "."))


def _forint(amount: Decimal) -> int:
    return int(amount.quantize(Decimal(1), ROUND_HALF_UP))


def _sums(count: int, price: Decimal, vat: int) -> tuple[Decimal, Decimal, Decimal]:
    """Net, VAT and gross, before the rounding to whole forints."""
    net = count * price
    tax = (net * vat / 100).quantize(Decimal("0.01"), ROUND_HALF_UP)
    return net, tax, net + tax


def parse_bill(text: str, town: str) -> Bill:
    """Read the text of a bill of this town."""
    lines = [line for raw in text.splitlines() if (line := " ".join(raw.split()))]
    if "Hulladékgazdálkodási közszolgáltatási számla" not in lines or not any("MOHU MOL" in line for line in lines):
        raise BillError("bill_other")

    def find(pattern: str) -> re.Match[str] | None:
        return next((m for line in lines if (m := re.search(pattern, line))), None)

    def need(pattern: str) -> re.Match[str]:
        if not (found := find(pattern)):
            raise BillError("bill_unknown")
        return found

    if len({m[1] for line in lines for m in re.finditer(r"Számla sorszáma: (\S+)", line)}) != 1:
        raise BillError("bill_unknown")
    place = next((i for i, line in enumerate(lines) if line.startswith("Felhasználási hely címe:")), None)
    if place is None or place + 1 >= len(lines):
        raise BillError("bill_unknown")
    if lines[place + 1].split(",")[0].casefold() != town.casefold():
        raise BillError("bill_town")

    # The rows between the head of the table and the total: exactly one kind of bin, and its rounding
    totals = [i for i, line in enumerate(lines) if TOTAL.fullmatch(line)]
    heads = [i for i, line in enumerate(lines) if line == "Rezsicsökkentéssel érintett díjak"]
    if len(totals) != 1 or len(heads) != 1 or heads[0] > totals[0]:
        raise BillError("bill_unknown")
    rows = [line for line in lines[heads[0] : totals[0]] if line not in HEADINGS]
    items = [m for row in rows if (m := ITEM.fullmatch(row))]
    roundings = [m for row in rows if (m := ROUNDING.fullmatch(row))]
    if len(items) != 1 or len(roundings) > 1 or len(items) + len(roundings) != len(rows):
        raise BillError("bill_items")

    item, total = items[0], TOTAL.fullmatch(lines[totals[0]])
    assert total
    count, price, vat = int(item[2]), _money(item[3]), int(item[5])
    period = need(rf"Elszámolt időszak: {DAY}-{DAY}")
    start, end = _date(period[1]), _date(period[2])
    if not start <= end <= start + timedelta(days=366):
        raise BillError("bill_unknown")
    if count > (end - start).days // 7 + 1:  # several bins, or several collections a week
        raise BillError("bill_items")
    sums = _sums(count, price, vat)
    if (_money(item[4]), _money(item[6]), _money(item[7])) != sums or _money(total[3]) != _forint(sums[2]):
        raise BillError("bill_sums")

    savings = find(rf"ebben az elszámolási időszakban: {FORINT}")
    year = find(r"(\d{4})\. évi hulladéknaptár")
    weekday = find(rf"Vegyes hulladékgyűjtési nap: ({'|'.join(WEEKDAYS)})$")
    calendar = (int(year[1]), WEEKDAYS.index(weekday[1])) if year and weekday else (None, None)
    return Bill(
        start=start,
        end=end,
        issued=_date(need(rf"Számla kelte: {DAY}")[1]),
        due=_date(need(rf"Fizetési határidő: {DAY}")[1]),
        litres=int(item[1]),
        count=count,
        unit_price=str(price),
        vat=vat,
        gross=_forint(sums[2]),
        payable=int(need(rf"Fizetendő összeg: {FORINT}")[1].replace(" ", "")),
        savings=int(savings[1].replace(" ", "")) if savings else None,
        calendar_year=calendar[0],
        weekday=calendar[1],
    )


def add_bill(bills: Iterable[Bill], bill: Bill) -> list[Bill]:
    """The bills by period. One of the same period is replaced."""
    return sorted([b for b in bills if b.start != bill.start] + [bill], key=lambda b: b.start)


def _quarter_end(day: date) -> date:
    month = (day.month - 1) // 3 * 3 + 3
    return (date(day.year, month, 28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)


def summary(bills: list[Bill], days: Days, today: date) -> dict[str, Any] | None:
    """The period of today, the finished ones without a bill, and the known bills. None without a bill.

    The bills are for calendar quarters, for every collection of general waste in them.
    """
    if not bills:
        return None
    last, before = bills[-1], bills[-2] if len(bills) > 1 else None
    general = set(days.get("vegyes", []))
    known = {d.year for d in general}
    for bill in bills:
        if bill.calendar_year and bill.weekday is not None and bill.calendar_year not in known:
            first = date(bill.calendar_year, 1, 1)
            every = (first + timedelta(days=(bill.weekday - first.weekday()) % 7 + 7 * week) for week in range(53))
            general |= {d for d in every if d.year == bill.calendar_year}
            known.add(bill.calendar_year)

    def between(start: date, end: date) -> int | None:
        """Collections in a period; None when the calendar of that year is not known."""
        return sum(start <= d <= end for d in general) if start.year in known and end.year in known else None

    def period(start: date, end: date) -> dict[str, Any]:
        count = between(start, end)
        expected = None if count is None else _forint(_sums(count, Decimal(last.unit_price), last.vat)[2])
        return {"from": start.isoformat(), "to": end.isoformat(), "count": count, "expected": expected}

    waiting = []
    start = last.end + timedelta(days=1)
    while (end := _quarter_end(start)) < today:
        waiting.append(period(start, end))
        start = end + timedelta(days=1)
    current = None
    if start <= today:
        current = period(start, end)
        current["done"] = None if current["count"] is None else between(start, today - timedelta(days=1)) or 0
    shown = [
        {
            "from": b.start.isoformat(),
            "to": b.end.isoformat(),
            "count": b.count,
            "calendar_count": between(b.start, b.end),
            "gross": b.gross,
            "payable": b.payable,
            "due": b.due.isoformat(),
            "savings": b.savings,
        }
        for b in bills[-8:]
    ]
    return {
        "period": current,
        "waiting": waiting[-4:],
        "last_bill": shown[-1],
        "bills": shown,
        "litres": last.litres,
        "unit_price": float(last.unit_price),
        "previous_unit_price": float(before.unit_price)
        if before and Decimal(before.unit_price) != Decimal(last.unit_price)
        else None,
    }
