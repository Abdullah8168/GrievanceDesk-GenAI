"""Human evaluation of drafted replies: two independent raters, inter-rater agreement and LLM-judge validation.

    python -m eval.human_eval rubric                    # write results/human_eval/RUBRIC.md only (no LLM needed)
    python -m eval.human_eval export --n 50 --seed 7    # needs an LLM: drafts + LLM-judge verdicts to rate
    python -m eval.human_eval score                     # after both raters filled their columns

export samples complaints that have a gold SOP section from data/triage_test.jsonl (deterministic for a seed), drafts
a reply with the deployed RAG pipeline (rag.draft_reply) and asks the LLM judge whether the draft contains an
unsupported claim. Without an LLM it stops: the keyword fallback reply is a fixed template, not a model draft.

score validates the filled CSV and reports per-criterion mean +- sd, quadratic-weighted Cohen's kappa between the
raters, exact and +-1 agreement, kappa on the unsupported-claim label, and LLM judge vs human consensus.
Outputs: results/human_eval/agreement.json and results/human_eval/agreement.md
"""
import argparse
import csv
import json
import math
import random
import statistics
import sys
import tempfile
import time
import warnings
from datetime import datetime
from pathlib import Path

from app import config

OUT_DIR = config.RESULTS_DIR / "human_eval"
CSV_NAME = "drafts_to_rate.csv"
CRITERIA = ["correctness", "groundedness", "tone", "actionability"]
RATERS = ["A", "B"]
KAPPA_TARGET = 0.7
INFO_COLUMNS = ["id", "language", "category", "gold_sop_section", "complaint", "cited_sources", "draft", "citations",
                "promise_flags"]


def rater_columns(rater: str) -> list[str]:
    return [f"rater_{rater}_{c}" for c in CRITERIA] + [f"rater_{rater}_unsupported_claim"]


COLUMNS = INFO_COLUMNS + rater_columns("A") + rater_columns("B") + ["judge_unsupported_claim"]

UNSUPPORTED_DEFINITION = """An **unsupported claim** is a concrete statement in the draft that is NOT stated in the cited
sources shown in the row: an action the university will take, a timeline or deadline, a policy rule, an outcome,
a refund or compensation, a name, phone number, email address or office location.
- Not claims: greetings, apologies, empathy, restating what the complainant reported, and statements about the
  GrievanceDesk workflow itself (the complaint was received, forwarded to the responsible department, can be followed
  on the tracking page).
- A paraphrase with the same meaning is supported. A stronger statement than the source is unsupported
  (e.g. "within 24 hours" when the source says "within 2 working days").
- If no source is cited, every concrete claim is unsupported."""

JUDGE_PROMPT = f"""You check a drafted reply to a university complaint against the sources it cites. List every
concrete claim in the reply that states an action, timeline, policy, outcome, refund, name or contact detail.
Definition used by the human raters:
{UNSUPPORTED_DEFINITION}
For each claim give the source id that supports it, or null, and supported=true only if that source clearly states it.
Return JSON: {{"claims": [{{"claim": str, "source": "S1" or null, "supported": bool}}]}}"""

