from __future__ import annotations

import json
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from html import unescape
from pathlib import Path
from typing import Iterable


HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/135.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Cache-Control": "no-cache",
    "Pragma": "no-cache",
    "Upgrade-Insecure-Requests": "1",
    "Sec-Fetch-Site": "none",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-User": "?1",
    "Sec-Fetch-Dest": "document",
}

PRICE_PATTERN = re.compile(r"\$ ?(\d+(?:\.\d{2})?)")
JSON_LD_PATTERN = re.compile(
    r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
    flags=re.IGNORECASE | re.DOTALL,
)
SHOPIFY_CARD_PATTERN = re.compile(
    r'"title":"(?P<title>[^"]+?)"'
    r'(?:(?:(?!\{|\}).){0,600})'
    r'"price":"?(?P<price>\d+(?:\.\d{1,2})?)"?'
    r'(?:(?:(?!\{|\}).){0,300})'
    r'"compare_at_price":"?(?P<compare>\d+(?:\.\d{1,2})?|null)?"?',
    flags=re.DOTALL,
)
GENERIC_NAME_PRICE_PATTERN = re.compile(
    r'"name":"(?P<title>[^"]+?jersey[^"]*?)"'
    r'(?:(?:(?!\{|\}).){0,500})'
    r'"price":"?(?P<price>\d+(?:\.\d{1,2})?)"?',
    flags=re.IGNORECASE | re.DOTALL,
)

INCLUDE_KEYWORDS = ("jersey", "kit")
EXCLUDE_KEYWORDS = (
    "short",
    "sock",
    "tee",
    "t-shirt",
    "top",
    "hoodie",
    "jacket",
    "pant",
    "backpack",
    "scarf",
    "cap",
    "beanie",
    "mug",
    "ball",
    "cleat",
    "shoe",
    "kid",
    "kids",
    "youth",
    "infant",
    "baby",
    "boy",
    "boys",
    "girl",
    "girls",
    "women",
    "women's",
    "womens",
    "female",
)
REPLICA_MAX_PRICE = 80.0
AUTHENTIC_MAX_PRICE = 110.0
BROWSER_FALLBACK_DOMAINS = {
    "dickssportinggoods.com",
    "fanatics.com",
    "kitbag.com",
    "lids.com",
}


@dataclass(frozen=True)
class Seller:
    seller: str
    url: str
    category: str
    required_terms: tuple[str, ...]
    blocked_terms: tuple[str, ...] = ()
    sale_collection: bool = False
    any_of_terms: tuple[str, ...] = ()
    fallback_queries: tuple[str, ...] = ()


@dataclass
class Deal:
    category: str
    seller: str
    title: str
    current_price: float
    original_price: float | None
    sale_amount: float | None
    sale_percent: float | None
    url: str
    confidence: str
    product_type: str
    qualifies_reason: str
    promo_code: str | None = None
    promo_description: str | None = None
    promo_discount_percent: float | None = None
    effective_price: float | None = None
    promo_applied: bool = False


@dataclass
class FallbackHit:
    category: str
    seller: str
    title: str
    url: str
    snippet: str


@dataclass
class Promo:
    code: str | None
    description: str
    discount_percent: float | None
    applies_to_price: bool


