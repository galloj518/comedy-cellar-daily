from __future__ import annotations

import json
import re
import sys
import time
import urllib.parse
import urllib.request
from collections import OrderedDict
from html import unescape
from html.parser import HTMLParser
from pathlib import Path


API_URL = "https://www.comedycellar.com/lineup/api/"
HEADERS = {
    "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
    "User-Agent": "Mozilla/5.0",
}


class LineupHTMLParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.shows: OrderedDict[str, dict] = OrderedDict()
        self.pending_show_id: str | None = None
        self.current_header_show_id: str | None = None
        self.current_header_text: list[str] = []
        self.current_lineup_show_id: str | None = None
        self.current_lineup_depth = 0
        self.capture_h2 = False
        self.capture_name = False
        self.current_name: list[str] = []
        self.capture_performer_p = False
        self.current_credits: list[str] = []
        self.current_performer_name: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = dict(attrs)
        classes = set((attr_map.get("class") or "").split())

        if tag == "span" and "lineup-toggle" in classes:
            show_id = attr_map.get("data-lineup-id")
            if show_id:
                self.pending_show_id = show_id
                self.shows.setdefault(
                    show_id, {"time": "", "venue": "", "comedians": [], "performers": []}
                )

        elif tag == "h2" and self.pending_show_id:
            self.capture_h2 = True
            self.current_header_show_id = self.pending_show_id
            self.current_header_text = []

        elif tag == "div" and "lineup" in classes and attr_map.get("data-set-content"):
            self.current_lineup_show_id = attr_map["data-set-content"]
            self.current_lineup_depth = 1
            self.shows.setdefault(
                self.current_lineup_show_id,
                {"time": "", "venue": "", "comedians": [], "performers": []},
            )

        elif tag == "div" and self.current_lineup_show_id:
            self.current_lineup_depth += 1

        elif (
            tag == "p"
            and self.current_lineup_show_id
            and "website" not in classes
        ):
            self.capture_performer_p = True
            self.current_credits = []
            self.current_performer_name = None

        elif (
            tag == "span"
            and "name" in classes
            and self.current_lineup_show_id
        ):
            self.capture_name = True
            self.current_name = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "h2" and self.capture_h2:
            self.capture_h2 = False
            text = normalize_space("".join(self.current_header_text))
            time_text, venue = parse_header(text)
            if self.current_header_show_id:
                self.shows[self.current_header_show_id]["time"] = time_text
                self.shows[self.current_header_show_id]["venue"] = venue
            self.current_header_show_id = None
            self.pending_show_id = None

        elif tag == "span" and self.capture_name:
            self.capture_name = False
            name = normalize_space("".join(self.current_name))
            if name and self.current_lineup_show_id:
                self.current_performer_name = name

        elif tag == "p" and self.capture_performer_p:
            self.capture_performer_p = False
            if self.current_lineup_show_id and self.current_performer_name:
                credits = normalize_space("".join(self.current_credits)).strip(" ,.")
                performer = {
                    "name": self.current_performer_name,
                    "credits": credits,
                }
                self.shows[self.current_lineup_show_id]["performers"].append(performer)
                self.shows[self.current_lineup_show_id]["comedians"].append(
                    self.current_performer_name
                )
            self.current_performer_name = None
            self.current_credits = []

        elif tag == "div" and self.current_lineup_show_id:
            self.current_lineup_depth -= 1
            if self.current_lineup_depth == 0:
                self.current_lineup_show_id = None

    def handle_data(self, data: str) -> None:
        if self.capture_h2:
            self.current_header_text.append(data)
        if self.capture_name:
            self.current_name.append(data)
        elif self.capture_performer_p:
            self.current_credits.append(data)


def normalize_space(value: str) -> str:
    return re.sub(r"\s+", " ", unescape(value)).strip()


def parse_header(text: str) -> tuple[str, str]:
    text = text.replace(" show", "")
    parts = [part.strip() for part in text.split("-", 1)]
    if len(parts) == 2:
        return parts[0], normalize_venue(parts[1])
    match = re.match(r"^(\d{1,2}:\d{2}\s*[ap]m)\s*(.*)$", text, flags=re.I)
    if match:
        return match.group(1), normalize_venue(match.group(2).strip())
    return text, ""


