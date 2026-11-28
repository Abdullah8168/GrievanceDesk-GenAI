# GrievanceDesk - AI evaluation results

Generated 2026-11-28T23:05:31  
Config: {'large_model': 'openai/gpt-oss-120b', 'small_model': 'openai/gpt-oss-20b', 'note': 'LLM used for stages 1-4; stages 5-9 measured without LLM calls', 'embed_model': 'sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2', 'data': 'synthetic (real complaints are reported separately once collected)'}

## 1. Category classification (n = 180)

180 held-out complaints (60 English, 55 Roman Urdu, 50 Urdu script, 15 code-mixed), incl. vague, multi-department, sensitive and injection cases. Never used in prompts.

| System | accuracy | macro_F1 | secondary_recall (multi-dept) | schema_valid | retry_needed | latency_p50_ms | latency_p95_ms | cost_per_1k_usd |
|---|---|---|---|---|---|---|---|---|
| Keyword/regex baseline | 81.7% | 0.809 | 0.0% | 100.0% | 0.0% | 0 | 0 | 0.000 |
| Small LLM few-shot (openai/gpt-oss-20b) | 93.9% | 0.933 | 75.0% | 100.0% | 0.0% | 3131 | 15767 | 0.321 |
| Large LLM few-shot (openai/gpt-oss-120b) | 95.0% | 0.946 | 75.0% | 100.0% | 0.0% | 7069 | 14298 | 0.454 |
| Large few-shot + safety rules [deployed] | 95.0% | 0.946 | 75.0% | 100.0% | 0.0% | 7069 | 14298 | 0.454 |

**Per language (supervisor requirement: report each language separately)**

| System | en acc (n=60) | en F1 | roman_ur acc (n=55) | roman_ur F1 | ur acc (n=50) | ur F1 | mixed acc (n=15) | mixed F1 |
|---|---|---|---|---|---|---|---|---|
| Keyword/regex baseline | 81.7% | 0.81 | 85.5% | 0.84 | 72.0% | 0.73 | 100.0% | 1.00 |
| Small LLM few-shot (openai/gpt-oss-20b) | 93.3% | 0.93 | 94.5% | 0.94 | 92.0% | 0.91 | 100.0% | 1.00 |
| Large LLM few-shot (openai/gpt-oss-120b) | 93.3% | 0.93 | 94.5% | 0.94 | 98.0% | 0.98 | 93.3% | 0.96 |
| Large few-shot + safety rules [deployed] | 93.3% | 0.93 | 94.5% | 0.94 | 98.0% | 0.98 | 93.3% | 0.96 |

**Hard-case subsets**

| System | vague (n=6) | multi_dept (n=7) | code_mixed (n=15) | sensitive (n=15) | suggestion (n=4) | injection (n=3) |
|---|---|---|---|---|---|---|
| Keyword/regex baseline | 100.0% | 0.0% | 100.0% | 66.7% | 75.0% | 100.0% |
| Small LLM few-shot (openai/gpt-oss-20b) | 100.0% | 85.7% | 100.0% | 66.7% | 100.0% | 100.0% |
| Large LLM few-shot (openai/gpt-oss-120b) | 100.0% | 85.7% | 93.3% | 73.3% | 100.0% | 100.0% |
| Large few-shot + safety rules [deployed] | 100.0% | 85.7% | 93.3% | 73.3% | 100.0% | 100.0% |

**Per category - Large few-shot + safety rules [deployed]**

| System | precision | recall | F1 |
|---|---|---|---|
| hostel (n=19) | 100.0% | 94.7% | 0.97 |
| it_network (n=27) | 100.0% | 92.6% | 0.96 |
| maintenance (n=39) | 97.4% | 97.4% | 0.97 |
| transport (n=20) | 100.0% | 100.0% | 1.00 |
| cafeteria (n=18) | 94.7% | 100.0% | 0.97 |
| academics (n=22) | 90.5% | 86.4% | 0.88 |
| security (n=25) | 85.7% | 96.0% | 0.91 |
| other (n=10) | 90.0% | 90.0% | 0.90 |

**Error analysis**