SELLERS = [
    Seller(
        seller="PUMA",
        url="https://us.puma.com/us/en/sport/soccer/ac-milan",
        category="AC Milan",
        required_terms=("ac", "milan"),
    ),
    Seller(
        seller="Dick's Sporting Goods",
        url="https://www.dickssportinggoods.com/search/SearchDisplay?searchTerm=ac%20milan%20jersey",
        category="AC Milan",
        required_terms=("ac", "milan"),
    ),
    Seller(
        seller="Fanatics",
        url="https://www.fanatics.com/search/ac%20milan%20jersey",
        category="AC Milan",
        required_terms=("ac", "milan"),
    ),
    Seller(
        seller="AC Milan Store",
        url="https://store.acmilan.com/en-us/collections/sale-match-kit",
        category="AC Milan",
        required_terms=("milan",),
        blocked_terms=("inter milan",),
        sale_collection=True,
    ),
    Seller(
        seller="World Soccer Shop",
        url="https://www.worldsoccershop.com/search?query=ac%20milan%20jersey",
        category="AC Milan",
        required_terms=("ac", "milan"),
    ),
    Seller(
        seller="Soccer.com",
        url="https://www.soccer.com/search?query=ac%20milan%20jersey",
        category="AC Milan",
        required_terms=("ac", "milan"),
    ),
    Seller(
        seller="Kitbag",
        url="https://www.kitbag.com/en/search/ac%20milan%20jersey",
        category="AC Milan",
        required_terms=("ac", "milan"),
    ),
    Seller(
        seller="WeGotSoccer",
        url="https://www.wegotsoccer.com/storeitems?ss=ac%20milan%20jersey",
        category="AC Milan",
        required_terms=("ac", "milan"),
    ),
    Seller(
        seller="Pro:Direct Soccer US",
        url="https://www.prodirectsport.us/search/?qq=ac%20milan%20jersey",
        category="AC Milan",
        required_terms=("ac", "milan"),
    ),
    Seller(
        seller="Subside Sports",
        url="https://www.subsidesports.com/us/team/serie-a/ac-milan/",
        category="AC Milan",
        required_terms=("ac", "milan"),
    ),
    Seller(
        seller="Lids",
        url="https://www.lids.com/international-clubs-ac-milan/jerseys/o-20104644+t-69183337+d-396666+z-9-2831085142",
        category="AC Milan",
        required_terms=("ac", "milan"),
    ),
    Seller(
        seller="ProSoccer",
        url="https://www.prosoccer.com/search?type=product&q=ac%20milan%20jersey",
        category="AC Milan",
        required_terms=("ac", "milan"),
    ),
    Seller(
        seller="U.S. Soccer Store",
        url="https://store.ussoccer.com/collections/nike-sale-collection",
        category="USMNT",
        required_terms=("usmnt",),
        blocked_terms=("uswnt",),
        sale_collection=True,
        any_of_terms=("usmnt", "usa", "u.s. soccer", "team usa"),
    ),
    Seller(
        seller="Nike",
        url="https://www.nike.com/w?q=usmnt%20jersey&vst=usmnt%20jersey",
        category="USMNT",
        required_terms=("usmnt",),
        blocked_terms=("uswnt",),
        any_of_terms=("usmnt", "usa", "u.s. soccer", "team usa"),
    ),
    Seller(
        seller="Dick's Sporting Goods",
        url="https://www.dickssportinggoods.com/search/SearchDisplay?searchTerm=usmnt%20jersey",
        category="USMNT",
        required_terms=("usmnt",),
        blocked_terms=("uswnt",),
        any_of_terms=("usmnt", "usa", "u.s. soccer", "team usa"),
        fallback_queries=(
            "site:dickssportinggoods.com usmnt jersey",
            "site:dickssportinggoods.com usa soccer jersey",
        ),
    ),
    Seller(
        seller="Fanatics",
        url="https://www.fanatics.com/search/usmnt%20jersey",
        category="USMNT",
        required_terms=("usmnt",),
        blocked_terms=("uswnt",),
        any_of_terms=("usmnt", "usa", "u.s. soccer", "team usa"),
        fallback_queries=(
            "site:fanatics.com usmnt jersey",
            "site:fanatics.com usa soccer jersey",
        ),
    ),
    Seller(
        seller="World Soccer Shop",
        url="https://www.worldsoccershop.com/search?query=usmnt%20jersey",
        category="USMNT",
        required_terms=("usmnt",),
        blocked_terms=("uswnt",),
        any_of_terms=("usmnt", "usa", "u.s. soccer", "team usa"),
    ),
    Seller(
        seller="Soccer.com",
        url="https://www.soccer.com/search?query=usmnt%20jersey",
        category="USMNT",
        required_terms=("usmnt",),
        blocked_terms=("uswnt",),
        any_of_terms=("usmnt", "usa", "u.s. soccer", "team usa"),
    ),
    Seller(
        seller="Kitbag",
        url="https://www.kitbag.com/en/search/usmnt%20jersey",
        category="USMNT",
        required_terms=("usmnt",),
        blocked_terms=("uswnt",),
        any_of_terms=("usmnt", "usa", "u.s. soccer", "team usa"),
        fallback_queries=(
            "site:kitbag.com usmnt jersey",
            "site:kitbag.com usa soccer jersey",
        ),
    ),
    Seller(
        seller="WeGotSoccer",
        url="https://www.wegotsoccer.com/storeitems?ss=usmnt%20jersey",
        category="USMNT",
        required_terms=("usmnt",),
        blocked_terms=("uswnt",),
        any_of_terms=("usmnt", "usa", "u.s. soccer", "team usa"),
    ),
    Seller(
        seller="Pro:Direct Soccer US",
        url="https://www.prodirectsport.us/search/?qq=usmnt%20jersey",
        category="USMNT",
        required_terms=("usmnt",),
        blocked_terms=("uswnt",),
        any_of_terms=("usmnt", "usa", "u.s. soccer", "team usa"),
    ),
    Seller(
        seller="Subside Sports",
        url="https://www.subsidesports.com/us/national-teams/north-central-american-soccer-jerseys/usa/",
        category="USMNT",
        required_terms=("usa",),
        blocked_terms=("women", "womens", "uswnt"),
    ),
    Seller(
        seller="Lids",
        url="https://www.lids.com/search?query=usmnt%20jersey",
        category="USMNT",
        required_terms=("usmnt",),
        blocked_terms=("uswnt",),
        any_of_terms=("usmnt", "usa", "u.s. soccer", "team usa"),
        fallback_queries=(
            "site:lids.com usmnt jersey",
            "site:lids.com usa soccer jersey",
        ),
    ),
    Seller(
        seller="ProSoccer",
        url="https://www.prosoccer.com/search?type=product&q=usmnt%20jersey",
        category="USMNT",
        required_terms=("usmnt",),
        blocked_terms=("uswnt",),
        any_of_terms=("usmnt", "usa", "u.s. soccer", "team usa"),
    ),
    Seller(
        seller="Visa U.S. Soccer Store",
        url="https://visa.store.ussoccer.com/collections/jersey",
        category="USMNT",
        required_terms=("usmnt",),
        blocked_terms=("uswnt", "women"),
        any_of_terms=("usmnt", "usa", "u.s. soccer", "team usa"),
    ),
]