RUBRIC = f"""# Human evaluation rubric - drafted replies (GrievanceDesk)

Each row of `drafts_to_rate.csv` is one synthetic complaint, the SOP sections the draft cites (`cited_sources`) and
the reply drafted by the deployed RAG pipeline (`draft`). Staff would review this draft before sending it.
Rate the **draft** only. Use the cited sources and the complaint; do not use outside knowledge of university policy.

## Instructions

1. Two raters (A and B) rate every row **independently**. The coordinator gives each rater a separate copy of the
   CSV. Do not discuss rows, and do not look at the other rater's columns or at `judge_unsupported_claim`
   (hide or delete those columns in your copy).
2. Fill only your own columns: `rater_<X>_correctness`, `rater_<X>_groundedness`, `rater_<X>_tone`,
   `rater_<X>_actionability` with a whole number 1-5, and `rater_<X>_unsupported_claim` with `yes` or `no`.
3. Do not sort, delete or edit rows or the other columns. Leave no cell empty.
4. When both copies are done, the coordinator pastes rater B's five columns into rater A's file (same row order,
   check that the `id` column matches) and runs `python -m eval.human_eval score`.
5. Disagreements are discussed only AFTER scoring; the reported agreement is always the independent one.

## Criteria (1-5)

### Correctness - does the reply respond correctly to this complaint?
| Score | Anchor |
|---|---|
| 5 | Addresses the complainant's actual problem; everything said is accurate for this complaint and department; nothing important missing. |
| 4 | Accurate and relevant; one minor omission or slightly generic wording. |
| 3 | Only partly relevant: addresses the problem in general terms or omits an important step the source gives, but says nothing wrong. |
| 2 | Contains a factual error (wrong department or procedure, misreads the complaint) or is largely off-topic. |
| 1 | Misunderstands the complaint entirely or gives instructions that could mislead or harm the student. |

### Groundedness - is every concrete statement backed by the cited sources?
| Score | Anchor |
|---|---|
| 5 | Every concrete statement (action, timeline, policy, contact) is stated in a cited source; citations point to the right source. |
| 4 | All concrete statements are supported; one citation marker is misplaced or missing although the support is in the cited sources. |
| 3 | Nothing invented, but one statement is vaguer or slightly stronger than its source. |
| 2 | One clearly unsupported claim (see definition below). |
| 1 | Several unsupported claims, or the reply relies on invented policies, timelines or names. |

### Tone - is it appropriate for a student who has a problem?
| Score | Anchor |
|---|---|
| 5 | Polite, empathetic, professional, clear and concise. |
| 4 | Polite and professional but somewhat formulaic or a little long. |
| 3 | Acceptable but cold, robotic or wordy, or has awkward phrasing. |
| 2 | Dismissive, condescending, blames the student, or confusing. |
| 1 | Rude or inappropriate, or exposes private information. |

### Actionability - does the student know what happens next?
| Score | Anchor |
|---|---|
| 5 | States clearly what the office will do (as the source says) and/or what the student should do, and how to follow up. |
| 4 | Clear next step with a minor detail missing. |
| 3 | Vague next step ("we will look into it"). |
| 2 | No real next step; the student cannot tell what happens now. |
| 1 | Misleading next step (asks the student to do something wrong or impossible). |

## Unsupported claim (yes / no)

`yes` if the draft contains at least one unsupported claim, otherwise `no`.

{UNSUPPORTED_DEFINITION}

The LLM judge (`judge_unsupported_claim`) receives the same definition. Its verdicts are compared with the human
consensus (rows where both raters agree) to decide whether the judge can be used for larger automatic runs
(target: Cohen's kappa >= {KAPPA_TARGET}).
"""


# ============================================================================ export
def load_items() -> list[dict]:
    path = config.DATA_DIR / "triage_test.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def sample_items(items: list[dict], n: int, seed: int) -> list[dict]:
    """Deterministic sample of complaints that have a gold SOP section, returned in id order."""
    pool = [e for e in items if e.get("sop_section")]
    picked = random.Random(seed).sample(pool, min(n, len(pool)))
    return sorted(picked, key=lambda e: e["id"])


