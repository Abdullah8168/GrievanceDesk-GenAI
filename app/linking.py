"""Duplicate vs related complaint linking.

Definitions (labelling guideline section 4):
  DUPLICATE - same problem AND same exact place (or both have no place and the text is near-identical),
              same category, both open. Linked under one Issue; each complaint keeps its own ID/complainant/status.
  RELATED   - same place but a different problem, OR the same problem at a different place.
              Shown to staff as related; handled independently.
  UNRELATED - neither.
The location check is deterministic: if room/block/route/gate numbers differ, complaints are never duplicates.
Sensitive complaints are never linked."""
import json
import re
from datetime import datetime, timedelta, timezone

import numpy as np

from . import config, db, embeddings

STOP = {"the", "of", "near", "area", "in", "at", "no", "number", "floor", "side", "main", "university", "campus"}
ORDINAL = {"1st": "first", "2nd": "second", "3rd": "third", "4th": "fourth", "ground": "ground"}


def loc_tokens(loc: str | None) -> set[str]:
    if not loc:
        return set()
    toks = re.split(r"[^a-z0-9]+", loc.lower())
    return {ORDINAL.get(t, t) for t in toks if t and t not in STOP}


def loc_relation(a: str | None, b: str | None) -> str:
    """same | same_area | different | unknown"""
    ta, tb = loc_tokens(a), loc_tokens(b)
    if not ta or not tb:
        return "unknown"
    if ta == tb:
        return "same"
    na, nb = {t for t in ta if any(ch.isdigit() for ch in t)}, {t for t in tb if any(ch.isdigit() for ch in t)}
    if ta < tb or tb < ta:
        return "same_area"          # e.g. "Hostel 3" vs "Room 12, Hostel 3"
    if na and nb and na != nb:
        return "different"          # e.g. Room 8 vs Room 18, Route 7 vs Route 9
    return "same" if len(ta & tb) / len(ta | tb) >= 0.6 else "different"


def classify_pair(sim: float, cat_a: str, cat_b: str, loc_a: str | None, loc_b: str | None) -> tuple[str, str]:
    rel = loc_relation(loc_a, loc_b)
    same_cat = cat_a == cat_b
    if same_cat and rel == "same" and sim >= config.DUP_THRESHOLD:
        return "duplicate", f"same category, same place, similarity {sim:.2f}"
    if same_cat and rel == "unknown" and sim >= config.DUP_THRESHOLD_NO_LOC:
        return "duplicate", f"same category, no conflicting place, similarity {sim:.2f}"
    if rel in {"same", "same_area"} and sim >= config.RELATED_THRESHOLD * 0.5:
        return "related", f"same place ({rel}), different problem (similarity {sim:.2f})"
    if same_cat and sim >= config.RELATED_THRESHOLD:
        return "related", f"similar problem at a different/unknown place (similarity {sim:.2f}, place {rel})"
    return "unrelated", f"similarity {sim:.2f}, place {rel}"


def link_text(c: dict) -> str:
    """English summary + original text with Roman-Urdu spelling normalised (summaries help cross-language matching).
    If the summary is just a copy of the text (keyword fallback), use the text once."""
    from .classifier import normalise
    text, summary = c.get("text") or "", c.get("summary") or ""
    base = text if not summary or summary.rstrip(".") in text else f"{summary} || {text}"
    return normalise(base).strip()


def index_complaint(cid: int) -> None:
    c = db.get_complaint(cid)
    if embeddings.available():
        db.save_embedding(cid, embeddings.embed([link_text(c)])[0].tolist())


def similarities(text: str, others: list[dict]) -> np.ndarray:
    if not others:
        return np.zeros(0)
    if embeddings.available():
        vecs = []
        for o in others:
            row = db.one("SELECT vector FROM embeddings WHERE complaint_id = ?", (o["id"],))
            vecs.append(json.loads(row["vector"]) if row else embeddings.embed([link_text(o)])[0].tolist())
        return np.array(vecs, dtype=np.float32) @ embeddings.embed([text])[0]
    return embeddings.tfidf_similarity([text], [link_text(o) for o in others])[0]


def find_links(cid: int) -> dict:
    """Classify the new complaint against recent open, non-sensitive complaints."""
    c = db.get_complaint(cid)
    if c["sensitive"]:
        return {"duplicate_of": None, "related": [], "method": "skipped (sensitive)"}
    since = (datetime.now(timezone.utc) - timedelta(days=config.LINK_WINDOW_DAYS)).isoformat(timespec="seconds")
    others = db.list_complaints("id != ? AND sensitive = 0 AND created_at >= ? AND status NOT IN ('CLOSED') "
                                "AND category IS NOT NULL", (cid, since), limit=1000)
    sims = similarities(link_text(c), others)
    dups, related = [], []
    for o, s in zip(others, sims):
        kind, reason = classify_pair(float(s), c["category"], o["category"], c["location"], o["location"])
        if kind == "duplicate" and o["status"] != "RESOLVED":
            dups.append((float(s), o, reason))
        elif kind in {"related", "duplicate"}:
            related.append((float(s), o, reason))
    dups.sort(key=lambda x: -x[0])
    related.sort(key=lambda x: -x[0])
    return {"duplicate_of": dups[0][1]["id"] if dups else None,
            "duplicate_score": round(dups[0][0], 3) if dups else None,
            "duplicate_reason": dups[0][2] if dups else None,
            "related": [{"id": o["id"], "score": round(s, 3), "reason": r, "summary": o["summary"]}
                        for s, o, r in related[:5]],
            "method": "embedding" if embeddings.available() else "tfidf"}


def attach_to_issue(cid: int, original_id: int, score: float, reason: str) -> int:
    orig = db.get_complaint(original_id)
    issue_id = orig["issue_id"]
    if not issue_id:
        issue_id = db.execute("INSERT INTO issues (created_at, title, category, location, department, status) "
                              "VALUES (?,?,?,?,?,?)", (db.now_iso(), orig["summary"], orig["category"],
                                                       orig["location"], orig["department"], "OPEN"))
        db.update_complaint(original_id, issue_id=issue_id)
        db.audit(original_id, "system", "issue_created", {"issue_id": issue_id})
    db.update_complaint(cid, issue_id=issue_id)
    db.execute("INSERT INTO links (created_at, a_id, b_id, type, score, reason) VALUES (?,?,?,?,?,?)",
               (db.now_iso(), cid, original_id, "duplicate", score, reason))
    db.audit(cid, "system", "linked_duplicate", {"issue_id": issue_id, "original": original_id, "score": score,
                                                 "reason": reason}, public=True)
    return issue_id


def record_related(cid: int, related: list[dict]) -> None:
    for r in related:
        db.execute("INSERT INTO links (created_at, a_id, b_id, type, score, reason) VALUES (?,?,?,?,?,?)",
                   (db.now_iso(), cid, r["id"], "related", r["score"], r["reason"]))
    if related:
        db.audit(cid, "system", "related_found", related)


def links_for(cid: int) -> list[dict]:
    return db.query("""SELECT l.*, c.summary, c.status, c.department FROM links l
                       JOIN complaints c ON c.id = CASE WHEN l.a_id = ? THEN l.b_id ELSE l.a_id END
                       WHERE (l.a_id = ? OR l.b_id = ?) AND c.sensitive = 0 ORDER BY l.type, l.score DESC""",
                    (cid, cid, cid))


def issue_members(issue_id: int) -> list[dict]:
    return db.list_complaints("issue_id = ?", (issue_id,), order="id ASC")
