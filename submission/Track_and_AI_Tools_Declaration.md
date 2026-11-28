# AI-4009 Generative AI - Assignment 3 Declarations

**Project:** GrievanceDesk - AI-Powered Complaint Triage and Routing Platform for Universities
**Group:** Abdullah Tahir (21i-0708), Abdullah Shoaib (21i-0645)
**Supervisor:** Dr. Akhtar Jamil (TA: Sohaib Sulman)
**Repository:** https://github.com/Abdullah8168/GrievanceDesk-GenAI

## 1. Track declaration

We declare that our project follows the **Pure Product** track, as stated in our approval request and confirmed by Dr. Akhtar Jamil in
his feedback email of 24 Nov 2026, which asks us to "proceed with the project after incorporating the suggested
improvements". His email is attached as evidence of approval.

## 2. AI tools declaration

| Tool | Used for |
|---|---|
| Claude (Anthropic), via Claude Code | Brainstorming the project idea; drafting the approval email and this proposal; generating, refactoring and debugging code; writing functional tests; generating synthetic evaluation data (complaints, duplicate pairs, injection attacks) |
| Groq API: `openai/gpt-oss-120b`, `openai/gpt-oss-20b` | Inside the product: complaint triage, routing agent (tool calling), RAG reply drafting, LLM-judge in evaluation |
| `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` | Inside the product: multilingual embeddings for duplicate linking and retrieval |

Both members reviewed the generated code, ran the application, the 28 functional tests and the evaluation
ourselves, checked the synthetic data labels against our labelling guideline, and can explain every component of
the system.

## 3. Contribution statement

Both members contributed equally to Assignment 3, each owning complete components and reviewing the other's.

| Member | Components owned |
|---|---|
| Abdullah Tahir (21i-0708), AI lead | Multilingual triage and safety layer; duplicate/related linking; RAG reply assistant and promise guard; evaluation script and results; proposal sections 2, 5-8, 13 |
| Abdullah Shoaib (21i-0645), product lead | Lifecycle and access control; complaint portal and tracking page; email threading and safeguards; SLA engine; staff console and analytics; functional tests; Docker setup; proposal sections 3-4, 9-12 |
| Both | Routing agent; evaluation datasets and labelling guideline |

Signed: Abdullah Tahir (21i-0708) ______________   Abdullah Shoaib (21i-0645) ______________
