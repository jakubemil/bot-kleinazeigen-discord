import re
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "de-AT,de;q=0.9,en;q=0.8",
}


def _extract_price(card) -> str:
    for el in card.find_all(["span", "p", "div", "strong", "h3"]):
        txt = " ".join(el.get_text(" ", strip=True).split())
        if not txt or len(txt) > 30:
            continue
        if ("€" in txt or "EUR" in txt) and re.search(r"\d", txt):
            return txt

    full_txt = " ".join(card.get_text(" ", strip=True).split())
    match = re.search(r"(€\s*[\d\.\s]+|[\d\.\s]+\s*€)", full_txt)
    if match:
        return " ".join(match.group(0).split())
    return "Brak ceny"


def _extract_image(card) -> str | None:
    for img_el in card.select("picture source, picture img, img"):
        for attr in ("src", "data-src", "srcset", "data-srcset"):
            val = img_el.get(attr)
            if not val or val.startswith("data:"):
                continue
            raw_img = val.split(",")[0].strip().split(" ")[0]
            resolved = urljoin("https://www.willhaben.at", raw_img)
            if not resolved.endswith(".svg") and "placeholder" not in resolved.lower():
                return resolved
    return None


def fetch_willhaben_ads(search_url: str) -> list[dict]:
    if not search_url:
        return []

    resp = requests.get(search_url, headers=HEADERS, timeout=15)
    resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "html.parser")
    seen_ids = set()
    ads = []

    for link_el in soup.select("a[href]"):
        href = link_el.get("href", "")
        if "/iad/gebrauchtwagen/d/" not in href:
            continue

        clean_path = href.split("?")[0].rstrip("/")
        id_match = re.search(r"-(\d+)$", clean_path)
        if not id_match:
            continue

        raw_id = id_match.group(1)
        if raw_id in seen_ids:
            continue
        seen_ids.add(raw_id)

        full_url = urljoin("https://www.willhaben.at", clean_path + "/")

        # Karta to sam link <a> lub jego najbliższy kontener
        card = link_el if len(link_el.get_text(strip=True)) > 20 else (link_el.find_parent(["article", "li", "div"]) or link_el)

        title_el = card.select_one("h2, h3, h4")
        if title_el:
            title = " ".join(title_el.get_text(" ", strip=True).split())
        else:
            raw_text = " ".join(card.get_text(" ", strip=True).split())
            title = raw_text[:90] if raw_text else "Nowe ogłoszenie"

        price = _extract_price(card)
        img_url = _extract_image(card)

        ads.append({
            "id": f"wh_{raw_id}",
            "source": "Willhaben",
            "color": 0x00A1E0,  # błękit Willhaben
            "title": title,
            "price": price,
            "url": full_url,
            "image_url": img_url,
        })

    return ads