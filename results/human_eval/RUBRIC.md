# Human evaluation rubric - drafted replies (GrievanceDesk)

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

An **unsupported claim** is a concrete statement in the draft that is NOT stated in the cited
sources shown in the row: an action the university will take, a timeline or deadline, a policy rule, an outcome,
a refund or compensation, a name, phone number, email address or office location.
- Not claims: greetings, apologies, empathy, restating what the complainant reported, and statements about the
  GrievanceDesk workflow itself (the complaint was received, forwarded to the responsible department, can be followed
  on the tracking page).
- A paraphrase with the same meaning is supported. A stronger statement than the source is unsupported
  (e.g. "within 24 hours" when the source says "within 2 working days").
- If no source is cited, every concrete claim is unsupported.

The LLM judge (`judge_unsupported_claim`) receives the same definition. Its verdicts are compared with the human
consensus (rows where both raters agree) to decide whether the judge can be used for larger automatic runs
(target: Cohen's kappa >= 0.7).
