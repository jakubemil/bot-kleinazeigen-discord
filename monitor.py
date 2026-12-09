import json
import os
import time
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv

load_dotenv()

WEBHOOK_URL = os.getenv("DISCORD_WEBHOOK_URL")
SEARCH_URL = "https://www.kleinanzeigen.de/s-autos/dodge/sortierung:neuste/c216+autos.marke_s:dodge"
SEEN_FILE = "seen_ids.json"
CHECK_INTERVAL_SECONDS = 30 

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )
}


def load_seen_ids() -> set[str]:
    if not os.path.exists(SEEN_FILE):
        return set()
    with open(SEEN_FILE, "r", encoding="utf-8") as f:
        return set(json.load(f))


def save_seen_ids(seen_ids: set[str]) -> None:
    with open(SEEN_FILE, "w", encoding="utf-8") as f:
        json.dump(sorted(seen_ids), f, indent=2)


def fetch_ads() -> list[dict]:
    resp = requests.get(SEARCH_URL, headers=HEADERS, timeout=15)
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

        ads.append(
            {
                "id": str(ad_id),
                "title": title,
                "url": full_url,
                "image_url": img_url,
                "price": price,
            }
        )

    return ads


def send_discord_alert(ad: dict) -> None:
    if not WEBHOOK_URL:
        print("Brak DISCORD_WEBHOOK_URL w pliku .env!")
        return

    embed = {
        "title": ad["title"][:250],
        "url": ad["url"],
        "color": 5763719,
        "description": "Pojawiło się nowe ogłoszenie pasujące do filtrów!",
        "fields": [{"name": "Cena", "value": ad["price"], "inline": True}]
    }

    if ad.get("image_url"):
        embed["image"] = {"url": ad["image_url"]}

    payload = {
        "username": "Auto Radar",
        "embeds": [embed],
    }

    resp = requests.post(WEBHOOK_URL, json=payload, timeout=10)
    if resp.status_code == 204:
        print(f"Wysłano na Discorda: {ad['title']}")
    else:
        print(f"Błąd Discorda ({resp.status_code}): {resp.text}")


def main() -> None:
    seen_ids = load_seen_ids()
    print(f"Start monitora. Wczytano {len(seen_ids)} wcześniejszych ID.")

    while True:
        try:
            ads = fetch_ads()
            new_ads = [ad for ad in ads if ad["id"] not in seen_ids]
            print(f"Znaleziono {len(ads)} ofert, z tego nowych: {len(new_ads)}")

            for ad in new_ads:
                send_discord_alert(ad)
                seen_ids.add(ad["id"])

            if new_ads:
                save_seen_ids(seen_ids)

        except Exception as e:
            print("Wystąpił błąd podczas sprawdzania:", e)

        print(f"Czekam {CHECK_INTERVAL_SECONDS} s do kolejnego sprawdzenia...")
        time.sleep(CHECK_INTERVAL_SECONDS)


if __name__ == "__main__":
    main()