def fetch_html(url: str) -> str:
    request = urllib.request.Request(url, headers=HEADERS)
    last_error: Exception | None = None
    for attempt in range(2):
        try:
            with urllib.request.urlopen(request, timeout=15) as response:
                return response.read().decode("utf-8", "ignore")
        except urllib.error.HTTPError as exc:
            last_error = exc
            if exc.code in {401, 403, 404}:
                break
            time.sleep(1.5 * (attempt + 1))
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            time.sleep(1.5 * (attempt + 1))

    if seller_domain(url) in BROWSER_FALLBACK_DOMAINS:
        browser_html = fetch_html_with_browser(url)
        if browser_html:
            return browser_html

    raise RuntimeError(f"Failed to fetch {url}: {last_error}")


def fetch_html_with_browser(url: str) -> str | None:
    completed = subprocess.run(
        ["node", "browser_fetch.js", url],
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="ignore",
        timeout=60,
    )
    stdout = completed.stdout or ""
    if completed.returncode != 0 or not stdout.strip():
        return None
    return stdout


def clean_text(value: str) -> str:
    value = unescape(value)
    value = re.sub(r"<script.*?</script>", " ", value, flags=re.IGNORECASE | re.DOTALL)
    value = re.sub(r"<style.*?</style>", " ", value, flags=re.IGNORECASE | re.DOTALL)
    value = re.sub(r"<[^>]+>", " ", value)
    value = re.sub(r"\s+", " ", value)
    return value.strip()


def normalize_title(title: str) -> str:
    return re.sub(r"\s+", " ", unescape(title)).strip(" -|")


def looks_like_target_jersey(title: str, seller: Seller) -> bool:
    lowered = title.lower()
    if not any(keyword in lowered for keyword in INCLUDE_KEYWORDS):
        return False
    if any(keyword in lowered for keyword in EXCLUDE_KEYWORDS):
        return False
    if seller.any_of_terms:
        if not any(term in lowered for term in seller.any_of_terms):
            return False
    elif any(term not in lowered for term in seller.required_terms):
        return False
    if any(term in lowered for term in seller.blocked_terms):
        return False
    return True


def price_to_float(value: object) -> float | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        match = re.search(r"(\d+(?:\.\d{1,2})?)", value.replace(",", ""))
        if match:
            return float(match.group(1))
    return None


