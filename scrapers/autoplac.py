import re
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


def _find_offer_container(link_el):
    curr = link_el.parent
    best = None
    for _ in range(6):
        if not curr or curr.name in ("body", "main", "html"):
            break
        offer_links = [
            a.get("href", "") for a in curr.select("a[href]")
            if "/oferta/" in a.get("href", "") or "/ogloszenie/" in a.get("href", "")
        ]
        unique_links = {u.split("?")[0] for u in offer_links}
        if len(unique_links) == 1:
            best = curr
        elif len(unique_links) > 1:
            break
        curr = curr.parent
    return best or link_el





def _extract_price(container) -> str:
    candidates = []
    for el in container.find_all(["p", "span", "div", "strong", "h3", "h4"]):
        txt = " ".join(el.get_text(" ", strip=True).split())
        if not txt or len(txt) > 40:
            continue
        low = txt.lower()
        if "rata" in low or "/msc" in low or "zobacz" in low:
            continue
        if ("zł" in low or "pln" in low) and re.search(r"\d", txt):
            candidates.append(txt)

    if not candidates:
        return "Brak ceny"
    candidates.sort(key=len)
    return candidates[0]


def fetch_autoplac_ads(search_url: str) -> list[dict]:
    if not search_url:
        return []

    resp = requests.get(search_url, headers=HEADERS, timeout=15)
    resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "html.parser")
    seen_hrefs = set()
    ads = []

    for link_el in soup.select("a[href]"):

        
        href = link_el.get("href", "")
        if "/oferta/" not in href and "/ogloszenie/" not in href:
            continue

        clean_path = href.split("?")[0].rstrip("/")
        if not clean_path or clean_path in seen_hrefs:
            continue
        seen_hrefs.add(clean_path)

        full_url = urljoin("https://autoplac.pl", href)
        raw_id = clean_path.split("/")[-1]
        if not raw_id:
            continue

        container = _find_offer_container(link_el)

        title_el = container.select_one("h2, h3, h4")
        title = title_el.get_text(" ", strip=True) if title_el else link_el.get_text(" ", strip=True)
        title = " ".join(title.split()) or "Nowe ogłoszenie"

        price = _extract_price(container)

        img_el = container.select_one("picture source, picture img, img")
        img_url = None
        for img_el in container.select("picture source, picture img, img"):
            for attr in ("src", "data-src", "srcset", "data-srcset"):
                val = img_el.get(attr)
                if not val or val.startswith("data:"):
                    continue
                raw_img = val.split(",")[0].strip().split(" ")[0]
                resolved = urljoin("https://autoplac.pl", raw_img)
                if (
                    "cdn.autoplac.pl/v1/p/" in resolved
                    and "/v1/p/dl/" not in resolved
                    and not resolved.endswith(".svg")
                ):
                    img_url = resolved
                    break
            if img_url:
                break

        ads.append({
            "id": f"ap_{raw_id}",
            "source": "Autoplac",
            "color": 0x1E6FEB,
            "title": title,
            "price": price,
            "url": full_url,
            "image_url": img_url,
        })

        

    return ads