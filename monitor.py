import json
import random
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
WEBHOOK_URL_2 = os.getenv("DISCORD_WEBHOOK_URL_2") or WEBHOOK_URL




PROFILES = [
    {
        "name": "Auto 1",
        "webhook": WEBHOOK_URL,
        "sources": [
            ("Kleinanzeigen", fetch_kleinanzeigen_ads, os.getenv("SEARCH_URL_klein")),
            ("OLX", fetch_olx_ads, os.getenv("SEARCH_URL_olx")),
            ("Otomoto", fetch_otomoto_ads, os.getenv("SEARCH_URL_otomoto")),
            ("Autoplac", fetch_autoplac_ads, os.getenv("SEARCH_URL_autoplac")),
            ("Willhaben", fetch_willhaben_ads, os.getenv("SEARCH_URL_willhaben")),
            ("AutoScout24", fetch_autoscout_ads, os.getenv("SEARCH_URL_autoscout")),
        ],
    },
    {
        "name": "Auto 2",
        "webhook": WEBHOOK_URL_2,
        "sources": [
            ("Kleinanzeigen", fetch_kleinanzeigen_ads, os.getenv("SEARCH_URL_klein2")),
            ("OLX", fetch_olx_ads, os.getenv("SEARCH_URL_olx2")),
            ("Otomoto", fetch_otomoto_ads, os.getenv("SEARCH_URL_otomoto2")),
            ("Autoplac", fetch_autoplac_ads, os.getenv("SEARCH_URL_autoplac2")),
            ("Willhaben", fetch_willhaben_ads, os.getenv("SEARCH_URL_willhaben2")),
            ("AutoScout24", fetch_autoscout_ads, os.getenv("SEARCH_URL_autoscout2")),
        ],
    },
]





SEEN_FILE = "seen_ids.json"
CHECK_INTERVAL_SECONDS = 300


def load_seen_ids() -> set[str]:
    if not os.path.exists(SEEN_FILE):
        return set()
    with open(SEEN_FILE, "r", encoding="utf-8") as f:
        return set(json.load(f))


def save_seen_ids(seen_ids: set[str]) -> None:
    with open(SEEN_FILE, "w", encoding="utf-8") as f:
        json.dump(sorted(seen_ids), f, indent=2)


def collect_all_ads() -> list[dict]:
    all_ads = []

    for profile in PROFILES:
        webhook = profile["webhook"]
        profile_name = profile["name"]

        for name, fetch_fn, url in profile["sources"]:
            if not url:
                continue
            try:
                ads = fetch_fn(url)
                print(f"[{profile_name} | {name}] Pobrano: {len(ads)}")
                for ad in ads:
                    ad_copy = dict(ad)
                    ad_copy["webhook_url"] = webhook
                    ad_copy["seen_key"] = (
                        f"{profile_name}:{ad_copy['id']}"
                        if webhook != WEBHOOK_URL
                        else ad_copy["id"]
                    )
                    all_ads.append(ad_copy)
            except Exception as e:
                print(f"[{profile_name} | {name}] Błąd pobierania: {e}")

            time.sleep(random.uniform(2.5, 5.0))

    return all_ads


def send_discord_alert(ad: dict) -> bool:
    target_webhook = ad.get("webhook_url") or WEBHOOK_URL
    if not target_webhook:
        print("Brak URL webhooka Discorda w pliku .env!")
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
        resp = requests.post(target_webhook, json=payload, timeout=10)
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
        new_ads = [
            ad for ad in ads
            if ad.get("seen_key", ad["id"]) not in seen_ids
        ]
        print(f"Łącznie znaleziono {len(ads)} ofert, nowych: {len(new_ads)}")

        for ad in new_ads:
            seen_key = ad.get("seen_key", ad["id"])
            if send_discord_alert(ad):
                seen_ids.add(seen_key)
                save_seen_ids(seen_ids)  # zapisuj na bieżąco po każdej wysyłce

        print(f"Czekam {CHECK_INTERVAL_SECONDS} s do kolejnego sprawdzenia...")
        time.sleep(CHECK_INTERVAL_SECONDS)


if __name__ == "__main__":
    main()