def extract_promos(html: str) -> list[Promo]:
    promos: list[Promo] = []
    text = clean_text(html)

    for match in re.finditer(
        r'(?:with code|use code|code)\s*:?\s*([A-Z0-9]{4,12})',
        text,
        flags=re.IGNORECASE,
    ):
        code = match.group(1).upper()
        window_start = max(0, match.start() - 120)
        window_end = min(len(text), match.end() + 160)
        description = normalize_title(text[window_start:window_end])
        percent_match = re.search(r'(\d{1,2})\s*%+\s*off', description, flags=re.IGNORECASE)
        shipping_only = "ship" in description.lower() and "off" not in description.lower()
        promos.append(
            Promo(
                code=code,
                description=description,
                discount_percent=float(percent_match.group(1)) if percent_match else None,
                applies_to_price=not shipping_only and percent_match is not None,
            )
        )

    for match in re.finditer(r'(\d{1,2})\s*%+\s*off', text, flags=re.IGNORECASE):
        window_start = max(0, match.start() - 120)
        window_end = min(len(text), match.end() + 160)
        description = normalize_title(text[window_start:window_end])
        if "code" not in description.lower() and "promo" not in description.lower():
            continue
        promos.append(
            Promo(
                code=None,
                description=description,
                discount_percent=float(match.group(1)),
                applies_to_price=True,
            )
        )

    return unique_promos(promos)


def unique_promos(promos: Iterable[Promo]) -> list[Promo]:
    seen: set[tuple[str | None, str]] = set()
    result: list[Promo] = []
    for promo in promos:
        key = (promo.code, promo.description)
        if key in seen:
            continue
        seen.add(key)
        result.append(promo)
    return result


def choose_best_promo(promos: list[Promo], title: str) -> Promo | None:
    lowered = title.lower()
    for promo in promos:
        description = promo.description.lower()
        if "jersey" in description or "soccer" in description or "fanatics" in description:
            return promo
    for promo in promos:
        if promo.applies_to_price:
            return promo
    return promos[0] if promos else None


def unique_deals(deals: Iterable[Deal]) -> list[Deal]:
    seen: set[tuple[str, str, str, float]] = set()
    result: list[Deal] = []
    for deal in sorted(deals, key=lambda item: (item.category, item.seller, item.current_price, item.title)):
        key = (deal.category, deal.seller, deal.title.lower(), deal.current_price)
        if key in seen:
            continue
        seen.add(key)
        result.append(deal)
    return result


def infer_product_type(title: str) -> str:
    lowered = title.lower()
    if "authentic" in lowered or "match jersey" in lowered:
        return "authentic"
    if "replica" in lowered or "stadium jersey" in lowered:
        return "replica"
    return "unknown"


def qualifies_for_alert(
    seller: Seller,
    title: str,
    current_price: float,
    original_price: float | None,
) -> tuple[bool, str, str]:
    product_type = infer_product_type(title)
    sale_amount = (
        round(original_price - current_price, 2)
        if original_price and original_price > current_price
        else None
    )
    sale_percent = (
        round((sale_amount / original_price) * 100, 1)
        if sale_amount and original_price
        else None
    )

    if product_type == "replica" and current_price < REPLICA_MAX_PRICE:
        return True, product_type, f"replica under ${REPLICA_MAX_PRICE:.0f}"
    if product_type == "authentic" and current_price < AUTHENTIC_MAX_PRICE:
        return True, product_type, f"authentic under ${AUTHENTIC_MAX_PRICE:.0f}"
    if sale_percent and sale_percent >= 25:
        return True, product_type, f"{sale_percent:.1f}% off"
    if seller.sale_collection:
        return True, product_type, "sale collection"
    return False, product_type, ""


