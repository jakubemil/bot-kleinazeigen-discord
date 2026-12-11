from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )
}


def fetch_kleinanzeigen_ads(search_url: str) -> list[dict]:
    if not search_url:
        return []

    resp = requests.get(search_url, headers=HEADERS, timeout=15)
    resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "html.parser")
    ads = []

    for card in soup.select("article"):
        link_tag = card.select_one("a[href]")
        if not link_tag:
            continue

        euro_el = next((el for el in card.select("p, span") if "€" in el.get_text()), None)
        price = " ".join(euro_el.get_text(" ", strip=True).split()) if euro_el else "Brak ceny"

        href = link_tag.get("href", "")
        full_url = urljoin("https://www.kleinanzeigen.de", href)

        ad_id = card.get("data-adid") or full_url.rstrip("/").split("/")[-1]
        if not ad_id:
            continue

        title_tag = card.select_one("h2, h3") or link_tag
        title = title_tag.get_text(" ", strip=True) or "Nowe ogłoszenie"

        img_tag = card.select_one("img")
        img_url = None
        if img_tag:
            img_url = img_tag.get("data-src") or img_tag.get("src")
            if img_url:
                img_url = urljoin("https://www.kleinanzeigen.de", img_url)

        ads.append({
            "id": f"kl_{ad_id}",
            "source": "Kleinanzeigen",
            "color": 0x86B817,
            "title": title,
            "price": price,
            "url": full_url,
            "image_url": img_url,
        })

    return ads