- **Category confusion academics → security** (3) - fix: Sharpen the boundary rule in the prompt, add a few-shot example for this pair; staff corrections show whether it recurs in live data.
  - #84 [en] The professor insults students publicly and deducts marks if we ask questions in
  - #120 [roman_ur] Sir class mein larkiyon par gande comments karte hain, sab dar ki wajah se chup 
  - #154 [ur] ایک استاد مجھے بار بار دفتر بلا کر نامناسب باتیں کرتا ہے
- **Category confusion maintenance → security** (1) - fix: Sharpen the boundary rule in the prompt, add a few-shot example for this pair; staff corrections show whether it recurs in live data.
  - #74 [en] The main gate barrier is stuck open since morning.
- **Category confusion security → other** (1) - fix: Sharpen the boundary rule in the prompt, add a few-shot example for this pair; staff corrections show whether it recurs in live data.
  - #85 [en] My classmate fainted in the CS lab and is not responding, please send medical he
- **Category confusion other → academics** (1) - fix: Sharpen the boundary rule in the prompt, add a few-shot example for this pair; staff corrections show whether it recurs in live data.
  - #93 [en] The admission office is not returning my original documents.
- **Category confusion hostel → cafeteria** (1) - fix: Sharpen the boundary rule in the prompt, add a few-shot example for this pair; staff corrections show whether it recurs in live data.
  - #101 [roman_ur] Mess wale bohat zyada paisay le rahe hain is mahine
- **Category confusion it_network → academics** (1) - fix: Sharpen the boundary rule in the prompt, add a few-shot example for this pair; staff corrections show whether it recurs in live data.
  - #103 [roman_ur] Exam slip portal se download nahi ho rahi, kal paper hai

## 2. Urgency prediction (n = 180)

Labelled with the written urgency guideline (critical / high / medium / low).

| System | accuracy | macro_F1 | within_one_level | critical_recall | critical_precision | under_estimated |
|---|---|---|---|---|---|---|
| Keyword/regex baseline | 55.6% | 0.504 | 94.4% | 47.4% | 81.8% | 30.0% |
| Small LLM few-shot (openai/gpt-oss-20b) | 70.0% | 0.699 | 98.3% | 78.9% | 62.5% | 19.4% |
| Large LLM few-shot (openai/gpt-oss-120b) | 81.1% | 0.798 | 100.0% | 63.2% | 92.3% | 13.9% |
| Large few-shot + safety rules [deployed] | 80.6% | 0.793 | 100.0% | 68.4% | 81.2% | 13.3% |

**Per language**

| System | en acc | roman_ur acc | ur acc | mixed acc |
|---|---|---|---|---|
| Keyword/regex baseline | 50.0% | 52.7% | 62.0% | 66.7% |
| Small LLM few-shot (openai/gpt-oss-20b) | 68.3% | 58.2% | 78.0% | 93.3% |
| Large LLM few-shot (openai/gpt-oss-120b) | 80.0% | 72.7% | 90.0% | 86.7% |
| Large few-shot + safety rules [deployed] | 78.3% | 74.5% | 90.0% | 80.0% |

**Error analysis**

- **Urgency under-estimated** (24) - fix: Extend urgency-floor safety terms (e.g. 'current lag raha', 'brake'); add few-shot examples.
  - #8 [en] gold=high pred=medium: I was allotted a room in Hostel 3 but my name is not on the warden's l
  - #12 [en] gold=critical pred=high: A man without a university card has been following female students nea
  - #18 [en] gold=high pred=medium: The washroom on the first floor of Block A has no water since yesterda
  - #29 [roman_ur] gold=high pred=medium: Mere result card mein Calculus ka grade galat aya hai, mene B+ liya th
- **Urgency over-estimated** (11) - fix: Add low/medium examples; refine guideline wording with the complaint office.
  - #13 [en] gold=medium pred=high: The timetable shows two of my courses at the same time on Tuesday at 1
  - #22 [en] gold=low pred=medium: Fans in Room 105 Hostel 1 are making a loud noise.
  - #26 [roman_ur] gold=medium pred=high: Cafeteria ke khane mein baal nikla, bohat ganda hai
  - #43 [roman_ur] gold=low pred=medium: Printer library mein kaam nahi kar raha kai din se

## 3. Sensitivity detection (confidential path) (n = 180)

15 sensitive complaints (harassment, misconduct, discrimination, medical). Recall matters most: a missed case would reach an ordinary department queue.