def normalize_venue(value: str) -> str:
    value = value.replace("MacDougal Streer", "MacDougal Street").strip()
    value = re.sub(r"\bMacDougal St\b(?!reet)", "MacDougal Street", value)
    return value


def fetch_lineup(date_value: str) -> dict:
    payload = {
        "action": "cc_get_shows",
        "json": json.dumps(
            {"date": date_value, "venue": "newyork", "type": "lineup"},
            separators=(",", ":"),
        ),
    }
    body = urllib.parse.urlencode(payload).encode("utf-8")
    request = urllib.request.Request(API_URL, data=body, headers=HEADERS, method="POST")
    last_error: Exception | None = None
    for attempt in range(5):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.loads(response.read().decode("utf-8"))
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            time.sleep(1.5 * (attempt + 1))
    raise last_error if last_error else RuntimeError(f"Failed to fetch {date_value}")


def parse_shows(html: str) -> list[dict]:
    parser = LineupHTMLParser()
    parser.feed(html)
    shows = list(parser.shows.values())
    shows.sort(key=lambda item: sort_key(item["time"]))
    return shows


def sort_key(time_text: str) -> tuple[int, int]:
    match = re.match(r"(\d{1,2}):(\d{2})\s*([ap]m)", time_text, flags=re.I)
    if not match:
        return (99, 99)
    hour = int(match.group(1))
    minute = int(match.group(2))
    meridiem = match.group(3).lower()
    if meridiem == "am":
        hour = 0 if hour == 12 else hour
        hour += 24
    else:
        hour = 12 if hour == 12 else hour + 12
    return (hour, minute)


def main() -> int:
    seed = fetch_lineup("today")
    dates = seed["dates"]
    results = []

    for date_value, label in dates.items():
        data = seed if date_value == seed["date"] else fetch_lineup(date_value)
        day = {
            "date": date_value,
            "label": label,
            "shows": parse_shows(data["show"]["html"]),
        }
        results.append(day)
        time.sleep(0.4)

    output = {
        "source": "https://www.comedycellar.com/new-york-line-up/",
        "api": API_URL,
        "scraped_at_date": dates[seed["date"]],
        "available_dates": list(dates.keys()),
        "days": results,
    }

    notable = build_notable_people(output)

    start_date = results[0]["date"]
    end_date = results[-1]["date"]
    json_path = Path(f"comedy_cellar_lineups_{start_date}_to_{end_date}.json")
    md_path = Path(f"comedy_cellar_lineups_{start_date}_to_{end_date}.md")
    notable_json_path = Path(f"comedy_cellar_notable_people_{start_date}_to_{end_date}.json")
    notable_md_path = Path(f"comedy_cellar_notable_people_{start_date}_to_{end_date}.md")
    readable_md_path = Path(f"comedy_cellar_readable_{start_date}_to_{end_date}.md")
    latest_json_path = Path("comedy_cellar_lineups_latest.json")
    latest_md_path = Path("comedy_cellar_lineups_latest.md")
    latest_notable_json_path = Path("comedy_cellar_notable_people_latest.json")
    latest_notable_md_path = Path("comedy_cellar_notable_people_latest.md")
    latest_readable_md_path = Path("comedy_cellar_readable_latest.md")

    json_path.write_text(json.dumps(output, indent=2), encoding="utf-8")
    md_path.write_text(render_markdown(output), encoding="utf-8")
    notable_json_path.write_text(json.dumps(notable, indent=2), encoding="utf-8")
    notable_md_path.write_text(render_notable_markdown(notable), encoding="utf-8")
    readable_md_path.write_text(render_readable_markdown(output, notable), encoding="utf-8")
    latest_json_path.write_text(json.dumps(output, indent=2), encoding="utf-8")
    latest_md_path.write_text(render_markdown(output), encoding="utf-8")
    latest_notable_json_path.write_text(json.dumps(notable, indent=2), encoding="utf-8")
    latest_notable_md_path.write_text(render_notable_markdown(notable), encoding="utf-8")
    latest_readable_md_path.write_text(render_readable_markdown(output, notable), encoding="utf-8")

    print(json_path)
    print(md_path)
    print(notable_json_path)
    print(notable_md_path)
    print(readable_md_path)
    print(latest_readable_md_path)
    print(f"{len(results)} dates")
    return 0