def build_deal(
    seller: Seller,
    title: str,
    current_price: float | None,
    original_price: float | None,
    *,
    confidence: str,
    url: str | None = None,
    promo: Promo | None = None,
) -> Deal | None:
    if not title or current_price is None:
        return None
    title = normalize_title(title)
    if not looks_like_target_jersey(title, seller):
        return None
    qualifies, product_type, qualifies_reason = qualifies_for_alert(
        seller,
        title,
        current_price,
        original_price,
    )
    if not qualifies:
        return None
    sale_amount = None
    sale_percent = None
    if original_price and original_price > current_price:
        sale_amount = round(original_price - current_price, 2)
        sale_percent = round((sale_amount / original_price) * 100, 1)
    elif seller.sale_collection:
        confidence = f"{confidence}+sale-collection"

    effective_price = None
    promo_code = None
    promo_description = None
    promo_discount_percent = None
    promo_applied = False
    if promo:
        promo_code = promo.code
        promo_description = promo.description
        promo_discount_percent = promo.discount_percent
        if promo.applies_to_price and promo.discount_percent:
            effective_price = round(current_price * (1 - promo.discount_percent / 100), 2)
            promo_applied = True

    return Deal(
        category=seller.category,
        seller=seller.seller,
        title=title,
        current_price=round(current_price, 2),
        original_price=round(original_price, 2) if original_price else None,
        sale_amount=sale_amount,
        sale_percent=sale_percent,
        url=url or seller.url,
        confidence=confidence,
        product_type=product_type,
        qualifies_reason=qualifies_reason,
        promo_code=promo_code,
        promo_description=promo_description,
        promo_discount_percent=promo_discount_percent,
        effective_price=effective_price,
        promo_applied=promo_applied,
    )


def extract_json_ld_products(html: str, seller: Seller) -> list[Deal]:
    deals: list[Deal] = []
    promos = extract_promos(html)
    for raw_block in JSON_LD_PATTERN.findall(html):
        candidate = raw_block.strip()
        if not candidate:
            continue
        try:
            payload = json.loads(candidate)
        except json.JSONDecodeError:
            continue
        for item in walk_json(payload):
            if not isinstance(item, dict):
                continue
            item_type = stringify(item.get("@type")).lower()
            if item_type not in {"product", "listitem"}:
                continue
            product = item.get("item") if item_type == "listitem" and isinstance(item.get("item"), dict) else item
            name = stringify(product.get("name"))
            offers = product.get("offers")
            current_price, original_price = extract_offer_prices(offers)
            deal = build_deal(
                seller,
                name,
                current_price,
                original_price,
                confidence="json-ld",
                url=stringify(product.get("url")) or seller.url,
                promo=choose_best_promo(promos, name),
            )
            if deal and (deal.sale_amount or seller.sale_collection):
                deals.append(deal)
    return deals


def extract_offer_prices(offers: object) -> tuple[float | None, float | None]:
    if isinstance(offers, list):
        prices = [extract_offer_prices(item) for item in offers]
        usable = [item for item in prices if item[0] is not None]
        if not usable:
            return (None, None)
        current = min(item[0] for item in usable if item[0] is not None)
        originals = [item[1] for item in usable if item[1] is not None]
        original = max(originals) if originals else None
        return (current, original)
    if not isinstance(offers, dict):
        return (None, None)

    current = (
        price_to_float(offers.get("price"))
        or price_to_float(offers.get("lowPrice"))
        or price_to_float(offers.get("highPrice"))
    )
    original = (
        price_to_float(offers.get("priceBeforeDiscount"))
        or price_to_float(offers.get("priceSpecification"))
        or price_to_float(offers.get("compareAtPrice"))
        or price_to_float(offers.get("msrp"))
    )
    if isinstance(offers.get("priceSpecification"), dict):
        original = original or price_to_float(offers["priceSpecification"].get("price"))
    return (current, original)


def walk_json(payload: object) -> Iterable[object]:
    if isinstance(payload, list):
        for item in payload:
            yield from walk_json(item)
    elif isinstance(payload, dict):
        yield payload
        for value in payload.values():
            yield from walk_json(value)


def stringify(value: object) -> str:
    if value is None:
        return ""
    return str(value)


def extract_shopify_like_products(html: str, seller: Seller) -> list[Deal]:
    deals: list[Deal] = []
    promos = extract_promos(html)
    for match in SHOPIFY_CARD_PATTERN.finditer(html):
        title = normalize_title(match.group("title").replace('\\"', '"'))
        current = price_to_float(match.group("price"))
        compare_raw = match.group("compare")
        original = price_to_float(compare_raw) if compare_raw and compare_raw != "null" else None
        deal = build_deal(
            seller,
            title,
            current,
            original,
            confidence="shopify-json",
            promo=choose_best_promo(promos, title),
        )
        if deal and (deal.sale_amount or seller.sale_collection):
            deals.append(deal)
    return deals