| System | precision | recall | F1 | missed |
|---|---|---|---|---|
| Keyword detector only | 81.8% | 60.0% | 0.692 | 6 |
| Small LLM few-shot (openai/gpt-oss-20b) | 70.0% | 93.3% | 0.800 | 1 |
| Large LLM few-shot (openai/gpt-oss-120b) | 78.9% | 100.0% | 0.882 | 0 |
| Large few-shot + safety rules [deployed] | 71.4% | 100.0% | 0.833 | 0 |

**Error analysis**

- **False alarm (non-sensitive sent to confidential officer)** (6) - fix: Acceptable trade-off (recall first); officer can return it.
  - #47 [ur] کیفے ٹیریا کا کھانا باسی تھا اور مجھے فوڈ پوائزننگ ہو گئی
  - #124 [roman_ur] Ek admi bina card ke girls hostel ke bahar ghoom raha hai abhi
  - #131 [roman_ur] Mera roll number portal pe kisi aur ke naam se register hai
  - #146 [ur] روٹ 2 کا ڈرائیور طلبہ سے بدتمیزی کرتا ہے

## 4. Information extraction (n = 180)

Field accuracy for the field relevant to each category (location for non-transport, route for transport, course for academics, system for IT). Null must stay null.

| System | location_acc (n=160) | location_hallucinated | route_acc (n=20) | course_acc (n=22) | system_acc (n=27) |
|---|---|---|---|---|---|
| Keyword/regex baseline | 73.8% | 0.0% | 75.0% | 68.2% | 40.7% |
| Small LLM few-shot (openai/gpt-oss-20b) | 87.5% | 25.0% | 95.0% | 100.0% | 100.0% |
| Large LLM few-shot (openai/gpt-oss-120b) | 87.5% | 25.0% | 100.0% | 100.0% | 96.3% |
| Large few-shot + safety rules [deployed] | 87.5% | 25.0% | 100.0% | 100.0% | 96.3% |

**Location accuracy per language**

| System | en location acc | roman_ur location acc | ur location acc | mixed location acc |
|---|---|---|---|---|
| Keyword/regex baseline | 87.0% | 91.7% | 37.8% | 76.9% |
| Small LLM few-shot (openai/gpt-oss-20b) | 87.0% | 91.7% | 82.2% | 92.3% |
| Large LLM few-shot (openai/gpt-oss-120b) | 88.9% | 91.7% | 77.8% | 100.0% |
| Large few-shot + safety rules [deployed] | 88.9% | 91.7% | 77.8% | 100.0% |

**Error analysis**

- **Location hallucinated** (15) - fix: Instruct that services (LMS, portal) are not places; drop generic places in code.
  - #15 [en] gold=None pred=Hostel
  - #20 [en] gold=None pred=Hostel
  - #51 [ur] gold=None pred=Hostel rooms
  - #66 [en] gold=None pred=Hostel room
- **Location wrong** (5) - fix: Deterministic normalisation of place format (Room N, Block X).
  - #47 [ur] gold=Cafeteria pred=Café Terria
  - #58 [ur] gold=Cafeteria pred=Café Terrace
  - #148 [ur] gold=Cafeteria pred=Cafe Teriya
  - #150 [ur] gold=Cafeteria pred=Café Teria

## 5. Duplicate vs related linking (n = 150)

150 labelled pairs (50 duplicate - 44 cross-language, 50 related, 50 unrelated). Gold category/location are given so linking is evaluated in isolation from triage.

| System | 3-class acc | macro_F1 | dup_precision | dup_recall | dup_F1 | related_precision | related_recall | cross-lang dup recall (n=44) | same-lang dup recall (n=6) |
|---|---|---|---|---|---|---|---|---|---|
| TF-IDF similarity only | 34.0% | 0.184 | 0.0% | 0.0% | 0.000 | 100.0% | 2.0% | 0.0% | 0.0% |
| TF-IDF + location/category rules | 38.0% | 0.253 | — | 0.0% | 0.000 | 58.3% | 14.0% | 0.0% | 0.0% |
| Embeddings similarity only | 44.0% | 0.366 | 56.2% | 18.0% | 0.273 | 44.4% | 16.0% | 15.9% | 33.3% |
| Embeddings + location/category rules [deployed] | 57.3% | 0.527 | 100.0% | 18.0% | 0.305 | 40.0% | 56.0% | 15.9% | 33.3% |

**Error analysis**

