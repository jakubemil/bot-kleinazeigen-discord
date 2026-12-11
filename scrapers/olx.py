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








def fetch_olx_ads(search_url: str) -> list[dict]:
    if not search_url:
        return []

    resp = requests.get(search_url, headers=HEADERS, timeout=15)
    resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "html.parser")
    cards = soup.select('[data-cy="l-card"]') or soup.select("div[data-testid='l-card']")
    ads = []

    for card in cards:
        link_el = card.select_one("a[href]")
        if not link_el:
            continue

        href = link_el.get("href", "")
        full_url = urljoin("https://www.olx.pl", href)

        raw_id = card.get("id") or full_url.rstrip("/").split("/")[-1].replace(".html", "")
        if not raw_id:
            continue

        title_el = card.select_one("h4, h6, h2, h3")
        title = title_el.get_text(" ", strip=True) if title_el else "Nowe ogłoszenie"

        price_el = card.select_one('[data-testid="ad-price"]') or next(
            (el for el in card.select("p, span") if "zł" in el.get_text()), None
        )
        price = " ".join(price_el.get_text(" ", strip=True).split()) if price_el else "Brak ceny"

        img_el = card.select_one("img")
        img_url = None
        if img_el:
            src = img_el.get("data-src") or img_el.get("src")
            if (not src or src.startswith("data:")) and img_el.get("srcset"):
                src = img_el.get("srcset").split(",")[0].strip().split(" ")[0]
            if src and not src.startswith("data:"):
                img_url = urljoin("https://www.olx.pl", src)
                
        

        ads.append({
            "id": f"olx_{raw_id}",
            "source": "OLX",
            "color": 0x002F34,  # ciemny turkus OLX
            "title": title,
            "price": price,
            "url": full_url,
            "image_url": img_url,
        })

    return ads