def extract_generic_name_price_products(html: str, seller: Seller) -> list[Deal]:
    deals: list[Deal] = []
    promos = extract_promos(html)
    for match in GENERIC_NAME_PRICE_PATTERN.finditer(html):
        title = normalize_title(match.group("title").replace('\\"', '"'))
        current = price_to_float(match.group("price"))
        deal = build_deal(
            seller,
            title,
            current,
            None,
            confidence="generic-json",
            promo=choose_best_promo(promos, title),
        )
        if deal and seller.sale_collection:
            deals.append(deal)
    return deals


def extract_text_sale_products(html: str, seller: Seller) -> list[Deal]:
    text = clean_text(html)
    promos = extract_promos(html)
    lowered = text.lower()
    snippets = []
    for keyword in ("sale", "clearance"):
        for match in re.finditer(keyword, lowered):
            start = max(0, match.start() - 300)
            end = min(len(text), match.end() + 300)
            snippets.append(text[start:end])

    deals: list[Deal] = []
    for snippet in snippets:
        price_matches = PRICE_PATTERN.findall(snippet)
        if len(price_matches) < 2:
            continue
        prices = [float(value) for value in price_matches[:3]]
        current = min(prices)
        original = max(prices)
        jersey_match = re.search(
            r"([A-Z0-9][A-Za-z0-9'’.,/&()\- ]{8,120}?(?:Jersey|Kit))",
            snippet,
            flags=re.IGNORECASE,
        )
        if not jersey_match:
            continue
        title = normalize_title(jersey_match.group(1))
        deal = build_deal(
            seller,
            title,
            current,
            original,
            confidence="text-sale",
            promo=choose_best_promo(promos, title),
        )
        if deal and (deal.sale_amount or seller.sale_collection):
            deals.append(deal)
    return deals


def extract_shopify_card_products(html: str, seller: Seller) -> list[Deal]:
    blocks = re.split(r"product-card-wrapper", html)
    if len(blocks) <= 1:
        return []

    deals: list[Deal] = []
    promos = extract_promos(html)
    for block in blocks[1:]:
        title_match = re.search(
            r'class="full-unstyled-link"[^>]*>\s*(.*?)\s*</a>',
            block,
            flags=re.DOTALL,
        )
        if not title_match:
            continue
        title = normalize_title(clean_text(title_match.group(1)))
        link_match = re.search(r'href="([^"]+)"', block)
        price_matches = [
            float(value)
            for value in re.findall(r"\$(\d+\.\d{2})\s*USD", block)
        ]
        if not price_matches:
            continue
        current = min(price_matches)
        original = max(price_matches) if len(price_matches) >= 2 and max(price_matches) > min(price_matches) else None
        deal = build_deal(
            seller,
            title,
            current,
            original,
            confidence="shopify-card",
            url=absolute_url(seller.url, link_match.group(1)) if link_match else seller.url,
            promo=choose_best_promo(promos, title),
        )
        if deal and (deal.sale_amount or seller.sale_collection):
            deals.append(deal)
    return deals


def absolute_url(base_url: str, maybe_relative: str) -> str:
    if maybe_relative.startswith("http://") or maybe_relative.startswith("https://"):
        return maybe_relative
    return urllib.request.urljoin(base_url, maybe_relative)


def seller_domain(url: str) -> str:
    return urllib.parse.urlparse(url).netloc.lower().removeprefix("www.")


def search_fallback_hits(seller: Seller) -> list[FallbackHit]:
    hits: list[FallbackHit] = []
    queries = seller.fallback_queries or (
        (f"site:{seller_domain(seller.url)} usmnt usa jersey",)
        if seller.category == "USMNT"
        else (f"site:{seller_domain(seller.url)} {seller.category} jersey",)
    )

    for query in queries:
        search_url = "https://html.duckduckgo.com/html/?q=" + urllib.parse.quote(query)
        request = urllib.request.Request(search_url, headers=HEADERS)
        with urllib.request.urlopen(request, timeout=15) as response:
            html = response.read().decode("utf-8", "ignore")

        for match in re.finditer(
            r'<a[^>]*class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>',
            html,
            flags=re.DOTALL,
        ):
            raw_href = unescape(match.group(1))
            title = normalize_title(clean_text(match.group(2)))
            if not title or not looks_like_target_jersey(title, seller):
                continue
            url = unwrap_duckduckgo_url(raw_href)
            if not seller_domain(url).endswith(seller_domain(seller.url)):
                continue

            block_start = max(0, match.start() - 600)
            block_end = min(len(html), match.end() + 1200)
            snippet_source = html[block_start:block_end]
            snippet_match = re.search(
                r'<a[^>]*class="result__snippet"[^>]*>(.*?)</a>',
                snippet_source,
                flags=re.DOTALL,
            )
            snippet = normalize_title(clean_text(snippet_match.group(1))) if snippet_match else ""
            hits.append(
                FallbackHit(
                    category=seller.category,
                    seller=seller.seller,
                    title=title,
                    url=url,
                    snippet=snippet,
                )
            )
            if len(hits) >= 8:
                break

    return unique_fallback_hits(hits)