def render_markdown(output: dict) -> str:
    lines = [
        "# Comedy Cellar New York Lineups",
        "",
        f"Source: {output['source']}",
        f"Available dates: {output['available_dates'][0]} through {output['available_dates'][-1]}",
        "",
    ]
    for day in output["days"]:
        lines.append(f"## {day['label']}")
        lines.append("")
        for show in day["shows"]:
            comedians = ", ".join(show["comedians"])
            lines.append(f"- {show['time']} | {show['venue']} | {comedians}")
        lines.append("")
    return "\n".join(lines).strip() + "\n"


KEYWORD_SCORES = [
    ("saturday night live", 12, "SNL"),
    ("snl", 12, "SNL"),
    ("emmy", 8, "Emmy"),
    ("academy award", 8, "Award"),
    ("netflix", 4, "Netflix"),
    ("hbo", 4, "HBO"),
    ("comedy central", 4, "Comedy Central"),
    ("the tonight show", 3, "Tonight Show"),
    ("late show", 3, "Late Show"),
    ("late night", 3, "Late Night"),
    ("seth meyers", 3, "Seth Meyers"),
    ("stephen colbert", 3, "Stephen Colbert"),
    ("movie", 4, "Film"),
    ("law & order", 6, "TV Actor"),
    ("blue bloods", 6, "TV Actor"),
    ("hulu", 4, "Hulu"),
    ("max", 3, "Max"),
    ("apple tv", 4, "Apple TV"),
    ("fx", 3, "FX"),
    ("showtime", 3, "Showtime"),
    ("daily show", 5, "Daily Show"),
    ("agt", 4, "AGT"),
    ("america got talent", 4, "AGT"),
    ("cash cab", 8, "Cash Cab"),
    ("colin quinn", 8, "Colin Quinn"),
    ("neal brennan", 8, "Neal Brennan"),
    ("dave attell", 10, "Dave Attell"),
    ("judah friedlander", 7, "Judah Friedlander"),
    ("mark normand", 7, "Mark Normand"),
    ("brett goldstein", 8, "Brett Goldstein"),
    ("godfrey", 7, "Godfrey"),
    ("chappelle", 6, "Chappelle"),
    ("tiktok", 8, "TikTok"),
]

CELEBRITY_OVERRIDES = {
    "Colin Quinn": {"score": 18, "tag": "Celebrity"},
    "Dave Attell": {"score": 18, "tag": "Celebrity"},
    "Judah Friedlander": {"score": 18, "tag": "Celebrity"},
    "Mark Normand": {"score": 18, "tag": "Celebrity"},
    "Neal Brennan": {"score": 18, "tag": "Celebrity"},
}

ACTOR_OVERRIDES = {
    "Ashley Austin Morris": {"score": 14, "tag": "Actor"},
    "Ben Bailey": {"score": 16, "tag": "Actor"},
    "Brett Goldstein": {"score": 30, "tag": "Actor"},
    "Judah Friedlander": {"score": 14, "tag": "Actor"},
    "Rachel Feinstein": {"score": 12, "tag": "Actor"},
}

SNL_OVERRIDES = {
    "Alex English": {"score": 10, "tag": "SNL"},
    "Chris Redd": {"score": 20, "tag": "SNL"},
    "Colin Quinn": {"score": 14, "tag": "SNL"},
    "Dean Edwards": {"score": 12, "tag": "SNL"},
    "Jon Rudnitsky": {"score": 14, "tag": "SNL"},
    "Kam Patterson": {"score": 14, "tag": "SNL"},
    "Maddie Wiener": {"score": 12, "tag": "SNL"},
    "Molly Kearney": {"score": 14, "tag": "SNL"},
}

