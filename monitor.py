import json
import os
import time
import requests
from dotenv import load_dotenv


from scrapers.kleinanzeigen import fetch_kleinanzeigen_ads
from scrapers.olx import fetch_olx_ads
from scrapers.otomoto import fetch_otomoto_ads
from scrapers.autoplac import fetch_autoplac_ads
from scrapers.willhaben import fetch_willhaben_ads
from scrapers.autoscout import fetch_autoscout_ads

load_dotenv()

WEBHOOK_URL = os.getenv("DISCORD_WEBHOOK_URL")
SEARCH_URL_KLEIN = os.getenv("SEARCH_URL_klein")
SEARCH_URL_OLX = os.getenv("SEARCH_URL_olx")
SEARCH_URL_OTOMOTO = os.getenv("SEARCH_URL_otomoto")
SEARCH_URL_AUTOPLAC = os.getenv("SEARCH_URL_autoplac")
SEARCH_URL_WILLHABEN = os.getenv("SEARCH_URL_willhaben")
SEARCH_URL_AUTOSCOUT = os.getenv("SEARCH_URL_autoscout")

SEEN_FILE = "seen_ids.json"
CHECK_INTERVAL_SECONDS = 30


def load_seen_ids() -> set[str]:
    if not os.path.exists(SEEN_FILE):
        return set()
    with open(SEEN_FILE, "r", encoding="utf-8") as f:
        return set(json.load(f))


def save_seen_ids(seen_ids: set[str]) -> None:
    with open(SEEN_FILE, "w", encoding="utf-8") as f:
        json.dump(sorted(seen_ids), f, indent=2)


def collect_all_ads() -> list[dict]:
    sources = [
        ("Kleinanzeigen", fetch_kleinanzeigen_ads, SEARCH_URL_KLEIN),
        ("OLX", fetch_olx_ads, SEARCH_URL_OLX),
        ("Otomoto", fetch_otomoto_ads, SEARCH_URL_OTOMOTO),
        ("Autoplac", fetch_autoplac_ads, SEARCH_URL_AUTOPLAC),
        ("Willhaben", fetch_willhaben_ads, SEARCH_URL_WILLHABEN),
        ("AutoScout24", fetch_autoscout_ads, SEARCH_URL_AUTOSCOUT),
    ]
    all_ads = []

    for name, fetch_fn, url in sources:
        if not url:
            continue
        try:
            ads = fetch_fn(url)
            print(f"[{name}] Pobrano: {len(ads)}")
            all_ads.extend(ads)
        except Exception as e:
            print(f"[{name}] Błąd pobierania: {e}")

    return all_ads


def send_discord_alert(ad: dict) -> bool:
    if not WEBHOOK_URL:
        print("Brak DISCORD_WEBHOOK_URL w pliku .env!")
        return False

    embed = {
        "title": ad["title"],
        "url": ad["url"],
        "color": ad.get("color", 0x5865F2),
        "fields": [
            {"name": "Cena", "value": ad["price"], "inline": True},
            {"name": "Źródło", "value": ad.get("source", "Nieznane"), "inline": True},
        ],
    }
    if ad.get("image_url"):
        embed["image"] = {"url": ad["image_url"]}

    payload = {
        "username": f"Radar • {ad.get('source', 'Oferty')}",
        "embeds": [embed],
    }

    while True:
        resp = requests.post(WEBHOOK_URL, json=payload, timeout=10)
        if resp.status_code in (200, 204):
            print(f"Wysłano na Discorda: [{ad['source']}] {ad['title']}")
            time.sleep(2.2)  # bezpieczny odstęp, żeby nie dostać 429
            return True
        if resp.status_code == 429:
            retry_after = resp.json().get("retry_after", 2)
            print(f"Limit Discorda (429) — czekam {retry_after}s...")
            time.sleep(float(retry_after) + 0.5)
            continue

        print(f"Błąd Discorda ({resp.status_code}): {resp.text}")
        return False


def main() -> None:
    seen_ids = load_seen_ids()
    print(f"Start monitora. Wczytano {len(seen_ids)} wcześniejszych ID.")

    while True:
        ads = collect_all_ads()
        new_ads = [ad for ad in ads if ad["id"] not in seen_ids]
        print(f"Łącznie znaleziono {len(ads)} ofert, nowych: {len(new_ads)}")

        for ad in new_ads:
            if send_discord_alert(ad):
                seen_ids.add(ad["id"])
                save_seen_ids(seen_ids)  # zapisuj na bieżąco po każdej wysyłce

        print(f"Czekam {CHECK_INTERVAL_SECONDS} s do kolejnego sprawdzenia...")
        time.sleep(CHECK_INTERVAL_SECONDS)


if __name__ == "__main__":
    main()