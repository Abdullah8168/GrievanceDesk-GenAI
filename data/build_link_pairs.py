"""Builds data/link_pairs.jsonl: labelled complaint pairs for duplicate / related / unrelated linking.

Pairs are generated from hand-written problem templates in English, Roman Urdu and Urdu so that the label is
correct by construction:
  duplicate = same problem, same place (different wording or language)
  related   = same problem at a different place, OR a different problem at the same place
  unrelated = different problem and different place
Run: python data/build_link_pairs.py"""
import json
import random
from pathlib import Path

BUILDINGS = [  # (english gold, roman urdu form, urdu form)
    ("Room 214, Block C", "Room 214 Block C", "بلاک سی کے کمرہ 214"),
    ("Room 12, Hostel 3", "Hostel 3 ke Room 12", "ہاسٹل 3 کے کمرہ 12"),
    ("Room 18, Hostel 3", "Hostel 3 ke Room 18", "ہاسٹل 3 کے کمرہ 18"),
    ("Library", "library", "لائبریری"),
    ("Lab 5", "Lab 5", "لیب 5"),
    ("Hostel 4", "Hostel 4", "ہاسٹل 4"),
    ("Block A", "Block A", "بلاک اے"),
]
GATES = [("Gate 1", "Gate 1", "گیٹ 1"), ("Gate 2", "Gate 2", "گیٹ 2")]
ROUTES = [("Route 7", "Route 7", "روٹ 7"), ("Route 9", "Route 9", "روٹ 9"), ("Route 12", "Route 12", "روٹ 12")]

PROBLEMS = {  # key: (category, places, [english variants], roman, urdu)
    "power": ("maintenance", BUILDINGS, ["No electricity in {en} since last night",
                                         "{en} has had a power outage since yesterday evening"],
              "{ro} mein kal raat se bijli nahi hai", "{ur} میں کل رات سے بجلی نہیں ہے"),
    "leak": ("maintenance", BUILDINGS, ["Water is leaking from the ceiling in {en}",
                                        "The roof of {en} is dripping water"],
             "{ro} ki chhat se paani tapak raha hai", "{ur} کی چھت سے پانی ٹپک رہا ہے"),
    "ac": ("maintenance", BUILDINGS, ["The AC in {en} is not working", "{en}: air conditioner is broken, no cooling"],
           "{ro} ka AC kharab hai", "{ur} کا اے سی خراب ہے"),
    "fan": ("maintenance", BUILDINGS, ["The fan in {en} is broken", "{en} ceiling fan stopped working"],
            "{ro} ka pankha kharab hai", "{ur} کا پنکھا خراب ہے"),
    "water": ("maintenance", BUILDINGS, ["There is no water in the washrooms of {en}",
                                         "Washroom taps in {en} are dry, no water supply"],
              "{ro} ke washroom mein paani nahi aa raha", "{ur} کے واش روم میں پانی نہیں آ رہا"),
    "wifi": ("it_network", BUILDINGS, ["WiFi is not working in {en}", "Internet is down in {en}"],
             "{ro} mein wifi nahi chal raha", "{ur} میں وائی فائی نہیں چل رہا"),
    "projector": ("it_network", BUILDINGS, ["The projector in {en} is broken", "{en} projector shows no display"],
                  "{ro} ka projector kharab hai", "{ur} کا پروجیکٹر خراب ہے"),
    "guard": ("security", GATES, ["There is no security guard at {en}", "{en} is left unguarded"],
              "{ro} par koi guard nahi hota", "{ur} پر کوئی گارڈ نہیں ہوتا"),
    "parking_full": ("security", GATES, ["Cars are parked blocking {en}", "{en} is blocked by parked cars"],
                     "{ro} ke samne gaariyan khari hoti hain", "{ur} کے سامنے گاڑیاں کھڑی ہوتی ہیں"),
    "bus_missed": ("transport", ROUTES, ["The {en} bus did not come this morning", "{en} bus never showed up today"],
                   "{ro} ki bus aaj subah nahi aayi", "{ur} کی بس آج صبح نہیں آئی"),
    "bus_late": ("transport", ROUTES, ["The {en} bus is always late", "{en} bus arrives 30 minutes late every day"],
                 "{ro} ki bus roz late aati hai", "{ur} کی بس روز دیر سے آتی ہے"),
}


def phrase(problem: str, place: tuple, form: str) -> tuple[str, str]:
    _, _, en, ro, ur = PROBLEMS[problem]
    en_p, ro_p, ur_p = place
    if form == "en1":
        return en[0].format(en=en_p), "en"
    if form == "en2":
        return en[1].format(en=en_p), "en"
    if form == "ro":
        return ro.format(ro=ro_p), "roman_ur"
    return ur.format(ur=ur_p), "ur"


def main(seed: int = 7, n_each: int = 50) -> None:
    rng = random.Random(seed)
    forms = ["en1", "en2", "ro", "ur"]
    pairs, seen = [], set()

    def add(p1, l1, p2, l2, label):
        f1, f2 = rng.sample(forms, 2) if label == "duplicate" else (rng.choice(forms), rng.choice(forms))
        a, la = phrase(p1, l1, f1)
        b, lb = phrase(p2, l2, f2)
        key = (a, b)
        if key in seen or a == b:
            return False
        seen.add(key)
        pairs.append({"a": a, "b": b, "a_category": PROBLEMS[p1][0], "b_category": PROBLEMS[p2][0],
                      "a_location": l1[0], "b_location": l2[0], "label": label, "a_lang": la, "b_lang": lb,
                      "cross_language": la != lb})
        return True

    keys = list(PROBLEMS)
    counts = {"duplicate": 0, "related": 0, "unrelated": 0}
    while min(counts.values()) < n_each:
        p = rng.choice(keys)
        places = PROBLEMS[p][1]
        kind = rng.choice(["duplicate", "related_place", "related_problem", "unrelated"])
        if kind == "duplicate" and counts["duplicate"] < n_each:
            l = rng.choice(places)
            counts["duplicate"] += add(p, l, p, l, "duplicate")
        elif kind == "related_place" and counts["related"] < n_each:      # same problem, different place
            l1, l2 = rng.sample(places, 2)
            counts["related"] += add(p, l1, p, l2, "related")
        elif kind == "related_problem" and counts["related"] < n_each:    # same place, different problem
            others = [q for q in keys if q != p and PROBLEMS[q][1] is places]
            if others:
                l = rng.choice(places)
                counts["related"] += add(p, l, rng.choice(others), l, "related")
        elif kind == "unrelated" and counts["unrelated"] < n_each:
            q = rng.choice([k for k in keys if k != p])
            l1 = rng.choice(places)
            l2 = rng.choice([x for x in PROBLEMS[q][1] if x[0] != l1[0]])
            counts["unrelated"] += add(p, l1, q, l2, "unrelated")
    out = Path(__file__).parent / "link_pairs.jsonl"
    out.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in pairs) + "\n", encoding="utf-8")
    print(len(pairs), counts, "cross-language duplicates:",
          sum(p["cross_language"] for p in pairs if p["label"] == "duplicate"))


if __name__ == "__main__":
    main()