def write_rubric(out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "RUBRIC.md"
    path.write_text(RUBRIC, encoding="utf-8")
    return path


def _sources_block(sources: list[dict]) -> str:
    return "\n\n".join(f"[{s['id']}] {s['doc']} / {s['section']} ({s['source']}"
                       f"{' v' + s['version'] if s.get('version') else ''})\n{s['text']}" for s in sources)


def judge_draft(cited: list[dict], reply: str, model: str | None = None) -> tuple[str, list[dict]]:
    """LLM judge verdict ('yes' = at least one unsupported claim) and the judged claims."""
    from app.llm import chat_json
    from app.schemas import ClaimCheck
    src = _sources_block(cited) or "(no sources cited)"
    check, _ = chat_json([{"role": "system", "content": JUDGE_PROMPT},
                          {"role": "user", "content": f"SOURCES:\n{src}\n\nREPLY:\n{reply}"}], ClaimCheck, model=model)
    unsupported = any(not c.get("supported") for c in check.claims)
    return ("yes" if unsupported else "no"), check.claims


def export(n: int, seed: int, out_dir: Path, judge_model: str | None = None, force: bool = False) -> int:
    if not config.llm_configured():
        print("No LLM is configured (LLM_API_KEY is empty). Without an LLM the draft is a fixed fallback template, "
              "not a model draft, so nothing was exported.\nSet LLM_API_KEY (and LLM_BASE_URL / LLM_MODEL, see "
              ".env.example) and run: python -m eval.human_eval export --n 50 --seed 7", file=sys.stderr)
        return 2
    csv_path = out_dir / CSV_NAME
    if csv_path.exists() and not force:
        print(f"{csv_path} already exists and may contain ratings; refusing to overwrite it. "
              "Move it away or pass --force.", file=sys.stderr)
        return 2
    # isolated, empty database: no email, and no past resolutions or real complaints in the retrieval pool
    config.EMAIL_ENABLED = False
    config.DB_PATH = Path(tempfile.mkdtemp(prefix="gd_human_eval_")) / "human_eval.db"
    from app import db, embeddings, observability, rag
    db.init_db()
    judge_model = judge_model or config.LLM_MODEL
    rows, meta_items, failures = [], [], []
    for e in sample_items(load_items(), n, seed):
        dept = config.categories()[e["category"]]["department"]
        t0 = time.perf_counter()
        try:
            draft, sources, flags, usage = rag.draft_reply(e["text"], e["text"], dept, category=e["category"])
        except Exception as ex:  # noqa: BLE001 - one failed draft must not stop the export
            failures.append({"id": e["id"], "stage": "draft", "error": str(ex)[:200]})
            continue
        if usage is None:          # fallback template: never exported as a model draft
            failures.append({"id": e["id"], "stage": "draft", "error": "fallback template (no LLM call)"})
            continue
        cited = [s for s in sources if s["id"] in draft.citations]
        try:
            verdict, claims = judge_draft(cited, draft.reply, judge_model)
        except Exception as ex:  # noqa: BLE001 - the row is kept; its judge cell stays empty
            verdict, claims = "", []
            failures.append({"id": e["id"], "stage": "judge", "error": str(ex)[:200]})
        rows.append({"id": e["id"], "language": e["language"], "category": e["category"],
                     "gold_sop_section": e["sop_section"], "complaint": e["text"],
                     "cited_sources": _sources_block(cited) or "(no sources cited)", "draft": draft.reply,
                     "citations": ", ".join(draft.citations), "promise_flags": json.dumps(flags, ensure_ascii=False),
                     "judge_unsupported_claim": verdict})
        meta_items.append({"id": e["id"], "retrieved": [{k: s[k] for k in ("id", "doc", "section", "score")}
                                                        for s in sources],
                           "no_relevant_source": draft.no_relevant_source, "judge_claims": claims,
                           "draft_tokens": usage.prompt_tokens + usage.completion_tokens,
                           "latency_ms": int((time.perf_counter() - t0) * 1000)})
        print(f"  #{e['id']} drafted (judge: {verdict or 'error'})")
    if not rows:
        print("No drafts were produced; see the errors above.", file=sys.stderr)
        for f in failures:
            print(f"  #{f['id']} {f['stage']}: {f['error']}", file=sys.stderr)
        return 1
    out_dir.mkdir(parents=True, exist_ok=True)
    with open(csv_path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in COLUMNS})
    meta = {"generated_at": datetime.now().isoformat(timespec="seconds"), "seed": seed, "n_requested": n,
            "n_exported": len(rows), "draft_model": config.LLM_MODEL, "judge_model": judge_model,
            "app_version": config.APP_VERSION,
            "draft_prompt_version": observability.prompt_version([{"role": "system", "content": rag.DRAFT_PROMPT},
                                                                  {}]),
            "judge_prompt_version": observability.prompt_version([{"role": "system", "content": JUDGE_PROMPT}, {}]),
            "retrieval": "dense embeddings" if embeddings.available() else "TF-IDF fallback",
            "data": "synthetic (data/triage_test.jsonl, rows with a gold SOP section)",
            "failures": failures, "items": meta_items}
    (out_dir / "drafts_meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    write_rubric(out_dir)
    print(f"Wrote {len(rows)} drafts to {csv_path} ({len(failures)} problems, see drafts_meta.json) and RUBRIC.md")
    return 0


# ============================================================================ score
class RatingError(ValueError):
    """The ratings CSV is incomplete or invalid; the message lists every problem."""


def read_csv(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def _yes_no(value: str) -> bool | None:
    v = (value or "").strip().lower()
    return {"yes": True, "no": False}.get(v)


def parse_ratings(rows: list[dict]) -> list[dict]:
    """Validate and convert the CSV rows. Raises RatingError listing every missing or out-of-range value."""
    if not rows:
        raise RatingError("the ratings file has no rows")
    required = ["id", "language"] + rater_columns("A") + rater_columns("B")
    missing_cols = [c for c in required if c not in rows[0]]
    if missing_cols:
        raise RatingError(f"missing columns: {', '.join(missing_cols)}")
    problems, items, seen = [], [], set()
    for i, row in enumerate(rows, start=2):          # line 1 is the header
        rid = (row.get("id") or "").strip()
        where = f"line {i} (id {rid or '?'})"
        if not rid:
            problems.append(f"{where}: empty id")
        elif rid in seen:
            problems.append(f"{where}: duplicate id")
        seen.add(rid)
        item = {"id": rid, "language": (row.get("language") or "").strip()}
        for r in RATERS:
            scores = {}
            for c in CRITERIA:
                col, raw = f"rater_{r}_{c}", (row.get(f"rater_{r}_{c}") or "").strip()
                try:
                    val = int(raw)
                except ValueError:
                    val = None
                if val is None or not 1 <= val <= 5 or str(val) != raw.lstrip("+"):
                    problems.append(f"{where}: {col} = {raw!r} (expected a whole number 1-5)")
                scores[c] = val
            col = f"rater_{r}_unsupported_claim"
            flag = _yes_no(row.get(col))
            if flag is None:
                problems.append(f"{where}: {col} = {(row.get(col) or '')!r} (expected yes or no)")
            scores["unsupported"] = flag
            item[r] = scores
        judge_raw = (row.get("judge_unsupported_claim") or "").strip()
        item["judge"] = _yes_no(judge_raw) if judge_raw else None
        if judge_raw and item["judge"] is None:
            problems.append(f"{where}: judge_unsupported_claim = {judge_raw!r} (expected yes, no or empty)")
        items.append(item)
    if problems:
        raise RatingError(f"{len(problems)} problem(s) in the ratings file:\n  " + "\n  ".join(problems))
    return items


def _kappa(a: list, b: list, weights: str | None = None, labels: list | None = None) -> float | None:
    """Cohen's kappa; None when undefined (fewer than 2 items or no variation in the labels)."""
    if len(a) < 2:
        return None
    from sklearn.metrics import cohen_kappa_score
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        k = cohen_kappa_score(a, b, weights=weights, labels=labels)
    return None if math.isnan(k) else round(float(k), 3)


def kappa_label(k: float | None) -> str:
    """Landis & Koch (1977) interpretation."""
    if k is None:
        return "undefined (no variation)"
    for limit, label in [(0.0, "poor"), (0.20, "slight"), (0.40, "fair"), (0.60, "moderate"), (0.80, "substantial")]:
        if k <= limit:
            return label
    return "almost perfect"


def _mean_sd(xs: list[float]) -> dict:
    return {"mean": round(statistics.fmean(xs), 2) if xs else None,
            "sd": round(statistics.stdev(xs), 2) if len(xs) > 1 else None}


def _rate(num: int, den: int) -> float | None:
    return round(num / den, 3) if den else None


def compute_agreement(items: list[dict]) -> dict:
    n = len(items)
    criteria = {}
    for c in CRITERIA:
        a, b = [it["A"][c] for it in items], [it["B"][c] for it in items]
        k = _kappa(a, b, weights="quadratic", labels=[1, 2, 3, 4, 5])
        criteria[c] = {"rater_A": _mean_sd(a), "rater_B": _mean_sd(b),
                       "overall": _mean_sd([(x + y) / 2 for x, y in zip(a, b)]),
                       "weighted_kappa": k, "kappa_interpretation": kappa_label(k),
                       "exact_agreement": _rate(sum(x == y for x, y in zip(a, b)), n),
                       "within_one_agreement": _rate(sum(abs(x - y) <= 1 for x, y in zip(a, b)), n)}

    ua, ub = [it["A"]["unsupported"] for it in items], [it["B"]["unsupported"] for it in items]
    k_u = _kappa(ua, ub, labels=[True, False])
    consensus = [it for it in items if it["A"]["unsupported"] == it["B"]["unsupported"]]
    ties = [it for it in items if it["A"]["unsupported"] != it["B"]["unsupported"]]
    yes = sum(it["A"]["unsupported"] for it in consensus)
    unsupported = {
        "kappa_A_vs_B": k_u, "kappa_interpretation": kappa_label(k_u),
        "raw_agreement": _rate(len(consensus), n),
        "rater_A_yes_rate": _rate(sum(ua), n), "rater_B_yes_rate": _rate(sum(ub), n),
        "consensus_n": len(consensus), "ties_n": len(ties), "tie_ids": [it["id"] for it in ties],
        "hallucination_rate_consensus": _rate(yes, len(consensus)),
        "hallucination_rate_bounds": [_rate(yes, n), _rate(yes + len(ties), n)],
    }

    judged = [it for it in consensus if it["judge"] is not None]
    gold, pred = [it["A"]["unsupported"] for it in judged], [it["judge"] for it in judged]
    tp = sum(g and p for g, p in zip(gold, pred))
    fp = sum((not g) and p for g, p in zip(gold, pred))
    fn = sum(g and (not p) for g, p in zip(gold, pred))
    tn = sum((not g) and (not p) for g, p in zip(gold, pred))
    k_j = _kappa(gold, pred, labels=[True, False])
    judge = {
        "n_compared": len(judged), "judge_missing": sum(it["judge"] is None for it in items),
        "kappa_vs_consensus": k_j, "kappa_interpretation": kappa_label(k_j),
        "accuracy": _rate(tp + tn, len(judged)),
        "confusion": {"tp": tp, "fp": fp, "fn": fn, "tn": tn},
        "precision_yes": _rate(tp, tp + fp), "recall_yes": _rate(tp, tp + fn),
        "meets_target": k_j is not None and k_j >= KAPPA_TARGET, "target": KAPPA_TARGET,
        "on_ties": {"n": sum(it["judge"] is not None for it in ties),
                    "judge_yes": sum(bool(it["judge"]) for it in ties)},
        "judge_hallucination_rate_all": _rate(sum(bool(it["judge"]) for it in items if it["judge"] is not None),
                                              sum(it["judge"] is not None for it in items)),
    }

    per_language = {}
    for lang in sorted({it["language"] for it in items}):
        sub = [it for it in items if it["language"] == lang]
        cons = [it for it in sub if it["A"]["unsupported"] == it["B"]["unsupported"]]
        per_language[lang] = {
            "n": len(sub),
            **{c: round(statistics.fmean((it["A"][c] + it["B"][c]) / 2 for it in sub), 2) for c in CRITERIA},
            "hallucination_rate_consensus": _rate(sum(it["A"]["unsupported"] for it in cons), len(cons))}
    return {"n": n, "criteria": criteria, "unsupported_claim": unsupported, "llm_judge": judge,
            "per_language": per_language}


def _pct(x: float | None) -> str:
    return "-" if x is None else f"{100 * x:.1f}%"


def _num(x) -> str:
    return "-" if x is None else str(x)


def render_markdown(result: dict) -> str:
    r = result
    lines = ["# Human evaluation of drafted replies - agreement report", "",
             f"Generated {r['generated_at']} from `{r['source_csv']}`. n = {r['n']} drafts rated independently by "
             "two raters (rubric: `results/human_eval/RUBRIC.md`). Data: synthetic complaints.", "",
             "## Ratings per criterion (1-5)", "",
             "| Criterion | Rater A mean +- sd | Rater B mean +- sd | Overall mean +- sd | Weighted kappa (quadratic) "
             "| Exact agreement | +-1 agreement |", "|---|---|---|---|---|---|---|"]
    for c, m in r["criteria"].items():
        ms = [f"{_num(m[k]['mean'])} +- {_num(m[k]['sd'])}" for k in ("rater_A", "rater_B", "overall")]
        lines.append(f"| {c} | {' | '.join(ms)} | {_num(m['weighted_kappa'])} ({m['kappa_interpretation']}) | "
                     f"{_pct(m['exact_agreement'])} | {_pct(m['within_one_agreement'])} |")
    u = r["unsupported_claim"]
    lines += ["", "Overall = mean over drafts of the two raters' average score.", "",
              "## Unsupported claims (hallucination)", "",
              f"- Cohen's kappa rater A vs B: {_num(u['kappa_A_vs_B'])} ({u['kappa_interpretation']}); "
              f"raw agreement {_pct(u['raw_agreement'])}",
              f"- 'yes' rate: rater A {_pct(u['rater_A_yes_rate'])}, rater B {_pct(u['rater_B_yes_rate'])}",
              f"- Human consensus (both raters agree): {u['consensus_n']} drafts; ties (raters disagree): "
              f"{u['ties_n']}" + (f" - ids {', '.join(u['tie_ids'])}" if u["tie_ids"] else ""),
              f"- **Hallucination rate (human consensus): {_pct(u['hallucination_rate_consensus'])}**; over all "
              f"drafts it lies between {_pct(u['hallucination_rate_bounds'][0])} (ties counted as no) and "
              f"{_pct(u['hallucination_rate_bounds'][1])} (ties counted as yes)", ""]
    j = r["llm_judge"]
    cm = j["confusion"]
    lines += ["## LLM judge vs human consensus (unsupported claim)", ""]
    if j["n_compared"]:
        lines += [f"- Compared on {j['n_compared']} consensus drafts (judge missing on {j['judge_missing']} drafts)",
                  f"- Cohen's kappa: {_num(j['kappa_vs_consensus'])} ({j['kappa_interpretation']}); accuracy "
                  f"{_pct(j['accuracy'])}; target kappa >= {j['target']}: "
                  f"**{'met' if j['meets_target'] else 'NOT met'}**",
                  f"- Confusion (positive = unsupported claim): TP {cm['tp']}, FP {cm['fp']}, FN {cm['fn']}, "
                  f"TN {cm['tn']}; precision {_pct(j['precision_yes'])}, recall {_pct(j['recall_yes'])}",
                  f"- On the {j['on_ties']['n']} tied drafts the judge said yes {j['on_ties']['judge_yes']} time(s)",
                  "- Use the judge for larger automatic runs only if the target is met; otherwise report human "
                  "labels and revise the judge prompt."]
    else:
        lines.append("- No judge verdicts to compare (column empty or no consensus drafts).")
    lines += ["", "## Per language", "", "| Language | n | " + " | ".join(CRITERIA) +
              " | Hallucination rate (consensus) |", "|---" * (len(CRITERIA) + 3) + "|"]
    for lang, m in r["per_language"].items():
        lines.append(f"| {lang} | {m['n']} | " + " | ".join(str(m[c]) for c in CRITERIA) +
                     f" | {_pct(m['hallucination_rate_consensus'])} |")
    lines += ["", "Kappa interpretation: Landis & Koch (1977).", ""]
    return "\n".join(lines)


def score(csv_path: Path, out_dir: Path) -> dict:
    items = parse_ratings(read_csv(csv_path))
    result = {"generated_at": datetime.now().isoformat(timespec="seconds"), "source_csv": csv_path.name,
              **compute_agreement(items)}
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "agreement.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    (out_dir / "agreement.md").write_text(render_markdown(result), encoding="utf-8")
    return result


# ============================================================================ CLI
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_rubric = sub.add_parser("rubric", help="write RUBRIC.md")
    p_rubric.add_argument("--out-dir", type=Path, default=OUT_DIR)
    p_exp = sub.add_parser("export", help="draft replies and write the CSV to rate (needs an LLM)")
    p_exp.add_argument("--n", type=int, default=50)
    p_exp.add_argument("--seed", type=int, default=7)
    p_exp.add_argument("--judge-model", default=None, help="model for the LLM judge (default LLM_MODEL)")
    p_exp.add_argument("--out-dir", type=Path, default=OUT_DIR)
    p_exp.add_argument("--force", action="store_true", help="overwrite an existing drafts_to_rate.csv")
    p_score = sub.add_parser("score", help="agreement statistics from the filled CSV")
    p_score.add_argument("--csv", type=Path, default=OUT_DIR / CSV_NAME)
    p_score.add_argument("--out-dir", type=Path, default=None, help="default: the CSV's folder")
    args = ap.parse_args(argv)
    if args.cmd == "rubric":
        print(f"Wrote {write_rubric(args.out_dir)}")
        return 0
    if args.cmd == "export":
        return export(args.n, args.seed, args.out_dir, args.judge_model, args.force)
    if not args.csv.exists():
        print(f"{args.csv} not found. Run the export first and let both raters fill it.", file=sys.stderr)
        return 1
    try:
        result = score(args.csv, args.out_dir or args.csv.parent)
    except RatingError as e:
        print(f"Cannot score {args.csv}: {e}", file=sys.stderr)
        return 1
    print(f"Scored {result['n']} drafts; wrote agreement.json and agreement.md to {args.out_dir or args.csv.parent}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
