#!/usr/bin/env python3
"""
Kyureki Generator v1.4
- Works out today's microseason (1-72) from the sun's position
- Copies that season's saved image and dithers it for e-ink display
- Fetches today's Rokuyō from the official calendar
- Saves images and data.json into kyureki/

v1.3 scraped the image from kurashikata.com, which went blank on 2026-12-08.
The images now live in kyureki/microseason_images/seasons/NN.jpg. Seasons 53
and 56-65 were never captured; the page shows only the name for those. To add
one, save it in that folder under its season number.
"""

import json
import math
import os
import shutil
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import requests
from bs4 import BeautifulSoup
from PIL import Image

ROKUYO_CALENDAR_URL = "https://rokuyo.org/rokuyo/calendar.php"

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
KYUREKI_DIR = os.path.join(REPO_ROOT, "kyureki")
MICROSEASON_IMAGES_DIR = os.path.join(KYUREKI_DIR, "microseason_images")
SEASONS_DIR = os.path.join(MICROSEASON_IMAGES_DIR, "seasons")
DATA_FILE = os.path.join(KYUREKI_DIR, "data.json")
IMAGE_NORMAL = os.path.join(MICROSEASON_IMAGES_DIR, "current_microseason.jpg")
IMAGE_DITHERED = os.path.join(
    MICROSEASON_IMAGES_DIR, "current_microseason_dithered.jpg")

JST = timezone(timedelta(hours=9))

# The page shows the date here, not the date on the (UTC) build server
LOCAL_TZ = ZoneInfo("America/Denver")

ROKUYO_MAP = {
    "se": "Sensho",
    "to": "Tomobiki",
    "sm": "Sakimake",
    "bu": "Butsumetsu",
    "ta": "Taian",
    "sk": "Shakku",
}

# -------------------------
# Microseason
# -------------------------

# Season 1 first
MICROSEASONS = [
    ("東風解凍", "East wind melts the ice"),
    ("黄鶯睍睆", "Bush warblers sing"),
    ("魚上氷", "Fish emerge from the ice"),
    ("土脉潤起", "Rain moistens the soil"),
    ("霞始靆", "Mist starts to linger"),
    ("草木萌動", "Grass sprouts, trees bud"),
    ("蟄虫啓戸", "Hibernating insects surface"),
    ("桃始笑", "First peach blossoms"),
    ("菜虫化蝶", "Caterpillars become butterflies"),
    ("雀始巣", "Sparrows start to nest"),
    ("桜始開", "First cherry blossoms"),
    ("雷乃発声", "Distant thunder"),
    ("玄鳥至", "Swallows return"),
    ("鴻雁北", "Wild geese fly north"),
    ("虹始見", "First rainbows"),
    ("葭始生", "First reeds sprout"),
    ("霜止出苗", "Last frost, rice seedlings grow"),
    ("牡丹華", "Peonies bloom"),
    ("蛙始鳴", "Frogs start singing"),
    ("蚯蚓出", "Worms surface"),
    ("竹笋生", "Bamboo shoots sprout"),
    ("蚕起食桑", "Silkworms feast on mulberry leaves"),
    ("紅花栄", "Safflowers bloom"),
    ("麦秋至", "Wheat ripens"),
    ("蟷螂生", "Praying mantises hatch"),
    ("腐草為蛍", "Rotten grass becomes fireflies"),
    ("梅子黄", "Plums turn yellow"),
    ("乃東枯", "Self-heal withers"),
    ("菖蒲華", "Irises bloom"),
    ("半夏生", "Crow-dipper sprouts"),
    ("温風至", "Warm winds blow"),
    ("蓮始開", "First lotus blossoms"),
    ("鷹乃学習", "Hawks learn to fly"),
    ("桐始結花", "Paulownia trees produce seeds"),
    ("土潤溽暑", "Earth is damp, air is humid"),
    ("大雨時行", "Great rains sometimes fall"),
    ("涼風至", "Cool winds blow"),
    ("寒蝉鳴", "Evening cicadas sing"),
    ("蒙霧升降", "Thick fog descends"),
    ("綿柎開", "Cotton flowers open"),
    ("天地始粛", "Heat starts to die down"),
    ("禾乃登", "Rice ripens"),
    ("草露白", "Dew glistens white on grass"),
    ("鶺鴒鳴", "Wagtails sing"),
    ("玄鳥去", "Swallows leave"),
    ("雷乃収声", "Thunder ceases"),
    ("蟄虫坏戸", "Insects hole up underground"),
    ("水始涸", "Farmers drain fields"),
    ("鴻雁来", "Wild geese return"),
    ("菊花開", "Chrysanthemums bloom"),
    ("蟋蟀在戸", "Crickets chirp around the door"),
    ("霜始降", "First frost"),
    ("霎時施", "Light rains sometimes fall"),
    ("楓蔦黄", "Maple leaves and ivy turn yellow"),
    ("山茶始開", "Camellias bloom"),
    ("地始凍", "Land starts to freeze"),
    ("金盞香", "Daffodils bloom"),
    ("虹蔵不見", "Rainbows hide"),
    ("朔風払葉", "North wind blows the leaves from the trees"),
    ("橘始黄", "Tachibana citrus starts to turn yellow"),
    ("閉塞成冬", "Cold sets in, winter begins"),
    ("熊蟄穴", "Bears start hibernating in their dens"),
    ("鱖魚群", "Salmon gather and swim upstream"),
    ("乃東生", "Self-heal sprouts"),
    ("麋角解", "Elk shed their antlers"),
    ("雪下出麦", "Wheat sprouts under snow"),
    ("芹乃栄", "Parsley flourishes"),
    ("水泉動", "Springs thaw"),
    ("雉始雊", "Pheasants start to call"),
    ("款冬華", "Butterburs bud"),
    ("水沢腹堅", "Ice thickens on streams"),
    ("鶏始乳", "Hens start laying eggs"),
]