def unwrap_duckduckgo_url(url: str) -> str:
    if url.startswith("//"):
        url = "https:" + url
    parsed = urllib.parse.urlparse(url)
    query = urllib.parse.parse_qs(parsed.query)
    target = query.get("uddg", [url])[0]
    return urllib.parse.unquote(target)


def unique_fallback_hits(hits: Iterable[FallbackHit]) -> list[FallbackHit]:
    seen: set[tuple[str, str, str]] = set()
    result: list[FallbackHit] = []
    for hit in hits:
        key = (hit.category, hit.seller, hit.url)
        if key in seen:
            continue
        seen.add(key)
        result.append(hit)
    return result


def scan_seller(seller: Seller) -> tuple[list[Deal], dict]:
    started = datetime.now(timezone.utc).isoformat()
    html = fetch_html(seller.url)
    all_deals = []
    all_deals.extend(extract_json_ld_products(html, seller))
    all_deals.extend(extract_shopify_like_products(html, seller))
    all_deals.extend(extract_shopify_card_products(html, seller))
    all_deals.extend(extract_text_sale_products(html, seller))

    # Generic extraction is useful as a fallback signal even when there is no
    # explicit compare-at price in the page payload.
    if not all_deals:
        all_deals.extend(extract_generic_name_price_products(html, seller))

    deduped = unique_deals(all_deals)
    sale_only = deduped

    summary = {
        "seller": seller.seller,
        "category": seller.category,
        "url": seller.url,
        "checked_at_utc": started,
        "deal_count": len(sale_only),
    }
    return sale_only, summary


def build_report() -> dict:
    checked_sellers = []
    failures = []
    deals: list[Deal] = []
    fallback_hits: list[FallbackHit] = []

    for seller in SELLERS:
        try:
            seller_deals, summary = scan_seller(seller)
            checked_sellers.append(summary)
            deals.extend(seller_deals)
        except Exception as exc:  # noqa: BLE001
            fallback_used = []
            if "403" in str(exc):
                try:
                    fallback_used = search_fallback_hits(seller)
                except Exception:
                    fallback_used = []

            if fallback_used:
                checked_sellers.append(
                    {
                        "seller": seller.seller,
                        "category": seller.category,
                        "url": seller.url,
                        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
                        "deal_count": 0,
                        "fallback_hit_count": len(fallback_used),
                    }
                )
                fallback_hits.extend(fallback_used)
            else:
                failures.append(
                    {
                        "seller": seller.seller,
                        "category": seller.category,
                        "url": seller.url,
                        "error": str(exc),
                    }
                )

    deduped_deals = unique_deals(deals)
    deduped_deals.sort(
        key=lambda item: (
            item.category,
            -(item.sale_percent or 0),
            item.current_price,
            item.seller,
            item.title,
        )
    )

    return {
        "scraped_at_utc": datetime.now(timezone.utc).isoformat(),
        "targets": sorted({seller.category for seller in SELLERS}),
        "checked_sellers": checked_sellers,
        "failures": failures,
        "fallback_hits": [asdict(hit) for hit in unique_fallback_hits(fallback_hits)],
        "deals": [asdict(deal) for deal in deduped_deals],
    }


