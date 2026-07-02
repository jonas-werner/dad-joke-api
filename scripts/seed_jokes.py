"""
Build src/jokes.json from hand-curated joke lists.

The seed data combines the original CURATED_JOKES list below with the larger
source-attributed batch in scripts/curated_extra_jokes.json. The jokes were
sourced from public dad-joke APIs, permissively licensed joke datasets, and
public r/dadjokes threads (see scripts/sources.json), then deduped and lightly
normalized. We do NOT claim authorship of the underlying gags -- many are
widely-circulated dad jokes shared by the community over the years. The API
landing page and the README credit the source collections explicitly.

Run:
    .venv/bin/python scripts/seed_jokes.py

Idempotent: produces a stable src/jokes.json (sorted by content-hash ID) so
re-running with the same input doesn't reorder commits.
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT_PATH = REPO_ROOT / "src" / "jokes.json"
SOURCES_PATH = REPO_ROOT / "scripts" / "sources.json"
EXTRA_JOKES_PATH = REPO_ROOT / "scripts" / "curated_extra_jokes.json"


def normalize_for_hash(joke: str) -> str:
    s = joke.lower()
    s = re.sub(r"[^\w\s]", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def joke_id(joke: str) -> str:
    return hashlib.sha256(normalize_for_hash(joke).encode("utf-8")).hexdigest()[:8]


def load_extra_jokes() -> list[str]:
    """Load source-attributed extra jokes while keeping this generator simple."""
    data = json.loads(EXTRA_JOKES_PATH.read_text(encoding="utf-8"))
    jokes: list[str] = []
    for item in data:
        if isinstance(item, str):
            jokes.append(item)
            continue
        if isinstance(item, dict) and isinstance(item.get("joke"), str):
            jokes.append(item["joke"])
            continue
        raise TypeError(f"unsupported joke entry in {EXTRA_JOKES_PATH}: {item!r}")
    return jokes


# --- The curated, rephrased master list ----------------------------------
# Lightly edited from the source threads for distinctness. Order here is
# irrelevant: the output is sorted by ID for stable diffs.

CURATED_JOKES: list[str] = [
    # --- Long-form (from the three single-joke source threads) -----------
    "My therapist told me to write letters to the people who hurt me the most, and then burn them. OK, but what do I do with the letters?",
    "Two cowboys are lost in the desert. One spots a tree draped in bacon. \u201cA bacon tree! We\u2019re saved!\u201d he yells, sprinting over \u2014 only to be cut down by gunfire. Turns out it wasn\u2019t a bacon tree. It was a hambush.",
    "I ordered a chicken and an egg from Amazon. I\u2019ll let you know.",
    # Bonus from the cowboys thread comments
    "A rancher asked me to help round up his 18 cows. I said sure, that\u2019ll be 20 cows.",

    # --- Wordplay & puns -------------------------------------------------
    "I\u2019m reading a book about anti-gravity. Honestly? Can\u2019t put it down.",
    "Don\u2019t trust atoms. They make up literally everything.",
    "Told my wife she was drawing her eyebrows on a bit too high. She looked surprised.",
    "I used to play piano by ear. These days I use my hands.",
    "I tell dad jokes but I\u2019m not actually a dad. So I guess I\u2019m a faux pa.",
    "Spring is here \u2014 I got so excited I wet my plants.",
    "I\u2019m on a seafood diet. I see food, and then I eat it.",
    "I\u2019m so good at sleeping I can do it with my eyes closed.",
    "I\u2019ve started a band called 1023 MB. We still haven\u2019t got a gig.",
    "RIP boiled water. You will be mist.",
    "The past, the present, and the future walked into a bar. It was tense.",
    "Justice is a dish best served cold. If it were warm, it\u2019d just be water.",
    "Two goldfish are in a tank. One turns to the other and asks, \u201cAny idea how to drive this thing?\u201d",
    "Two guys walked into a bar. The third guy ducked.",
    "I\u2019m afraid for the calendar. Its days are numbered.",
    "I told my doctor I keep hearing buzzing. He said it\u2019s probably just a bug going around.",
    "I knew a guy who collected candy canes. They were all in mint condition.",
    "A cheeseburger walked into a bar. The bartender said, \u201cSorry, we don\u2019t serve food here.\u201d",
    "A brain walked into a bar. The bartender said, \u201cSorry, you\u2019re out of your head.\u201d",
    "I tried to catch some fog earlier. I mist.",
    "I lost my job at the bank on day one. A woman asked me to check her balance, so I pushed her over.",
    "I sold my vacuum cleaner the other day \u2014 it was just gathering dust.",
    "I made a pencil with two erasers. It was pointless.",
    "Want to hear a joke about paper? Never mind, it\u2019s tearable.",
    "My wife asked me to sync her phone, so I threw it in the ocean.",
    "I bought some shoes from a drug dealer. I don\u2019t know what he laced them with, but I\u2019ve been tripping all day.",
    "Why did the scarecrow get a promotion? He was outstanding in his field.",
    "Why don\u2019t skeletons fight each other? They don\u2019t have the guts.",
    "Why don\u2019t eggs tell jokes? They\u2019d crack each other up.",
    "Why did the bicycle fall over? It was two-tired.",
    "Why did the math book look so sad? Too many problems.",
    "Why don\u2019t scientists trust stairs? They\u2019re always up to something.",
    "Why did the coffee file a police report? It got mugged.",
    "Why did the coach go to the bank? To get his quarter back.",
    "Why was the rookie cop assigned to track down the cannibal? The more seasoned officers had already been eaten.",
    "Why are elevator jokes so good? They work on so many levels.",
    "Why are spiders such good developers? They\u2019re comfortable on the web.",
    "Why couldn\u2019t the pony sing? She was a little hoarse.",
    "Why don\u2019t you ever see elephants hiding in trees? Because they\u2019re really good at it.",

    # --- "What do you call..." ------------------------------------------
    "What do you call a fake noodle? An impasta.",
    "What do you call a bear with no teeth? A gummy bear.",
    "What do you call a fish in a bowtie? Sofishticated.",
    "What do you call cheese that isn\u2019t yours? Nacho cheese.",
    "What do you call an elephant that doesn\u2019t matter? An irrelephant.",
    "What do you call two octopuses that look identical? Itenticle.",
    "What do you call two monkeys sharing one Amazon account? Prime mates.",
    "What do you call a snowman having a tantrum? A meltdown.",
    "What do you call a hot dog on wheels? Fast food.",
    "What do you call a factory that only makes okay products? A satisfactory.",
    "What do you call a belt made entirely of watches? A waist of time.",
    "What do you call a lazy kangaroo? A pouch potato.",
    "What do you call someone with no body and no nose? Nobody knows.",
    "What do you call a dog that does magic tricks? A labracadabrador.",
    "What do you call a pile of cats? A meowtain.",
    "What do you call a fish with no eyes? A fsh.",

    # --- "What did the X say..." -----------------------------------------
    "What did the ocean say to the beach? Nothing, it just waved.",
    "What did the zero say to the eight? Nice belt.",
    "What did one wall say to the other? Meet you at the corner.",
    "What did one plate say to the other? Tonight, dinner\u2019s on me.",
    "What did one hat say to the other? You stay here \u2014 I\u2019ll go on ahead.",
    "What did the buffalo say when his son left for college? Bison.",
    "What did the air conditioner say when it met a celebrity? I\u2019m a big fan.",
    "What did the janitor yell when he jumped out of the closet? Supplies!",
    "What did the drummer name his twin daughters? Anna One, Anna Two.",
    "What did the police officer say to his bellybutton? You\u2019re under a vest.",
    "What did the husband say to his wife right after LASIK? Aren\u2019t you a sight for sore eyes.",
    "What did the skeleton order at the bar? A beer and a mop.",
    "What did the two slices of bread say at their wedding? It was loaf at first sight.",
    "What did the French chef get his wife for Valentine\u2019s Day? A hug and a quiche.",

    # --- "How do you / How does..." --------------------------------------
    "How do you organize a space party? You planet.",
    "How do you make a tissue dance? Put a little boogie in it.",
    "How do you make holy water? You boil the hell out of it.",
    "How does a penguin build its house? Igloos it together.",
    "How does the moon cut its hair? Eclipse it.",
    "How do celebrities stay cool? They have a lot of fans.",
    "How do you tell an alligator from a crocodile? You\u2019ll see one later, the other in a while.",

    # --- Single-line zingers ---------------------------------------------
    "I\u2019m reading a horror novel in braille. Something bad is about to happen \u2014 I can feel it.",
    "I have a joke about chemistry, but I doubt it\u2019ll get a reaction.",
    "I have a joke about construction. I\u2019m still working on it.",
    "I have a great joke about pizza, but it\u2019s a little cheesy.",
    "I know plenty of jokes about retired people. None of them work.",
    "I\u2019ve got a few jokes about umbrellas, but they tend to go over people\u2019s heads.",
    "I told a joke about time travel, but you guys didn\u2019t like it.",
    "I tried to write a joke about boxing. I think I missed the punchline.",
    "Inflation is really getting out of hand \u2014 but that\u2019s just my five cents.",
    "It hurts to say this, but I have a sore throat.",
    "Sundays are always a little sad. Yesterday, on the other hand, was a sad-er-day.",
    "This graveyard is packed. People must be dying to get in.",
    "Cooking out this weekend? Don\u2019t forget the pickle. It\u2019s kind of a big dill.",
    "When two vegans get into an argument, is it still beef?",
    "When you have a bladder infection, urine trouble.",
    "It takes guts to be an organ donor.",
    "Sore throats are a real pain in the neck.",
    "If a kid refuses to nap, are they guilty of resisting a rest?",
    "Whenever I try to eat healthy a chocolate bar looks at me and Snickers.",
    "Stop searching for the perfect match. Just use a lighter.",
    "I\u2019d tell you a UDP joke, but you might not get it.",
    "I can\u2019t believe I got fired from the calendar factory. All I did was take a day off.",
    "I used to be addicted to soap. I\u2019m clean now.",
    "I used to hate facial hair, but then it grew on me.",

    # --- "Where..." / "Which..." ----------------------------------------
    "Where do boats go when they\u2019re sick? The boat doc.",
    "Where do fruits go on vacation? Pear-is.",
    "Where do young trees go to school? Elementree.",
    "Which state has the most streets? Rhode Island.",
    "Which bear is the most condescending? A pan-duh.",

    # --- Misc -----------------------------------------------------------
    "Dogs can\u2019t operate MRI machines. But catscan.",
    "I don\u2019t trust those trees over there. They look kind of shady.",
    "I named my dogs Rolex and Timex. They\u2019re my watchdogs.",
    "My dog swallowed a handful of Scrabble tiles. I think this could spell disaster.",
    "If April showers bring May flowers, what do May flowers bring? Pilgrims.",
    "If athletes get athlete\u2019s foot, what do astronauts get? Missile toe.",
    "What\u2019s brown and sticky? A stick.",
    "What\u2019s orange and sounds like a parrot? A carrot.",
    "What\u2019s red and smells like blue paint? Red paint.",
    "What kind of music do chiropractors listen to? Hip pop.",
    "Did you hear about the restaurant on the moon? Great food. No atmosphere.",
    "Did you hear about the circus fire? It was in tents.",
    "Did you hear they finally arrested the devil? They got him on possession.",
    "Did you hear the rumor about butter? Never mind \u2014 I shouldn\u2019t spread it.",
    "Did you know corduroy pillows are back in style? They\u2019re making headlines.",
    "I got hit on the head with a can of Coke. Fortunately, it was a soft drink.",
    "My wife asked me to grab six cans of Sprite from the shop. I got home and realized I\u2019d picked 7-up.",
    "My dad got fired as a road worker for stealing. I refused to believe he could do such a thing \u2014 but when I got home, the signs were all there.",
    "If you see a robbery at an Apple Store, does that make you an iWitness?",
    "I have a chicken-proof lawn. It\u2019s impeccable.",
    "I\u2019m really good at chess. I just can\u2019t play it.",
    "I bought the world\u2019s worst thesaurus yesterday. Not only is it terrible, it\u2019s also terrible.",
    "Why did the invisible man turn down the job offer? He couldn\u2019t see himself doing it.",
    "Wife says I never listen \u2014 or something like that.",
]


def main() -> int:
    sources = json.loads(SOURCES_PATH.read_text(encoding="utf-8"))

    # Dedupe by ID in case a curated entry collides.
    by_id: dict[str, dict] = {}
    duplicates: list[str] = []
    for joke in CURATED_JOKES + load_extra_jokes():
        text = re.sub(r"\s+", " ", joke).strip()
        jid = joke_id(text)
        if jid in by_id:
            duplicates.append(text)
            continue
        by_id[jid] = {"id": jid, "joke": text}

    if duplicates:
        print(
            f"warning: {len(duplicates)} duplicate(s) detected by content hash and skipped:",
            file=__import__("sys").stderr,
        )
        for d in duplicates:
            print(f"  - {d}", file=__import__("sys").stderr)

    items = sorted(by_id.values(), key=lambda x: x["id"])

    # Source URLs intentionally NOT echoed in the public attribution payload
    # (they live in scripts/sources.json for internal tracking). This keeps the
    # public response compact and avoids broadcasting specific Reddit threads
    # from every API call.
    _ = sources  # touched only to surface schema errors on missing file
    payload = {
        "version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "attribution": {
            "notice": (
                "These jokes were collected from public dad-joke APIs, "
                "permissively licensed joke datasets, and public r/dadjokes "
                "threads, then curated and normalized for distinctness. I do "
                "not claim authorship of the underlying gags \u2014 most are "
                "widely-circulated dad jokes shared by the community over the "
                "years. If you authored one of these and would like it removed "
                "or credited differently, please open an issue."
            ),
        },
        "count": len(items),
        "jokes": items,
    }

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {len(items)} jokes to {OUT_PATH.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