def solar_longitude(moment):
    """Apparent solar longitude in degrees (good to about 0.01)"""
    j2000 = datetime(2000, 1, 1, 12, tzinfo=timezone.utc)
    n = (moment - j2000).total_seconds() / 86400
    mean_lon = 280.460 + 0.9856474 * n
    anomaly = math.radians(357.528 + 0.9856003 * n)
    return (mean_lon + 1.915 * math.sin(anomaly)
            + 0.020 * math.sin(2 * anomaly)) % 360


def microseason_number(day):
    """Season 1 starts at 315 degrees (Risshun); each season spans 5.

    A season begins on the Japanese calendar day the sun crosses its boundary,
    so measure at the end of that day.
    """
    end_of_day = datetime(day.year, day.month, day.day,
                          tzinfo=JST) + timedelta(days=1)
    return int(((solar_longitude(end_of_day) - 315) % 360) // 5) + 1


def dither_image(img):
    """Dither image to 7-color e-ink palette"""
    palette = [
        0, 0, 0,        # Black
        255, 255, 255,  # White
        255, 0, 0,      # Red
        255, 255, 0,    # Yellow
        0, 0, 255,      # Blue
        0, 255, 0,      # Green
        255, 140, 0     # Orange
    ]
    palette += [0] * (768 - len(palette))

    palette_img = Image.new("P", (1, 1))
    palette_img.putpalette(palette)

    return img.convert("RGB").quantize(
        palette=palette_img,
        dither=Image.Dither.FLOYDSTEINBERG
    ).convert("RGB")


def update_microseason_image(season):
    """Publish this season's image; return False if we don't have it"""
    source = os.path.join(SEASONS_DIR, f"{season:02d}.jpg")
    if not os.path.exists(source):
        print(f"No image for season {season}; showing its name only")
        # Don't leave another season's picture behind
        for path in (IMAGE_NORMAL, IMAGE_DITHERED):
            if os.path.exists(path):
                os.remove(path)
        return False

    shutil.copyfile(source, IMAGE_NORMAL)
    with Image.open(source) as img:
        dither_image(img).save(IMAGE_DITHERED, "JPEG", quality=95)
    return True

# -------------------------
# Rokuyo scraping
# -------------------------

def get_rokuyo(day):
    # Ask for the month explicitly: the default page is whatever month it is in
    # Japan, and it also lists the following month
    resp = requests.post(ROKUYO_CALENDAR_URL, timeout=30,
                         data={"selmon": day.month, "selyer": day.year})
    resp.raise_for_status()

    soup = BeautifulSoup(resp.content, "html.parser")
    heading = soup.find("th", class_="mmmyyyy",
                        string=day.strftime("%B %Y"))
    if heading is None:
        raise RuntimeError(f"Rokuyo calendar for {day:%B %Y} not found")

    for td in heading.find_parent("table").find_all("td"):
        parts = list(td.stripped_strings)
        if len(parts) == 2 and parts[0] == str(day.day):
            return ROKUYO_MAP[parts[1].lower()]

    raise RuntimeError(f"Rokuyo for {day:%Y-%m-%d} not found")

# -------------------------
# Main
# -------------------------

def main():
    now = datetime.now(LOCAL_TZ)
    season = microseason_number(now)
    kanji, english = MICROSEASONS[season - 1]
    rokuyo = get_rokuyo(now)
    has_image = update_microseason_image(season)

    images = "microseason_images/current_microseason"
    data = {
        "date": now.strftime("%A, %B %d, %Y"),
        "rokuyo": rokuyo,
        "season": season,
        "season_name": kanji,
        "season_english": english,
        "image": f"{images}.jpg" if has_image else None,
        "dithered_image": f"{images}_dithered.jpg" if has_image else None,
    }

    # Leave the file alone if nothing changed, so reruns don't add commits
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, encoding="utf-8") as f:
            old = json.load(f)
        old.pop("generated_at", None)
        if old == data:
            print("Already up to date")
            return

    data["generated_at"] = datetime.now(timezone.utc).isoformat()
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"Kyureki artifacts generated in {KYUREKI_DIR}")


if __name__ == "__main__":
    main()