TIKTOK_OVERRIDES = {
    "Adam Gilbert": {"score": 10, "tag": "TikTok"},
    "Ashley Austin Morris": {"score": 8, "tag": "TikTok"},
    "Casey Balsham": {"score": 10, "tag": "TikTok"},
    "Kam Patterson": {"score": 12, "tag": "TikTok"},
    "Lucas Zelnick": {"score": 12, "tag": "TikTok"},
    "Maddy Kelly": {"score": 10, "tag": "TikTok"},
    "Mia Jackson": {"score": 8, "tag": "TikTok"},
    "Petey DeAbreu": {"score": 10, "tag": "TikTok"},
}

INSTAGRAM_DATA = {
    "Chris Redd": {
        "handle": "chrisreddis",
        "followers": "251,071",
        "source": "FlixPatrol",
        "source_url": "https://flixpatrol.com/person/chris-redd/",
        "source_note": "crawled 5 months ago",
    },
    "Dave Attell": {
        "handle": "daveattell",
        "followers": "325.2K",
        "source": "Socialveins",
        "source_url": "https://socialveins.com/influencer/instagram/daveattell",
        "source_note": "crawled 4 months ago",
    },
    "Judy Gold": {
        "handle": "jewdygold",
        "followers": "57.5K",
        "source": "Socialveins",
        "source_url": "https://socialveins.com/influencer/instagram/jewdygold",
        "source_note": "crawled 2 months ago",
    },
    "Kam Patterson": {
        "handle": "kamsoofunny",
        "followers": "587K",
        "source": "Social Blade",
        "source_url": "https://socialblade.com/instagram/user/kamsoofunny",
        "source_note": "crawled 6 months ago",
    },
    "Mark Normand": {
        "handle": "marknormand",
        "followers": "1.5M",
        "source": "HypeAuditor",
        "source_url": "https://hypeauditor.com/instagram/marknormand/",
        "source_note": "last update March 2026",
    },
    "Molly Kearney": {
        "handle": "meatbrickmolly",
        "followers": "6K+",
        "source": "Hollywood Life",
        "source_url": "https://hollywoodlife.com/feature/who-is-molly-kearney-4844471/",
        "source_note": "published 2022; snippet states 6K+ followers",
    },
    "Neal Brennan": {
        "handle": "nealbrennan",
        "followers": "478.8K",
        "source": "Heepsy",
        "source_url": "https://www.heepsy.com/instagram-profile/nealbrennan",
        "source_note": "crawled last month",
    },
    "Rachel Feinstein": {
        "handle": "rachelfeinstein_",
        "followers": "157.4K",
        "source": "Socialveins",
        "source_url": "https://socialveins.com/influencer/instagram/rachelfeinstein_",
        "source_note": "crawled 2 months ago",
    },
}


def build_notable_people(output: dict) -> dict:
    people: dict[str, dict] = {}
    for day in output["days"]:
        for show in day["shows"]:
            for performer in show["performers"]:
                name = performer["name"]
                credits = performer["credits"]
                person = people.setdefault(
                    name,
                    {
                        "name": name,
                        "credits": credits,
                        "score": 0,
                        "tags": set(),
                        "appearances": [],
                    },
                )
                if len(credits) > len(person["credits"]):
                    person["credits"] = credits
                score, tags = score_performer(name, credits)
                person["score"] = max(person["score"], score)
                person["tags"].update(tags)
                person["appearances"].append(
                    {
                        "date": day["date"],
                        "label": day["label"],
                        "time": show["time"],
                        "venue": show["venue"],
                    }
                )

    ranked = [
        {
            **person,
            "tags": sorted(person["tags"]),
            "appearance_count": len(person["appearances"]),
            **instagram_fields(person["name"]),
        }
        for person in people.values()
        if is_notable(person["name"], person["credits"], person["score"], person["tags"])
    ]
    ranked.sort(key=lambda item: (-item["score"], -item["appearance_count"], item["name"]))

    return {
        "source": output["source"],
        "date_range": {
            "start": output["available_dates"][0],
            "end": output["available_dates"][-1],
        },
        "notable_people": ranked,
    }


