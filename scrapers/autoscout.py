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
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "de-DE,de;q=0.9,en-US;q=0.8,en;q=0.7",
    "Referer": "https://www.autoscout24.de/",
}

UUID_RE = re.compile(r"([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})$", re.I)


def _extract_price(text: str) -> str:
    match = re.search(r"€\s*[\d\.\s]+", text)
    if match:
        return " ".join(match.group(0).split())
    return "Brak ceny"


def _upgrade_image_url(img_url: str | None) -> str | None:
    if not img_url:
        return None
    # Podmiana małych miniatur (np. 250x188) na większy rozmiar z CDN AutoScout24
    return re.sub(r"/\d+x\d+\.(webp|jpg|jpeg)$", r"/480x360.\1", img_url, flags=re.I)


def _extract_image_from_card(card) -> str | None:
    for el in card.select("picture source, picture img, img"):
        for attr in ("src", "data-src", "srcset", "data-srcset"):
            val = el.get(attr)
            if not val or val.startswith("data:"):
                continue
            first = val.split(",")[0].strip().split(" ")[0]
            if "pictures.autoscout24.net" in first:
                return _upgrade_image_url(urljoin("https://www.autoscout24.de", first))
    return None


def fetch_autoscout_ads(search_url: str) -> list[dict]:
    if not search_url:
        return []

    resp = requests.get(search_url, headers=HEADERS, timeout=15)
    resp.raise_for_status()

    html = resp.text
    soup = BeautifulSoup(html, "html.parser")
    articles = soup.select("article")

    raw_paths = re.findall(r"/angebote/[^\s\"'<>\\]+", html)
    unique_paths = []
    seen_uuids = set()

    for path in raw_paths:
        clean_path = path.split("?")[0].rstrip("/")
        m = UUID_RE.search(clean_path)
        if not m:
            continue
        uid = m.group(1).lower()
        if uid in seen_uuids:
            continue
        seen_uuids.add(uid)
        unique_paths.append((uid, clean_path))

    ads = []
    for idx, (uid, clean_path) in enumerate(unique_paths):
        full_url = urljoin("https://www.autoscout24.de", clean_path)

        # Dopasowanie po UUID w HTML karty, z fallbackiem po indeksie
        matched_article = None
        for art in articles:
            if uid in str(art).lower():
                matched_article = art
                break
        if matched_article is None and idx < len(articles):
            matched_article = articles[idx]

        title = "Nowe ogłoszenie"
        price = "Brak ceny"
        img_url = None

        if matched_article is not None:
            heading = matched_article.select_one("h2, h3")
            if heading:
                title = " ".join(heading.get_text(" ", strip=True).split())
            card_text = " ".join(matched_article.get_text(" ", strip=True).split())
            price = _extract_price(card_text)
            img_url = _extract_image_from_card(matched_article)

        if title == "Nowe ogłoszenie":
            slug = clean_path.split("/")[-1]
            slug_no_uuid = UUID_RE.sub("", slug).strip("-")
            if slug_no_uuid:
                title = slug_no_uuid.replace("-", " ")[:100]

        ads.append({
            "id": f"as_{uid}",
            "source": "AutoScout24",
            "color": 0xF59E0B,  # bursztynowy akcent AutoScout24
            "title": title,
            "price": price,
            "url": full_url,
            "image_url": img_url,
        })

    return ads