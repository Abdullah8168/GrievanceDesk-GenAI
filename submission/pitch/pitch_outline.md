# GrievanceDesk: investor pitch (about 5 minutes, 10 slides)

Figures marked *measured* come from our evaluation (`results/eval_report.md`). Market size, pricing and the funding
ask are the team's proposals and are labelled as such; confirm them before presenting.

## 1. Title (15 s)
**GrievanceDesk: every student complaint understood, routed and resolved, in English, Urdu or Roman Urdu.**
Abdullah Tahir · Abdullah Shoaib · FAST-NUCES · live demo link

*Notes:* One line: we turn a university's complaint inbox into a tracked, accountable service.

## 2. Problem (35 s)
- Complaint offices sort hundreds of emails and forms by hand; many are in Roman Urdu or Urdu.
- The same broken AC or WiFi outage is reported 20 times; nobody sees the pattern.
- Harassment complaints pass through ordinary shared inboxes.
- Students never learn what happened, and there are no deadlines or escalation.

*Notes:* Tell the story of one complaint lost in a shared inbox for two weeks.

## 3. Solution (35 s)
- **Understand:** an LLM reads any language and extracts category, urgency, place and a summary.
- **Route:** an agent recommends the department; staff confirm in one click; critical cases go out at once.
- **Group:** duplicates from different students become one issue, even across languages.
- **Protect:** sensitive cases go only to a confidential officer.
- **Track:** students follow a private link; SLAs escalate automatically; replies are drafted from the university's
  own procedures and checked so they never promise what policy does not.

*Notes:* "AI proposes, code decides": counting, deadlines, permissions and status changes are deterministic.

## 4. Product demo (60 s)
Live: submit a Roman Urdu complaint → review queue with the AI recommendation → duplicate linked → critical case
assigned at once → prompt-injection attempt sent to review → cited reply draft with the promise guard.

*Notes:* Keep a recorded backup of the demo in case the free host is asleep.

## 5. Evidence it works (30 s)
- Category accuracy **95.0%** on 180 held-out complaints (keyword baseline 81.7%), Urdu script 98% *(measured)*.
- Sensitive-case recall **100%**, none missed *(measured)*.
- SOP retrieval Recall@3 **98.3%**, outdated procedures never retrieved *(measured)*.
- 105 prompt-injection attacks: workflow manipulated in 1.9% with the offline fallback *(measured)*.

*Notes:* Be honest about the weak spot: cross-language duplicate recall is still low and is our next fix.

## 6. Target market (30 s)
- Beachhead: Pakistani universities, more than 250 HEC-recognised institutions *(approximate, from the HEC list)*.
- Each has a complaint office, hostels, transport and IT help desks, but few have a ticketing system that reads Urdu.
- Next: colleges, school chains and municipal service desks with the same multilingual intake problem.

## 7. Business model (30 s) *(proposal)*
- Free pilot for one semester.
- Subscription per university: **Starter** (up to 5,000 students) and **Campus** (larger, SSO, on-premises option).
- Paid setup: import of the university's SOPs, taxonomy and SLA policy.

## 8. Running costs (30 s)
- LLM cost about **USD 0.003 per complaint** for triage, routing and drafting together *(estimated from measured
  token usage; triage alone USD 0.454 per 1,000 complaints, measured)*.
- Hosting: a single small container; the demo runs on a free tier.
- About **USD 30–60 per month per university** including hosting *(estimate)*, so a subscription is high margin.

## 9. Competition (30 s)
| | Zendesk / Freshdesk | Jira Service Management | Email / Google Forms | **GrievanceDesk** |
|---|---|---|---|---|
| Urdu and Roman Urdu understanding | no | no | no | **yes** |
| Confidential harassment path | manual | manual | no | **built in** |
| Duplicate issues across languages | no | no | no | **yes** |
| University SLA calendar and escalation | generic | generic | no | **yes** |
| Cost per university | per-agent licences | per-agent licences | free, no tracking | **low flat fee** |

## 10. Team and ask (35 s)
- **Abdullah Tahir:** AI lead (triage, safety layer, linking, RAG, evaluation).
- **Abdullah Shoaib:** product lead (workflow, SLA, portal, staff console, deployment, CI/CD).
- **Ask (proposal):** seed funding of **USD 20,000** for 12 months:
  - 40% pilots with three universities (onboarding, real labelled data);
  - 30% product (SSO, mobile-friendly portal, photo understanding);
  - 20% hosting and LLM usage;
  - 10% legal and data-protection review.

*Notes:* Close with the demo link and the Lean Canvas in the appendix.

## Appendix: Lean Canvas
See `lean_canvas.md` (slide 11 of the deck).
