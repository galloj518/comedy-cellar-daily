from __future__ import annotations

import json
import re
import urllib.request
from datetime import date, datetime
from pathlib import Path

from ticketresell.models import DiscoveredPresale, DiscoverySource


MONTH_PATTERN = (
    r"(January|February|March|April|May|June|July|August|September|October|November|December)"
    r"\s+\d{1,2}(?:,\s*\d{4})?"
)
PRICE_PATTERN = r"\$(\d{2,4})(?:\.\d{2})?"

LABEL_PATTERNS = {
    "artist presale": r"artist presale",
    "venue presale": r"venue presale",
    "american express presale": r"american express|amex presale",
    "chase presale": r"chase presale",
    "spotify presale": r"spotify presale",
    "live nation presale": r"live nation presale",
    "fan club presale": r"fan club presale",
    "public onsale": r"public on.?sale|general on.?sale",
}


def load_sources(path: Path) -> list[DiscoverySource]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    return [
        DiscoverySource(
            id=item["id"],
            name=item["name"],
            location=item["location"],
            source_type=item["source_type"],
            borough=item["borough"],
            venue=item["venue"],
            defaults=item["defaults"],
        )
        for item in payload["sources"]
    ]


def discover_public_presales(
    sources: list[DiscoverySource],
    *,
    base_dir: Path,
    as_of: date | None = None,
) -> list[DiscoveredPresale]:
    discoveries: list[DiscoveredPresale] = []
    for source in sources:
        text = fetch_text(source.location, base_dir=base_dir)
        discoveries.append(build_discovery(source, text=text, as_of=as_of))
    return discoveries


def fetch_text(location: str, *, base_dir: Path) -> str:
    if location.startswith("http://") or location.startswith("https://"):
        request = urllib.request.Request(location, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.read().decode("utf-8", errors="replace")
    path = (base_dir / location).resolve()
    return path.read_text(encoding="utf-8")


def build_discovery(source: DiscoverySource, *, text: str, as_of: date | None = None) -> DiscoveredPresale:
    plain_text = normalize_text(text)
    reference_year = (as_of or date.today()).year
    presale_label, presale_date = extract_presale_details(plain_text, reference_year=reference_year)
    notes = f"{source.defaults.get('notes', '')} Public discovery: {presale_label} on {presale_date}."

    return DiscoveredPresale(
        source_id=source.id,
        source_name=source.name,
        source_type=source.source_type,
        artist=source.defaults["artist"],
        event_name=source.defaults["event_name"],
        venue=source.venue,
        borough=source.borough,
        event_date=source.defaults["event_date"],
        presale_date=presale_date,
        presale_label=presale_label,
        source_location=source.location,
        face_value=float(source.defaults["face_value"]),
        current_market_price=float(source.defaults["current_market_price"]),
        venue_capacity=int(source.defaults["venue_capacity"]),
        artist_popularity=int(source.defaults["artist_popularity"]),
        social_buzz=int(source.defaults["social_buzz"]),
        scarcity=int(source.defaults["scarcity"]),
        listing_velocity=int(source.defaults["listing_velocity"]),
        source_reliability=int(source.defaults["source_reliability"]),
        market_depth=int(source.defaults["market_depth"]),
        action_items=list(source.defaults.get("action_items", [])),
        notes=notes.strip(),
    )


def normalize_text(html_text: str) -> str:
    cleaned = re.sub(r"(?is)<script.*?>.*?</script>", " ", html_text)
    cleaned = re.sub(r"(?is)<style.*?>.*?</style>", " ", cleaned)
    cleaned = re.sub(r"(?s)<[^>]+>", " ", cleaned)
    cleaned = cleaned.replace("&nbsp;", " ")
    return re.sub(r"\s+", " ", cleaned).strip()


def detect_presale_label(text: str) -> str:
    lowered = text.lower()
    for label, pattern in LABEL_PATTERNS.items():
        if re.search(pattern, lowered):
            return label
    return "public presale"


def extract_presale_details(text: str, *, reference_year: int) -> tuple[str, str]:
    for label, pattern in LABEL_PATTERNS.items():
        parsed = find_date_after_pattern(text, pattern=pattern, reference_year=reference_year)
        if parsed:
            return label, parsed.isoformat()

    for pattern in ("presale", "onsale", "on sale"):
        parsed = find_date_after_pattern(text, pattern=pattern, reference_year=reference_year)
        if parsed:
            return detect_presale_label(text), parsed.isoformat()

    return detect_presale_label(text), detect_presale_date(text, reference_year=reference_year)


def detect_presale_date(text: str, *, reference_year: int) -> str:
    for pattern in tuple(LABEL_PATTERNS.values()) + ("presale", "onsale", "on sale"):
        parsed = find_date_after_pattern(text, pattern=pattern, reference_year=reference_year)
        if parsed:
            return parsed.isoformat()

    parsed = first_date_in_text(text, reference_year=reference_year)
    if parsed:
        return parsed.isoformat()
    return date(reference_year, 1, 1).isoformat()


def split_clauses(text: str) -> list[str]:
    return [part.strip() for part in re.split(r"(?<=[.!?])\s+", text) if part.strip()]


def first_date_in_text(text: str, *, reference_year: int) -> date | None:
    match = re.search(MONTH_PATTERN, text, flags=re.IGNORECASE)
    if not match:
        return None
    return parse_human_date(match.group(0), reference_year=reference_year)


def find_date_after_pattern(text: str, *, pattern: str, reference_year: int) -> date | None:
    match = re.search(rf"(?:{pattern}).{{0,120}}?({MONTH_PATTERN})", text, flags=re.IGNORECASE)
    if not match:
        return None
    return parse_human_date(match.group(1), reference_year=reference_year)


def parse_human_date(value: str, *, reference_year: int) -> date | None:
    value = value.strip().replace("  ", " ")
    for fmt in ("%B %d, %Y", "%B %d %Y", "%B %d,"):
        try:
            if fmt == "%B %d,":
                base = datetime.strptime(value, fmt)
                return date(reference_year, base.month, base.day)
            parsed = datetime.strptime(value, fmt)
            year = parsed.year if parsed.year != 1900 else reference_year
            return date(year, parsed.month, parsed.day)
        except ValueError:
            continue
    try:
        parsed = datetime.strptime(f"{value}, {reference_year}", "%B %d, %Y")
        return parsed.date()
    except ValueError:
        return None