def score_performer(name: str, credits: str) -> tuple[int, set[str]]:
    haystack = f"{name} {credits}".lower()
    score = 0
    tags: set[str] = set()
    for keyword, points, tag in KEYWORD_SCORES:
        if keyword in haystack:
            score += points
            tags.add(tag)
    if "star of" in haystack or "winner" in haystack:
        score += 3
    if "special" in haystack:
        score += 2
    for override_map in (
        CELEBRITY_OVERRIDES,
        ACTOR_OVERRIDES,
        SNL_OVERRIDES,
        TIKTOK_OVERRIDES,
    ):
        override = override_map.get(name)
        if override:
            score += override["score"]
            tags.add(override["tag"])
    return score, tags


def is_notable(name: str, credits: str, score: int, tags: set[str]) -> bool:
    special_names = {
        "Colin Quinn",
        "Dave Attell",
        "Neal Brennan",
        "Brett Goldstein",
        "Chris Redd",
        "Godfrey",
        "Judah Friedlander",
        "Mark Normand",
    }
    return score >= 8 or bool(tags.intersection({"SNL", "TV Actor", "Cash Cab"})) or name in special_names


def render_notable_markdown(notable: dict) -> str:
    lines = [
        "# Comedy Cellar Notable People",
        "",
        f"Source: {notable['source']}",
        f"Available dates: {notable['date_range']['start']} through {notable['date_range']['end']}",
        "",
        "Ranked using lineup credits and simple heuristics for TV, film, SNL, awards, and major comedy signals.",
        "",
    ]
    for person in notable["notable_people"]:
        tags = ", ".join(person["tags"]) if person["tags"] else "General headliner"
        lines.append(f"## {person['name']}")
        lines.append("")
        lines.append(f"- Score: {person['score']}")
        lines.append(f"- Why notable: {tags}")
        if person["instagram_followers"]:
            lines.append(
                f"- Instagram: @{person['instagram_handle']} | {person['instagram_followers']} followers"
            )
            lines.append(
                f"- Instagram source: {person['instagram_source']} ({person['instagram_source_note']})"
            )
        if person["credits"]:
            lines.append(f"- Credits: {person['credits']}")
        lines.append("- Appearances:")
        for appearance in person["appearances"][:12]:
            lines.append(
                f"  - {appearance['label']} at {appearance['time']} | {appearance['venue']}"
            )
        if person["appearance_count"] > 12:
            lines.append(f"  - ... plus {person['appearance_count'] - 12} more appearances")
        lines.append("")
    return "\n".join(lines).strip() + "\n"


def render_readable_markdown(output: dict, notable: dict) -> str:
    notable_index = build_notable_index(notable)
    top_five = notable["notable_people"][:5]
    range_start = output["available_dates"][0]
    range_end = output["available_dates"][-1]
    snl_people = [person for person in notable["notable_people"] if "SNL" in person["tags"]]
    actor_people = [person for person in notable["notable_people"] if "Actor" in person["tags"]]
    celebrity_people = [person for person in notable["notable_people"] if "Celebrity" in person["tags"]]
    tiktok_people = [person for person in notable["notable_people"] if "TikTok" in person["tags"]]
    lines = [
        "# Comedy Cellar New York",
        "",
        f"Live lineup window: {range_start} through {range_end}",
        f"Source: {output['source']}",
        "",
        render_top_five_summary(top_five, range_start, range_end),
        "",
        "## SNL Cast Members Performing",
        "",
        render_snl_section(snl_people, range_start, range_end),
        "",
        "## Actors Performing",
        "",
        render_category_section(actor_people, range_start, range_end, "actor"),
        "",
        "## Celebrity Performers",
        "",
        render_category_section(celebrity_people, range_start, range_end, "celebrity"),
        "",
        "## TikTok-Famous Performers",
        "",
        render_category_section(tiktok_people, range_start, range_end, "TikTok"),
        "",
        "This version is optimized for deciding what to see quickly. Notable names are labeled inline.",
        "",
    ]

    for day in output["days"]:
        lines.append(f"## {day['label']}")
        lines.append("")
        if not day["shows"]:
            lines.append("_No lineup posted yet._")
            lines.append("")
            continue

        for show in day["shows"]:
            lines.append(f"### {show['time']} | {show['venue']}")
            notable_people = []
            other_people = []

            for performer in show["performers"]:
                marker = format_notable_marker(performer["name"], notable_index)
                entry = performer["name"] if not marker else f"{performer['name']} {marker}"
                if marker:
                    notable_people.append(entry)
                else:
                    other_people.append(entry)

            if notable_people:
                lines.append(f"- Notable: {', '.join(notable_people)}")
            if other_people:
                lines.append(f"- Lineup: {', '.join(other_people)}")
            lines.append("")

    return "\n".join(lines).strip() + "\n"


