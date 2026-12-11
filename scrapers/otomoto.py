from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "pl-PL,pl;q=0.9",
}


def fetch_otomoto_ads(search_url: str) -> list[dict]:
    if not search_url:
        return []

    resp = requests.get(search_url, headers=HEADERS, timeout=15)
    resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "html.parser")
    cards = soup.select("article[data-id]") or soup.select("main article")
    ads = []

    for card in cards:
        link_el = card.select_one("a[href]")
        if not link_el:
            continue

        href = link_el.get("href", "")
        full_url = urljoin("https://www.otomoto.pl", href)

        raw_id = card.get("data-id") or full_url.rstrip("/").split("-")[-1].replace(".html", "")
        if not raw_id:
            continue

        title_el = card.select_one("h1, h2, h3")
        title = title_el.get_text(" ", strip=True) if title_el else "Nowe ogłoszenie"

        price = "Brak ceny"
        for el in card.find_all(["span", "p", "h3"]):
            txt = el.get_text(strip=True)
            if txt in ("PLN", "zł"):
                parent_txt = " ".join(el.parent.get_text(" ", strip=True).split())
                if any(ch.isdigit() for ch in parent_txt) and not parent_txt.startswith("-"):
                    price = parent_txt
                    break

        img_el = card.select_one("picture source, picture img, img")
        img_url = None
        if img_el:
            for attr in ("src", "data-src", "srcset", "data-srcset"):
                val = img_el.get(attr)
                if val and not val.startswith("data:"):
                    raw_img = val.split(",")[0].strip().split(" ")[0]
                    resolved = urljoin("https://www.otomoto.pl", raw_img)
                    if not resolved.endswith(".svg"):
                        img_url = resolved
                        break

        ads.append({
            "id": f"oto_{raw_id}",
            "source": "Otomoto",
            "color": 0xC82814,  # czerwień Otomoto
            "title": title,
            "price": price,
            "url": full_url,
            "image_url": img_url,
        })

    return ads