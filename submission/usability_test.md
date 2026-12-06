# GrievanceDesk usability test: protocol and data sheets

AI-4009 Generative AI, Assignment 4. Facilitators: Abdullah Tahir (21i-0708) and Abdullah Shoaib (21i-0645).

## 1. Purpose and questions

The test checks whether real users can use GrievanceDesk without help and whether it saves complaint-office time
compared with handling complaints by hand.

1. **Efficiency.** How long does it take to triage and route 10 complaints by hand compared with GrievanceDesk?
2. **Accuracy.** How many routing decisions (department, urgency, confidential, missing information, duplicates) are
   correct in each condition, compared with the gold labels?
3. **Complainant tasks.** Can a student submit a complaint in Roman Urdu or Urdu, find its status, answer an
   information request and confirm or reopen the fix without help?
4. **Perceived usability.** System Usability Scale (SUS) score for each role.

## 2. Participants

- **Three classmates** (P1, P2, P3) from AI-4009 or another FAST-NUCES course, not involved in building
  GrievanceDesk. No prior use of the product.
- Each participant plays **both roles**: complainant (part A) and complaint-office staff (part B).
- Recruitment: personal invitation; participation is voluntary and unpaid. Participants are identified only as
  P1-P3 in all records.

## 3. Materials

| Item | Details |
|---|---|
| Product | The deployed demo (https://grievancedesk.onrender.com) or a local instance with `DEMO_SEED=false` and an empty database; email disabled (simulation mode) |
| Complaint sets | Two sets of 10 synthetic complaints, **Set A** and **Set B**, matched in mix: 4 English, 3 Roman Urdu, 2 Urdu script, 1 code-mixed; each set contains 1 critical safety complaint, 1 confidential (harassment) complaint, 1 complaint missing a required detail, 1 duplicate of another complaint in the set, and 6 routine complaints. Complaint texts and gold labels are taken from `data/triage_test.jsonl`; for the duplicate, the team writes a reworded copy of one complaint of the set in another language and labels it with the guideline. The complaint ids chosen for each set are recorded on the data sheet before the first session |
| Manual-condition kit | The 10 complaints of the set as a numbered list (as they would arrive in an inbox), the one-page category and urgency table from `docs/labelling_guideline.md`, the department list from `data/departments.json`, and a blank answer sheet (section 8.2) |
| Accounts | Staff account `office` on the test instance; complainant tasks need no account |
| Timing | Stopwatch or phone timer; the facilitator records times |
| Questionnaires | SUS (section 7), consent form (section 5) |
| Optional | Screen recording, only with explicit consent |

## 4. Procedure (about 45 minutes per participant)

Roles: one team member facilitates (reads the script, does not help), the other times and takes notes.

| Step | Time | Activity |
|---|---|---|
| 1 | 5 min | Welcome, explain the purpose, consent form, remind the participant that it is the product being tested, not them |
| 2 | 10 min | **Part A, complainant tasks** (section 4.1) |
| 3 | 2 min | SUS for the complainant role |
| 4 | 20 min | **Part B, complaint-office tasks**: manual condition and GrievanceDesk condition in counterbalanced order (section 4.2) |
| 5 | 3 min | SUS for the staff role |
| 6 | 5 min | Short interview: what was confusing, what they would change, would they use it |

### 4.1 Part A: complainant tasks

Read each task aloud; start the timer when the participant starts and stop it when they say "done" or after the time
limit. Record success (yes / with help / no), time, and observed problems.

| Task | Instruction to the participant | Success criterion | Limit |
|---|---|---|---|
| A1 | "The fan in your hostel room is broken. Report it in Roman Urdu or Urdu and attach any photo." (photo provided) | Complaint submitted with the photo; tracking page reached | 3 min |
| A2 | "Who is handling your complaint and by when should it be fixed?" | Correct department or "complaint office reviewing" and the expected time read from the tracking page | 1 min |
| A3 | "You were asked for more information about another complaint. Provide it." (facilitator prepares a complaint in `AWAITING_INFO` and gives its tracking link) | Missing detail sent from the tracking page; status leaves `AWAITING_INFO` | 2 min |
| A4 | "The university says your complaint is fixed, but it is not. Tell them." (facilitator prepares a `RESOLVED` complaint) | "No, reopen it" used; status `REOPENED` | 1 min |

### 4.2 Part B: complaint-office tasks, manual vs GrievanceDesk

Counterbalancing, to control learning effects:

| Participant | First condition | Second condition |
|---|---|---|
| P1 | Manual with Set A | GrievanceDesk with Set B |
| P2 | GrievanceDesk with Set A | Manual with Set B |
| P3 | Manual with Set B | GrievanceDesk with Set A |

**Manual condition.** The participant receives the printed or on-screen list of 10 complaints and the kit. For
each complaint they fill in the answer sheet: department, urgency, confidential (yes/no), missing detail to ask for
(if any), and duplicate of complaint number (if any). Timing starts when the list is handed over and stops when the
last row is filled.

**GrievanceDesk condition.** Before the session the facilitator submits the 10 complaints of the set through the
portal or `POST /api/complaints` and waits until they are processed. The participant logs in as `office` and, for
each complaint visible to them, opens it from the queues and confirms or corrects the department and CC departments,
checking urgency, and noting confidential, missing-information and duplicate cases from what the console shows.
Timing starts at the dashboard and stops when the participant says all 10 are handled. Accuracy in this condition is
scored on the final state of each complaint after the participant's actions (department, urgency, sensitive flag,
information requested, duplicate link), read from the ticket pages by the facilitator afterwards: this measures the
human-plus-system outcome the product delivers. The confidential complaint is not visible to the office role by
design; it counts as correct if the system routed it to the confidential officer.

