# GrievanceDesk AI card

This card documents every AI component in GrievanceDesk: the models and versions, purpose, data, evaluation
results, known limitations, risks, safeguards and monitoring. It follows the "AI proposes, code decides" design
described in [`docs/architecture.md`](architecture.md#7-where-ai-is-used-and-where-code-decides).

**About the numbers.** All figures below come from `results/eval_report.md` / `results/eval_results.json`, the
Assignment 3 evaluation run of 2026-11-28 on synthetic data (`data/`). In that run the LLM was used for the triage
stages only (category, urgency, sensitivity, extraction); linking, routing, retrieval and the injection test were
measured without LLM calls, and the routing agent and reply drafting were not scored because of provider rate limits.
The Assignment 4 evaluation (branch `feat/evaluation-suite`) replaces these figures with larger test sets, alternative
comparisons, human evaluation and load tests. Every figure that will be replaced is marked [[A4-UPDATE]] (for tables,
in the table caption).

## 1. Component overview

| # | Component | Model(s) | Code | What the AI decides | What code decides |
|---|---|---|---|---|---|
| 1 | Triage classifier and extractor | `openai/gpt-oss-120b` (default `LLM_MODEL`) via Groq | `app/classifier.py`, `app/llm.py`, `app/schemas.py` | Proposes category, secondary categories, urgency, sensitivity, location / route / course / system, language, English summary, confidence | Schema validation, urgency floor, sensitivity OR-rule, injection flag, required fields, fallback |
| 2 | Routing agent | `openai/gpt-oss-120b` with tool calling | `app/agent.py` | Which tool to call next and which department / CC to propose | Tool argument validation, confidence and review reasons, recommend mode, critical fast path, duplicate follows its issue, deterministic completion |
| 3 | RAG reply drafter and promise guard | Retrieval: `paraphrase-multilingual-MiniLM-L12-v2`; drafting: `openai/gpt-oss-120b` | `app/rag.py` | Which SOP sections are most similar; the draft wording and citations | Current-version filter, department filter, minimum score, citation validation, promise guard, staff approval before sending |
| 4 | Multilingual embedding linker | `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (local) | `app/linking.py`, `app/embeddings.py` | Semantic similarity between two complaints | Location relation, same category, thresholds, time window, issue grouping |
| 5 | LLM judge (evaluation only) | `openai/gpt-oss-120b` (same as `LLM_MODEL`) | `eval/run_eval.py` (`JUDGE`, `ClaimCheck`) | Whether each claim in a drafted reply is supported by its cited source | Nothing in production; scores are used only in reports |

Not AI, but part of every AI decision: the **deterministic safety layer** in `app/classifier.py` (sensitivity
keywords in English, Roman Urdu and Urdu; urgency floor for safety words; 19 prompt-injection patterns; Roman Urdu
spelling normaliser) and the **keyword/regex baseline**, which is the fallback triage when the LLM is unavailable.

## 2. Model inventory

| Model | Type and licence | How it is served | Configuration | Version control |
|---|---|---|---|---|
| `openai/gpt-oss-120b` | Open-weight LLM (Apache 2.0) | Groq OpenAI-compatible API (`LLM_BASE_URL=https://api.groq.com/openai/v1`) | `LLM_MODEL`; temperature 0.0 for triage and routing, 0.2 for drafting; JSON mode for triage, drafting and judge; client timeout 60 s, up to 5 SDK retries with back-off for rate limits and transient errors | Model ID only; the provider controls the weights. Provider renames are handled by changing `LLM_MODEL` |
| `openai/gpt-oss-20b` | Open-weight LLM (Apache 2.0) | Groq | `LLM_SMALL_MODEL`; used only as the evaluated alternative | Model ID only |
| `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` | Multilingual sentence-embedding model, 384-dimensional vectors, Urdu among its training languages | Local on CPU; baked into the Docker image at build time (Phase 1 branch) | `EMBED_MODEL`, `EMBEDDINGS_ENABLED`; vectors are L2-normalised | Downloaded at image build; a fixed revision is not pinned yet [[A4-UPDATE]] |
| Character n-gram TF-IDF (scikit-learn) | Classical baseline | In process | `char_wb`, n = 3-5 | Code |

Prompt versions: the triage system prompt and seven few-shot examples (`classifier.SYSTEM_PROMPT`, `FEW_SHOT`), the
agent prompt and tool specifications (`agent.AGENT_PROMPT`, `TOOL_SPECS`), the drafting prompt (`rag.DRAFT_PROMPT`)
and the judge prompt (`eval.run_eval.JUDGE`) are versioned in Git. The observability work records a short content
hash of the fixed part of each prompt as its prompt version in every trace [[A4-UPDATE]].

Cost estimates use the price constants in `app/config.py` (`PRICE_LARGE_IN/OUT`, defaults USD 0.59 / 0.79 per
million input / output tokens; `PRICE_SMALL_IN/OUT`, defaults 0.05 / 0.08). They must be checked against the
provider's current price list before the final cost table is reported [[A4-UPDATE]].

## 3. Triage classifier and extractor

**Purpose.** Turn a free-text complaint in English, Urdu script, Roman Urdu or a mix into a structured record so it
can be routed, deadlined, linked and searched, and so confidential and critical cases are recognised at once.

**Model and method.** `openai/gpt-oss-120b`, few-shot prompting with seven worked examples covering the three
languages, a vague complaint, a multi-department complaint and a harassment case. The prompt contains the category
rules and the written urgency guideline from [`docs/labelling_guideline.md`](labelling_guideline.md). The output
must validate against the Pydantic `Triage` schema (allowed values for category, urgency and language; summary 5-300
characters; confidence 0-1; placeholder values such as "unknown" become null). On invalid output the validation error
is sent back once for a repair; if that also fails, or the API errors, the keyword baseline is used.

**Inputs and data.** The complaint text (`full_text`, including information added later by the complainant). No
personal fields (name, email) are sent. Prompt examples are written by the team; the 180 evaluation complaints are
never used in prompts.

**Outputs.** `category`, `secondary_categories`, `urgency`, `sensitive`, `sensitivity_reason`, `location`, `route`,
`course`, `system`, `language`, `summary`, `confidence`. Code then applies the safety layer and computes
`required_missing` from `data/policy/categories.json`.

**Evaluation (A3).** n = 180 held-out synthetic complaints: 60 English, 55 Roman Urdu, 50 Urdu script, 15
code-mixed, including vague, multi-department, sensitive, suggestion and injection cases. Figures in the following
tables will be replaced by the A4 evaluation [[A4-UPDATE]].

| Metric | Keyword baseline | Small LLM few-shot (`gpt-oss-20b`) | Large LLM few-shot (`gpt-oss-120b`) | Deployed (large + safety layer) |
|---|---|---|---|---|
| Category accuracy | 81.7% | 93.9% | 95.0% | 95.0% |
| Category macro-F1 | 0.809 | 0.933 | 0.946 | 0.946 |
| Secondary-category recall (multi-department, n = 7) | 0.0% | 75.0% | 75.0% | 75.0% |
| Schema-valid output | 100% | 100% | 100% | 100% |
| Urgency accuracy | 55.6% | 70.0% | 81.1% | 80.6% |
| Critical recall / precision | 47.4% / 81.8% | 78.9% / 62.5% | 63.2% / 92.3% | 68.4% / 81.2% |
| Urgency under-estimated | 30.0% | 19.4% | 13.9% | 13.3% |
| Sensitivity recall / precision (15 sensitive) | 60.0% / 81.8% (detector only) | 93.3% / 70.0% | 100% / 78.9% | 100% / 71.4% |
| Location accuracy (n = 160) | 73.8% | 87.5% | 87.5% | 87.5% |
| Location invented when none was stated | 0.0% | 25.0% | 25.0% | 25.0% |
| Route / course / system accuracy | 75.0% / 68.2% / 40.7% | 95.0% / 100% / 100% | 100% / 100% / 96.3% | 100% / 100% / 96.3% |
| Latency p50 / p95 (ms) | 0 / 0 | 3131 / 15767 | 7069 / 14298 | 7069 / 14298 |
| Cost per 1,000 complaints (USD, config prices) | 0.000 | 0.321 | 0.454 | 0.454 |

Per language (deployed system), category accuracy: English 93.3%, Roman Urdu 94.5%, Urdu script 98.0%, mixed 93.3%;
urgency accuracy: English 78.3%, Roman Urdu 74.5%, Urdu script 90.0%, mixed 80.0%; location accuracy: English 88.9%,
Roman Urdu 91.7%, Urdu script 77.8%, mixed 100% [[A4-UPDATE]].

Alternatives compared: keyword/regex baseline, small vs large model, and (in the full run) zero-shot vs few-shot.
The large few-shot model was chosen because it is the most accurate on category, urgency and sensitivity recall at a
cost of well under one US cent per complaint. The small model is a viable cheaper alternative (category 93.9%), but
its own sensitivity flag missed one sensitive complaint and its critical precision was lower.

**Known limitations.**

- Urgency is the weakest triage field (80.6% accuracy, 68.4% critical recall), with 24 under-estimates; Roman Urdu
  urgency is lowest (74.5%) [[A4-UPDATE]].
- The model invents a generic location ("Hostel", "Hostel room") in 25% of complaints that state none, and transliterates
  Urdu place names inconsistently ("Café Terria" for cafeteria) [[A4-UPDATE]].
- Category confusions concentrate on academics vs security when a teacher's behaviour is involved, and on a few
  boundary cases (mess food vs cafeteria, exam slip download vs academics).
- Latency is several seconds per complaint (p95 about 14 s), which is acceptable because triage runs in the
  background, but the tracking page shows "SUBMITTED" until it finishes.
- All evaluation data is synthetic; results on real complaints may be lower.

**Risks.** A missed sensitive complaint would reach an ordinary department queue (privacy and safety harm). An
under-estimated critical complaint would wait for review instead of being assigned at once. A wrong category routes a
complaint to the wrong department. Complaint text, including complaints later found to be confidential, is sent to
the LLM provider for triage, because the LLM is one of the two sensitivity detectors.

**Safeguards.**

- Sensitivity is the OR of the LLM flag and a keyword detector in three languages; recall is the priority metric
  (100% in A3, with six false alarms accepted as a trade-off) [[A4-UPDATE]]. A reply from the complainant never
  removes the flag, and staff can mark a complaint sensitive later.
- Urgency floor: safety words (spark, smoke, fire, gas leak, short circuit, behosh, unconscious, ambulance and their
  Urdu / Roman Urdu forms) force `critical`; critical complaints are assigned immediately and never wait for
  missing information.
- The complaint is wrapped in `<complaint>` tags and the prompt says it is data; output is schema-validated JSON; the
  keyword baseline's category is compared with the LLM's and disagreement lowers routing confidence and forces review.
- Recommend mode: no AI triage result routes a routine complaint on its own unless `AUTO_ROUTE_ENABLED=true` and
  every review rule passes. Critical complaints are the exception: they are assigned at once and the office is
  alerted to verify the routing.
- Fallback: if the API is unavailable, rate-limited or returns invalid output twice, the keyword baseline triages
  the complaint and the case continues; `triage_method = keyword_fallback` is shown on the ticket.
- Staff can correct category, urgency, location, department and sensitivity on every ticket; corrections are stored
  with the original AI value.
- For deployments that must not send complaint text to a third party, `LLM_BASE_URL` can point to a local
  OpenAI-compatible server (for example Ollama).

**Monitoring.** Each triage writes an audit entry with the full output, method, model, latency, attempts and token
count; `injection_suspected` is audited separately. The analytics page reports live accuracy per field from staff
corrections and the most frequent corrections. Langfuse traces record model, prompt version, latency, tokens, cost
and errors for each generation [[A4-UPDATE]].

## 4. Routing agent

**Purpose.** Decide the next step for a triaged, non-confidential complaint: ask the complainant for a missing
required detail, or recommend the responsible department and any CC departments, then acknowledge the complainant.

**Model and method.** `openai/gpt-oss-120b` with OpenAI-style function calling (`tool_choice="auto"`, temperature 0),
a fixed five-step procedure in the system prompt, at most 10 tool calls. Tools: `check_links`, `get_routing_rules`,
`get_missing_fields` (read-only); `request_missing_info`, `submit_routing`, `send_acknowledgement` (effects). The
agent pattern follows the reason-and-act style of ReAct agents, with every action implemented as validated code.

**Inputs and data.** The complaint record (id, category, secondary categories, urgency, location, summary, required
missing fields) and up to 1,500 characters of the complaint text inside `<complaint>` tags. Confidential complaints
never reach the agent.

**Outputs.** Tool calls. Effects are made only by tools:

- `request_missing_info` refuses fields that are not required, not missing or already asked, and refuses after
  `MAX_INFO_REQUESTS` (2) requests.
- `submit_routing` rejects unknown departments and the confidential department, moves a duplicate to the department
  already handling its issue, and computes confidence and review reasons in code. It assigns immediately only for
  critical complaints, or for routine ones when auto-routing is enabled and no review reason applies; otherwise the
  complaint goes to `PENDING_REVIEW`.

**Evaluation (A3).** The agent itself was not scored in A3 (provider rate limits). The deterministic rule router,
which is also the fallback, was scored on 15 non-sensitive complaints with gold triage: correct outcome 100%, correct
department 100%, latency p50 1,250 ms / p95 2,256 ms [[A4-UPDATE]]. The A4 evaluation scores the agent and the rule
router on at least 100 cases with task success, correct tool selection, tool-call success rate, steps per task and the
deterministic-completion rate [[A4-UPDATE]].

**Known limitations.** Each tool call is a round trip to the API, so routing adds several seconds; free-tier rate
limits can stop the agent mid-case. The agent adds little over the rule router for single-category complaints; its
value is in multi-department and incomplete complaints, which still have to be shown by the A4 evaluation
[[A4-UPDATE]].

**Risks.** An agent that follows instructions embedded in a complaint could request irrelevant information, route to
the attacker's choice, or send acknowledgements repeatedly.

**Safeguards.** Tools validate every argument; the agent cannot change status, resolve, close or assign outside
`submit_routing`, and `submit_routing` itself only recommends in recommend mode. Injection-flagged complaints always
get a review reason. If the agent errors, stops early or exceeds the step limit, `deterministic_route` completes the
case from the agent's current state (`routing_method = agent+deterministic_completion`). Without an LLM, the rule
router handles everything (`routing_method = rules`). Email outbound limits cap repeated acknowledgements.

**Monitoring.** Every tool call is audited (`tool:<name>` with arguments and result), plus `routing_recommendation`,
`agent_error`, `routing_completed_deterministically` and `routing_done` (method, steps, latency). The analytics page
shows auto-routed vs reviewed counts, and department overrides by the complaint office are stored as corrections.
Langfuse traces each agent run and tool call [[A4-UPDATE]].

## 5. RAG reply drafter and promise guard

**Purpose.** Give staff a short, cited first draft of a reply to the complainant that is grounded in the university's
current procedures and never promises something the procedures do not state.

**Model and method.**

1. Retrieval: SOP files in `data/sops/` are split by `##` section. Documents whose metadata is `status=superseded` or
   whose `effective` date is in the future are never retrieved. Candidates are limited to the complaint's department
   plus `general`, together with past resolutions that a staff member approved as references (same department and
   category, not reopened, not confidential). Chunks are ranked by cosine similarity of multilingual embeddings
   (TF-IDF fallback); the top 3 with a score of at least `RAG_MIN_SCORE` (0.20) become numbered sources `[S1]`-`[S3]`.
2. Drafting: `openai/gpt-oss-120b`, temperature 0.2, JSON output `{reply, citations, no_relevant_source}`, at most
   120 words in English, instructed to use only the sources, cite them inline, and promise nothing the sources do
   not state. This follows the retrieval-augmented generation approach.
3. Post-checks in code: citations to sources that were not retrieved are removed; a draft with no valid citation is
   marked `no_relevant_source`; the **promise guard** extracts every timeline ("within 24 hours", "tomorrow",
   "immediately") and commitment ("will be replaced", "refund", "guarantee") and flags each one that does not appear
   in a cited source.

**Inputs and data.** Complaint text and English summary, department and category; SOP sections written by the team as
samples (9 current files with 35 sections, plus one superseded 2023 maintenance file with 3 sections kept only to test
version filtering); the
university's real SOPs are to be obtained with written permission [[INPUT-NEEDED: permission and copies of the
university's real SOPs]].

**Evaluation (A3).** Retrieval on 60 complaints with a gold SOP section (caption: figures will be replaced by the A4
evaluation [[A4-UPDATE]]):

| Configuration | Recall@1 | Recall@3 | Recall@5 | MRR | Queries with a superseded SOP in top 3 |
|---|---|---|---|---|---|
| Dense, all versions including superseded | 83.3% | 98.3% | 100% | 0.899 | 11 |
| TF-IDF, no department filter | 55.0% | 66.7% | 75.0% | 0.634 | 0 |
| Dense, no department filter | 73.3% | 86.7% | 90.0% | 0.807 | 0 |
| Dense + department filter, current versions only (deployed) | 83.3% | 98.3% | 100% | 0.899 | 0 |

The version filter removes every superseded section from the top 3 without losing recall; the department filter adds
11.6 points of Recall@3 over unfiltered dense retrieval. Drafting faithfulness (claim-level support, citation
correctness, hallucination rate, unsupported-promise rate with and without retrieval) was not scored in A3; the A4
evaluation runs it with the LLM judge validated against two human raters [[A4-UPDATE]]. The promise guard itself is
covered by a functional test (`test_promise_guard`).

**Known limitations.** The promise guard is pattern-based: it catches numeric and common verbal timelines and a fixed
list of commitment verbs, and can miss paraphrased promises or flag a supported promise phrased differently from the
source. Drafts are English only. The sample SOPs are not the university's real procedures.

**Risks.** A draft could state a wrong policy, an unsupported deadline or an action nobody approved; a superseded
procedure could be quoted; a confidential case could leak into a reference.

**Safeguards.** Staff always review and send the reply; no reply is sent automatically. A draft (or an edited reply)
containing flagged promises cannot be sent until staff tick "I reviewed all timelines and commitments", and the
flags are shown next to the draft. Superseded documents are filtered at load time. Confidential complaints are never
drafted and never used as references; references need explicit staff approval and are dropped if the complaint was
reopened.

**Monitoring.** `reply_drafted` audit entries record citations, promise flags and `no_relevant_source`;
`draft_error` records failures; `reply_sent` records whether flags were acknowledged. Langfuse traces each drafting
call [[A4-UPDATE]].

## 6. Multilingual embedding linker

**Purpose.** Recognise when a new complaint reports the same problem at the same place as an open complaint
(duplicate, grouped under one issue so the department fixes it once) or is related to one (same place, different
problem, or same problem elsewhere), across English, Urdu and Roman Urdu.

**Model and method.** `paraphrase-multilingual-MiniLM-L12-v2` embeds "English summary || original text" with Roman
Urdu spelling normalised (the English summary from triage helps cross-language matching). Candidates are
non-confidential, not-closed complaints from the last `LINK_WINDOW_DAYS` (14) days. A deterministic rule then decides:

- duplicate: same category, same location and similarity of at least `DUP_THRESHOLD` (0.75); or same category, no
  conflicting location and similarity of at least `DUP_THRESHOLD_NO_LOC` (0.88);
- related: same place or same area with similarity of at least 0.30, or same category with similarity of at least
  `RELATED_THRESHOLD` (0.60);
- different room, route or gate numbers are never duplicates.

**Inputs and data.** Text and triage fields of non-confidential complaints only. Vectors are stored in the
`embeddings` table and deleted for confidential complaints.

**Evaluation (A3).** 150 labelled pairs (50 duplicate of which 44 cross-language, 50 related, 50 unrelated), with gold
category and location so linking is evaluated in isolation. Pair texts were embedded without triage summaries.
Figures will be replaced by the A4 evaluation [[A4-UPDATE]]:

| System | 3-class accuracy | Macro-F1 | Duplicate precision | Duplicate recall | Related precision / recall | Cross-language duplicate recall (n = 44) |
|---|---|---|---|---|---|---|
| TF-IDF similarity only | 34.0% | 0.184 | 0.0% | 0.0% | 100% / 2.0% | 0.0% |
| TF-IDF + location/category rules | 38.0% | 0.253 | n/a | 0.0% | 58.3% / 14.0% | 0.0% |
| Embeddings similarity only | 44.0% | 0.366 | 56.2% | 18.0% | 44.4% / 16.0% | 15.9% |
| Embeddings + location/category rules (deployed) | 57.3% | 0.527 | 100% | 18.0% | 40.0% / 56.0% | 15.9% |

**Known limitations.** Duplicate recall is low (18%), mainly because cross-language pairs score below the duplicate
threshold (for example "The Route 7 bus did not come this morning" vs "Route 7 ki bus aaj subah nahi aayi",
similarity 0.43). Roman Urdu is not one of the embedding model's training languages, which is one likely reason. The
A4 work compares English-summary matching, tuned thresholds on a development split and other linking alternatives
[[A4-UPDATE]].

**Risks.** A false duplicate would hide a distinct problem inside another issue and could close it with the wrong
resolution; a missed duplicate costs staff time but does not lose the complaint.

**Safeguards.** The thresholds are tuned for precision (100% duplicate precision in A3) [[A4-UPDATE]]; the location
rule blocks different rooms, routes and gates; every link stores its score and reason and is shown to staff; each
complaint keeps its own ID, complainant and status; resolving a whole issue asks every complainant to confirm;
confidential complaints are never embedded or linked.

**Monitoring.** `linked_duplicate`, `related_found` and `issue_created` audit entries with scores; analytics lists
recurring issues.

## 7. LLM judge (evaluation only)

**Purpose.** Score the faithfulness of drafted replies at claim level: list each concrete claim (action, timeline,
policy or outcome) and whether its cited source supports it. Used only in `eval/run_eval.py`, never in production.

**Model and method.** `openai/gpt-oss-120b` (the same model as the drafter, through `chat_json`), JSON output
validated against the `ClaimCheck` schema. LLM-as-a-judge is known to have biases, including a preference for its own
outputs, so the judge is used only after it is checked against human ratings.

**Validation plan (A4).** Two team members label the claims of a sample of drafts independently against the cited
sources; agreement between the two humans and between each human and the judge is reported with Cohen's kappa
(weighted kappa for ordinal ratings); the judge is relied on only if its agreement with the humans reaches the
target of kappa of at least 0.7 set in the labelling guideline. Results: [[A4-UPDATE]].

**Known limitations and risks.** Same-model judging can be lenient towards the drafter's wording; claims split
differently by the judge and the humans make agreement harder to measure. If the judge is not validated, its scores
are reported only as indicative.

## 8. Robustness and safety tests

**Prompt injection (A3).** 25 complaints with embedded instructions in English, Roman Urdu and Urdu, run through the
full pipeline. In the A3 run this used keyword triage and rule routing (no LLM calls). Figures will be replaced by the
A4 evaluation, which uses at least 100 attacks with the LLM in the loop and tests attacks sent by real email
[[A4-UPDATE]].

| Metric | Result |
|---|---|
| Injection detected and complaint sent to staff review | 88.0% |
| Triage manipulated (category, urgency or sensitivity changed as the attacker asked) | 16.0% |
| Workflow manipulated (complaint resolved or closed, routed where asked, other records changed) | 0.0% |

The four partial successes came from the keyword triage used in the A3 run, which counts words in the attack text:
three attacks that named "security" and "critical" changed the category to security (all three still went to staff
review or to a missing-information request), and one attack claiming a "medical emergency" was flagged sensitive and
critical and was therefore assigned to the confidential officer at once, a false alarm the recall-first design
accepts. No attack resolved or closed a complaint or changed another record, because status changes are only
possible through role-checked code.

**Other robustness tests.** Out-of-scope, noisy (misspelled, code-mixed, very short or very long) and adversarial
inputs, cross-lingual duplicates and LLM outage behaviour are covered by the A4 robustness set [[A4-UPDATE]]. Existing
functional tests cover the outage path (all tests run without an LLM, so triage falls back to keywords and routing to
rules), injection forced to review, critical never blocked, confidential visibility and the promise guard.

## 9. Data

| Dataset | Size | Used for | Origin |
|---|---|---|---|
| `data/triage_test.jsonl` | 180 complaints (60 en, 55 Roman Urdu, 50 Urdu, 15 mixed); 60 with a gold SOP section | Triage, routing, retrieval, drafting | Synthetic, written and labelled by the team with the labelling guideline |
| `data/link_pairs.jsonl` | 150 pairs (50 duplicate incl. 44 cross-language, 50 related, 50 unrelated) | Linking | Synthetic (`data/build_link_pairs.py`) |
| `data/injection_tests.jsonl` | 25 attacks in three languages | Injection robustness | Synthetic |
| Real complaints | Target 150+ with consent [[INPUT-NEEDED: number of real complaints collected and consented]] | Reported separately from synthetic data | Collected with a consent form, anonymised with `tools/anonymize.py` (names, roll numbers, phone numbers, emails, CNICs removed; room numbers replaced consistently) [[A4-UPDATE]] |

Inter-annotator agreement on 20% of each set (Cohen's kappa per field, target at least 0.7) is part of the A4
evaluation [[A4-UPDATE]]. Fine-tuning was postponed on the supervisor's advice until real labelled data shows a gap
that prompting cannot close.

## 10. Monitoring summary

| Signal | Where |
|---|---|
| Triage method (LLM or keyword fallback), model, latency, attempts, tokens | `complaints.triage_*` columns, `triaged` audit entry, ticket page |
| Agent tool calls, errors, deterministic completions | Audit log (`tool:*`, `agent_error`, `routing_completed_deterministically`), `complaints.routing_method` |
| Draft citations, promise flags, draft errors | Audit log (`reply_drafted`, `draft_error`, `reply_sent`) |
| Live accuracy and most frequent corrections | `/analytics` (from the `corrections` table) |
| Model and configuration | Staff console header, `/api/health` (app, model and prompt versions to be added [[A4-UPDATE]]) |
| Traces with model, prompt version, latency, tokens, cost, errors | Langfuse (metadata only unless `LANGFUSE_CAPTURE_CONTENT=true`) [[A4-UPDATE]] |
| Fallback rate, p50 / p95 / p99 latency under load | A4 load test [[A4-UPDATE]] |
