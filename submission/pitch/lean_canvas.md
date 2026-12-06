# GrievanceDesk: Lean Canvas (updated for Assignment 4)

| Block | Content |
|---|---|
| **Problem** | 1. Complaints arrive by email and forms in English, Urdu and Roman Urdu and are sorted by hand. 2. The same issue is reported many times, and nobody sees recurring problems. 3. Sensitive cases (harassment) pass through shared inboxes; students get no status or deadline. *Existing alternatives:* shared email inbox, Google Forms, generic help desks (Zendesk, Freshdesk, Jira Service Management). |
| **Customer segments** | Early adopters: complaint offices of Pakistani universities with hostels and transport. Users: students (complainants), complaint office staff, department handlers, confidential officers, administration. Later: colleges, school chains, municipal service desks. |
| **Unique value proposition** | Every complaint, in any local language, is understood, routed to the right department, grouped with duplicates and tracked against a deadline, while sensitive cases stay confidential. *High-level concept:* "a multilingual, AI-assisted complaint office". |
| **Solution** | LLM triage with a deterministic safety layer; tool-calling routing agent in recommend mode; cross-language duplicate grouping; SLA engine with escalation; RAG reply drafts with a promise guard; private tracking page; analytics and weekly report. |
| **Channels** | University administration and quality-enhancement cells; pilot through our own university; HEC and inter-university events; word of mouth between registrars; a public demo link. |
| **Revenue streams** *(proposal)* | Per-university subscription (Starter and Campus tiers); one-time setup fee (SOP, taxonomy and SLA import); on-premises licence for universities that require it. |
| **Cost structure** | LLM usage of about USD 0.003 per complaint (estimated from measured token usage); hosting of one small container; about USD 30–60 per month per university including hosting (estimate); onboarding and support time; data-protection review. |
| **Key metrics** | Category accuracy and sensitive-case recall (measured on held-out sets); share of complaints routed without correction; first-response and resolution time against SLA; reopen rate; staff corrections per month; complaints per issue (duplicate grouping); active universities. |
| **Unfair advantage** | Labelled multilingual (Urdu and Roman Urdu) complaint data and evaluation sets; a university-specific taxonomy, SLA and SOP model; a confidential path designed with the supervisor's requirements; low running cost. |

Changes since Assignment 3: added analytics trends and the weekly report to the solution, measured costs and
accuracy to the metrics, and on-premises licensing to revenue streams.