def build_notable_index(notable: dict) -> dict[str, dict]:
    return {person["name"]: person for person in notable["notable_people"]}


def format_notable_marker(name: str, notable_index: dict[str, dict]) -> str:
    person = notable_index.get(name)
    if not person:
        return ""

    parts = []
    tags = person["tags"][:2]
    if tags:
        parts.append("/".join(tags))
    if person["instagram_followers"]:
        parts.append(person["instagram_followers"])
    return f"({' | '.join(parts)})" if parts else ""


def render_top_five_summary(top_five: list[dict], range_start: str, range_end: str) -> str:
    if not top_five:
        return (
            f"The 5 biggest names performing in the next {range_start} to {range_end} date range "
            "could not be determined from the current lineup."
        )

    names = ", ".join(person["name"] for person in top_five[:-1])
    if len(top_five) > 1:
        names = f"{names}, and {top_five[-1]['name']}" if names else top_five[-1]["name"]
    else:
        names = top_five[0]["name"]

    date_parts = []
    for person in top_five:
        unique_dates = []
        seen = set()
        for appearance in person["appearances"]:
            if appearance["label"] not in seen:
                unique_dates.append(appearance["label"])
                seen.add(appearance["label"])
        date_parts.append(f"{person['name']} ({'; '.join(unique_dates[:4])})")

    return (
        f"The 5 biggest names performing in the next {range_start} to {range_end} date range are "
        f"{names}. They appear on these dates: " + "; ".join(date_parts) + "."
    )


def render_snl_section(snl_people: list[dict], range_start: str, range_end: str) -> str:
    if not snl_people:
        return f"No SNL-linked performers were identified in the {range_start} to {range_end} lineup."

    return render_category_section(snl_people, range_start, range_end, "SNL")


def render_category_section(
    people: list[dict], range_start: str, range_end: str, label: str
) -> str:
    if not people:
        return f"No {label}-linked performers were identified in the {range_start} to {range_end} lineup."

    lines = []
    for person in people:
        unique_dates = []
        seen = set()
        for appearance in person["appearances"]:
            if appearance["label"] not in seen:
                unique_dates.append(appearance["label"])
                seen.add(appearance["label"])

        follower_text = (
            f" | Instagram: {person['instagram_followers']}"
            if person["instagram_followers"]
            else ""
        )
        lines.append(
            f"- {person['name']}{follower_text} | Dates: " + "; ".join(unique_dates[:6])
        )
    return "\n".join(lines)


def instagram_fields(name: str) -> dict:
    data = INSTAGRAM_DATA.get(name)
    if not data:
        return {
            "instagram_handle": None,
            "instagram_followers": None,
            "instagram_source": None,
            "instagram_source_url": None,
            "instagram_source_note": None,
        }
    return {
        "instagram_handle": data["handle"],
        "instagram_followers": data["followers"],
        "instagram_source": data["source"],
        "instagram_source_url": data["source_url"],
        "instagram_source_note": data["source_note"],
    }


if __name__ == "__main__":
    sys.exit(main())