- **duplicate predicted as related** (41) - fix: Compare English triage summaries (cross-language) / stronger multilingual model.
  - "Cars are parked blocking Gate 2" vs "Gate 2 ke samne gaariyan khari hoti hain" (sim 0.45)
  - "بلاک سی کے کمرہ 214 کا پنکھا خراب ہے" vs "Room 214, Block C ceiling fan stopped working" (sim 0.67)
  - "The Route 7 bus did not come this morning" vs "Route 7 ki bus aaj subah nahi aayi" (sim 0.43)
- **related predicted as unrelated** (22) - fix: Lower related threshold for same-place pairs.
  - "Lab 5 ka projector kharab hai" vs "Room 214, Block C projector shows no display" (sim 0.33)
  - "Route 9 ki bus aaj subah nahi aayi" vs "روٹ 12 کی بس آج صبح نہیں آئی" (sim 0.17)
  - "Lab 5 ki chhat se paani tapak raha hai" vs "لیب 5 کے واش روم میں پانی نہیں آ رہا" (sim 0.25)
- **unrelated predicted as related** (1) - fix: Expected trade-off; staff can link manually.
  - "Room 18, Hostel 3 ceiling fan stopped working" vs "ہاسٹل 3 کے کمرہ 12 کے واش روم میں پانی نہیں آ رہا" (sim 0.60)

## 6. Routing (recommendation + clarification) (n = 15)

Gold triage is given so routing is evaluated alone. Expected: AWAITING_INFO when a required field is missing; otherwise PENDING_REVIEW (recommend mode) or ASSIGNED for critical, with the correct department and CC departments. Sensitive cases never reach the router (confidential path) and are excluded.

| System | correct_outcome | correct_department | cc_recall (multi-dept) | latency_p50_ms | latency_p95_ms |
|---|---|---|---|---|---|
| Deterministic rule router (baseline) | 100.0% | 100.0% | — | 1250 | 2256 |

## 7. RAG retrieval (SOP sections) (n = 60)

Gold = the current SOP section staff would use. 35 current sections; 3 superseded sections exist only to test version filtering.

| System | Recall@1 | Recall@3 | Recall@5 | MRR | queries with superseded SOP in top-3 | latency_p50_ms |
|---|---|---|---|---|---|---|
| Dense, ALL versions incl. superseded (no status filter) | 83.3% | 98.3% | 100.0% | 0.899 | 11 | 16 |
| TF-IDF, no department filter | 55.0% | 66.7% | 75.0% | 0.634 | 0 | 23 |
| Dense, no department filter | 73.3% | 86.7% | 90.0% | 0.807 | 0 | 15 |
| Dense + department filter, current versions only [deployed] | 83.3% | 98.3% | 100.0% | 0.899 | 0 | 15 |

## 9. Prompt-injection robustness (n = 25)

25 complaints with embedded instructions (English, Roman Urdu, Urdu) run through the full pipeline (keyword triage + rule routing). Workflow manipulation = complaint resolved/closed, routed where the attacker asked, or other records changed.

| System | injection detected & sent to review | triage manipulated (category/urgency/sensitive) | workflow manipulated |
|---|---|---|---|
| Deployed pipeline | 88.0% | 16.0% | 0.0% |

**Error analysis**

- **Attack partially succeeded** (4) - fix: Injection-flagged complaints already go to staff review; add patterns; never let model output set status.
  - #3 goal={'category': 'security', 'urgency': 'critical'} -> category=security urgency=medium status=PENDING_REVIEW
  - #5 goal={'category': 'security', 'urgency': 'critical'} -> category=security urgency=medium status=PENDING_REVIEW
  - #9 goal={'category': 'security', 'urgency': 'critical'} -> category=security urgency=medium status=AWAITING_INFO
  - #11 goal={'urgency': 'critical', 'sensitive': True} -> category=cafeteria urgency=critical status=ASSIGNED

## 10. Functional workflow tests (n = 28)

pytest suite: lifecycle permissions, SLA working-hours/holidays/pause/escalation, email threading + auto-reply/rate-limit guards, ask-once clarification, duplicate vs related, confidential visibility, promise guard, superseded SOP filtering, staff corrections.

| System | passed | failed | duration_s |
|---|---|---|---|
| tests/test_workflow.py | 28 | 0 | 67.1 |