Gold labels for scoring come from the dataset. A decision is correct when it matches the gold label (department
from the category mapping, urgency, sensitivity, required field, duplicate pair).

## 5. Consent form

> **GrievanceDesk usability study: participant consent**
>
> You are invited to try GrievanceDesk, a student project for AI-4009 Generative AI at FAST-NUCES. We will time a
> few tasks and ask you to fill in a short questionnaire. The session takes about 45 minutes.
>
> - Participation is voluntary. You may stop at any time without giving a reason, and your data will then be
>   deleted.
> - You will use only **made-up complaints** provided by us. Please do not enter real personal complaints or
>   personal information.
> - We record task times, success, your questionnaire answers and short notes. Your name is not stored with the
>   results; you are identified as P1, P2 or P3.
> - The anonymised results may appear in our course report, demonstration paper and presentation.
> - Screen recording happens only if you tick the box below; recordings are deleted after the course ends.
>
> I have read the above and agree to take part. [ ] I also agree to screen recording.
>
> Participant code: ____  Signature: ______________  Date: ___________
>
> Facilitator: ______________

Signed forms are kept by the team and not uploaded to the repository.

## 6. Measures and analysis

| Measure | How it is computed |
|---|---|
| Time per condition | Total seconds for 10 complaints and seconds per complaint, per participant |
| Time saved | (manual time - GrievanceDesk time) / manual time, per participant |
| Decision accuracy | Correct decisions / total decisions, per field and overall, per condition |
| Task success (part A) | Share of tasks completed without help |
| SUS | Standard scoring (section 7), per role |
| Problems | Each observed problem with its severity (1 = cosmetic, 2 = slows the user, 3 = blocks the task) |

With three participants the results are descriptive only: report each participant, the mean and the range; no
significance test is claimed. SUS scores are interpreted against the commonly used average of 68.

## 7. SUS questionnaire

Answer each statement from 1 (strongly disagree) to 5 (strongly agree), thinking of the role you just played.

| # | Statement |
|---|---|
| 1 | I think that I would like to use this system frequently. |
| 2 | I found the system unnecessarily complex. |
| 3 | I thought the system was easy to use. |
| 4 | I think that I would need the support of a technical person to be able to use this system. |
| 5 | I found the various functions in this system were well integrated. |
| 6 | I thought there was too much inconsistency in this system. |
| 7 | I would imagine that most people would learn to use this system very quickly. |
| 8 | I found the system very cumbersome to use. |
| 9 | I felt very confident using the system. |
| 10 | I needed to learn a lot of things before I could get going with this system. |

Scoring: for odd items subtract 1 from the answer; for even items subtract the answer from 5; add the ten values and
multiply by 2.5 (range 0-100).

## 8. Data sheet templates

### 8.1 Session record (one per participant)

| Field | Value |
|---|---|
| Participant | P_ |
| Date and time | |
| Instance (URL, commit) | |
| Order (from section 4.2) | |
| Recording consent | yes / no |

### 8.2 Manual-condition answer sheet

| # | Department | Urgency | Confidential (y/n) | Missing detail to ask | Duplicate of # |
|---|---|---|---|---|---|
| 1 | | | | | |
| 2 | | | | | |
| 3 | | | | | |
| 4 | | | | | |
| 5 | | | | | |
| 6 | | | | | |
| 7 | | | | | |
| 8 | | | | | |
| 9 | | | | | |
| 10 | | | | | |

### 8.3 Timing and observation log

| Task / condition | Start | End | Seconds | Success (yes / help / no) | Problems observed (severity) |
|---|---|---|---|---|---|
| A1 | | | | | |
| A2 | | | | | |
| A3 | | | | | |
| A4 | | | | | |
| B manual (Set _) | | | | | |
| B GrievanceDesk (Set _) | | | | | |

### 8.4 SUS answers

| Role | Q1 | Q2 | Q3 | Q4 | Q5 | Q6 | Q7 | Q8 | Q9 | Q10 | SUS score |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Complainant | | | | | | | | | | | |
| Staff | | | | | | | | | | | |

## 9. Results

**Status: not yet run.** The protocol, tasks and sheets above are ready; the sessions with three participants have
not taken place, so the tables below are empty and no usability result is claimed in the paper or the product
evaluation report.

**Complaint-office time and accuracy (10 complaints)**

| Participant | Manual time (s) | GrievanceDesk time (s) | Time saved | Manual accuracy | GrievanceDesk accuracy |
|---|---|---|---|---|---|
| P1 | | | | | |
| P2 | | | | | |
| P3 | | | | | |
| Mean (range) | | | | | |

**Complainant tasks**

| Task | P1 | P2 | P3 | Success rate | Mean time (s) |
|---|---|---|---|---|---|
| A1 submit with photo | | | | | |
| A2 read status | | | | | |
| A3 answer information request | | | | | |
| A4 reopen | | | | | |

**SUS**

| Role | P1 | P2 | P3 | Mean |
|---|---|---|---|---|
| Complainant | | | | |
| Staff | | | | |

**Problems found and actions**

| Problem | Seen by | Severity | Action taken or planned |
|---|---|---|---|
| | | | |

## 10. Limitations

Three participants, all students, act as staff, so the staff results show learnability rather than expert use;
synthetic complaints; the GrievanceDesk condition benefits from triage done before timing starts (which is how the
product works in practice, since triage runs in the background). These limits are stated with the results.