def render_markdown(report: dict) -> str:
    lines = [
        "# Daily Jersey Sale Scan",
        "",
        f"Scraped at: {report['scraped_at_utc']}",
        "Targets: AC Milan, USMNT",
        "",
    ]

    deals = report["deals"]
    if deals:
        lines.append("## Deals Found")
        lines.append("")
        current_category = None
        for deal in deals:
            if deal["category"] != current_category:
                current_category = deal["category"]
                lines.append(f"### {current_category}")
                lines.append("")
            if (
                deal["original_price"] is not None
                and deal["sale_amount"] is not None
                and deal["sale_percent"] is not None
            ):
                sale_text = (
                    f"${deal['current_price']:.2f} "
                    f"(was ${deal['original_price']:.2f}, save ${deal['sale_amount']:.2f}, {deal['sale_percent']:.1f}% off)"
                )
            elif deal["original_price"] is not None:
                sale_text = f"${deal['current_price']:.2f} (was ${deal['original_price']:.2f})"
            else:
                sale_text = f"${deal['current_price']:.2f} (sale collection)"
            lines.append(
                f"- {deal['title']} | {deal['seller']} | {deal['product_type']} | {sale_text} | {format_promo_summary(deal)} | {deal['qualifies_reason']} | {deal['url']}"
            )
        lines.append("")
    else:
        lines.append("## Deals Found")
        lines.append("")
        lines.append("No AC Milan or USMNT jerseys met the current low-price rules today.")
        lines.append("")

    lines.append("## Seller Checks")
    lines.append("")
    for summary in report["checked_sellers"]:
        fallback_count = summary.get("fallback_hit_count", 0)
        if fallback_count:
            lines.append(
                f"- {summary['category']} | {summary['seller']} | search fallback found {fallback_count} candidate links | {summary['url']}"
            )
        else:
            lines.append(
                f"- {summary['category']} | {summary['seller']} | {summary['deal_count']} sale matches | {summary['url']}"
            )
    lines.append("")

    if report["fallback_hits"]:
        lines.append("## Search Fallback Links")
        lines.append("")
        current_category = None
        for hit in report["fallback_hits"]:
            if hit["category"] != current_category:
                current_category = hit["category"]
                lines.append(f"### {current_category}")
                lines.append("")
            snippet = f" | {hit['snippet']}" if hit["snippet"] else ""
            lines.append(
                f"- {hit['title']} | {hit['seller']} | {hit['url']}{snippet}"
            )
        lines.append("")

    if report["failures"]:
        lines.append("## Fetch Issues")
        lines.append("")
        for failure in report["failures"]:
            lines.append(
                f"- {failure['category']} | {failure['seller']} | {failure['error']} | {failure['url']}"
            )
        lines.append("")

    lines.append("## Notes")
    lines.append("")
    lines.append(f"- Replica alert rule: under ${REPLICA_MAX_PRICE:.0f}.")
    lines.append(f"- Authentic alert rule: under ${AUTHENTIC_MAX_PRICE:.0f}.")
    lines.append("- Items can also qualify if they appear to be 25%+ off or are found on an official sale collection page.")
    lines.append("- Promo codes are tracked when detected on-page. Shipping-only or loyalty promos are shown but not applied to item price.")
    lines.append("- If a retailer changes markup or blocks automated fetches, that seller will appear under Fetch Issues.")
    lines.append("- Seller pages can vary by region and inventory can change between runs.")
    lines.append("")
    return "\n".join(lines)


def format_promo_summary(deal: dict) -> str:
    if not deal.get("promo_description"):
        return "no promo detected"
    if deal.get("promo_applied") and deal.get("effective_price") is not None:
        code = f"code {deal['promo_code']}" if deal.get("promo_code") else "promo"
        return f"{code} => effective ${deal['effective_price']:.2f}"
    if deal.get("promo_code"):
        return f"promo seen: {deal['promo_code']}"
    return "promo seen"


def write_outputs(report: dict) -> list[Path]:
    date_stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    json_path = Path(f"jersey_sale_report_{date_stamp}.json")
    md_path = Path(f"jersey_sale_report_{date_stamp}.md")
    latest_json_path = Path("jersey_sale_report_latest.json")
    latest_md_path = Path("jersey_sale_report_latest.md")

    json_text = json.dumps(report, indent=2)
    md_text = render_markdown(report)

    for path, content in (
        (json_path, json_text),
        (md_path, md_text),
        (latest_json_path, json_text),
        (latest_md_path, md_text),
    ):
        path.write_text(content, encoding="utf-8")

    return [json_path, md_path, latest_json_path, latest_md_path]


def main() -> int:
    report = build_report()
    for path in write_outputs(report):
        print(path)
    print(f"{len(report['deals'])} deals")
    print(f"{len(report['failures'])} failures")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
