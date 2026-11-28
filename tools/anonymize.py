"""Anonymise real complaints collected with consent before they are stored in the repository or used for evaluation.

Input CSV columns: consent (yes/no), text, [any other columns are dropped]
Output JSONL: {"id", "text", "source": "real"} with
  - names after common markers (my name is / mera naam / main ... hoon) -> [NAME]
  - roll numbers (21i-0708, 21I0708, F2021-123 ...) -> [ROLL]
  - phone numbers, emails, CNICs -> [PHONE] / [EMAIL] / [CNIC]
  - room numbers are replaced CONSISTENTLY (Room 214 -> Room R1 everywhere in the file) so duplicate detection
    and location extraction can still be evaluated without revealing where a student lives.
Rows without consent == yes are skipped.

Usage: python tools/anonymize.py raw.csv data/real_complaints.jsonl
"""
import csv
import json
import re
import sys

PATTERNS = [
    (re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.]+\b"), "[EMAIL]"),
    (re.compile(r"\b\d{5}-\d{7}-\d\b"), "[CNIC]"),
    (re.compile(r"(\+92|0)3\d{2}[- ]?\d{7}\b"), "[PHONE]"),
    (re.compile(r"\b\d{2}[a-zA-Z][- ]?\d{4}\b|\b[fF]\d{4}[- ]?\d{2,4}\b"), "[ROLL]"),
    (re.compile(r"(?i)\b(my name is|mera naam|i am|main)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)"), r"\1 [NAME]"),
    (re.compile(r"(میرا نام)\s+\S+(\s+\S+)?"), r"\1 [NAME]"),
]
ROOM = re.compile(r"(?i)\b(room|kamra|r\.?)\s*(no\.?\s*)?(\d{1,4}[a-z]?)\b")


def anonymise(text: str, room_map: dict) -> str:
    for pat, rep in PATTERNS:
        text = pat.sub(rep, text)

    def room(m):
        key = m.group(3).lower()
        room_map.setdefault(key, f"R{len(room_map) + 1}")
        return f"{m.group(1)} {room_map[key]}"
    text = ROOM.sub(room, text)
    text = re.sub(r"(کمرہ)\s*(نمبر\s*)?\d+", lambda m: f"{m.group(1)} [ROOM]", text)
    return text


def main(src: str, dst: str) -> None:
    room_map: dict = {}
    out, skipped = [], 0
    with open(src, encoding="utf-8-sig") as f:
        for i, row in enumerate(csv.DictReader(f), 1):
            if (row.get("consent") or "").strip().lower() not in {"yes", "y", "true", "1"}:
                skipped += 1
                continue
            out.append({"id": f"real-{i}", "text": anonymise(row["text"].strip(), room_map), "source": "real"})
    with open(dst, "w", encoding="utf-8") as f:
        f.write("\n".join(json.dumps(x, ensure_ascii=False) for x in out) + "\n")
    print(f"wrote {len(out)} anonymised complaints to {dst}; skipped {skipped} without consent")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
