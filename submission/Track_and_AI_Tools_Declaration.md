# AI-4009 Generative AI - Assignment 3 Declarations

**Project:** GrievanceDesk - AI-Powered Complaint Triage and Routing Platform for Universities
**Group:** Abdullah Tahir (21i-0708), Abdullah Shoaib (21i-0645)
**Supervisor:** Sohaib Sulman
**Repository:** https://github.com/Abdullah8168/GrievanceDesk-GenAI

## 1. Track declaration

We declare that our project follows the **Pure Product** track, as stated in our approval request and confirmed in
the supervisor's feedback emails, which ask us to "proceed with the project after incorporating the suggested
improvements". The supervisor's emails are attached as evidence of approval.

## 2. AI tools declaration

| Tool | Used for |
|---|---|
| Claude (Anthropic), via Claude Code | Brainstorming the project idea; drafting the approval email and this proposal; generating, refactoring and debugging code; writing functional tests; generating synthetic evaluation data (complaints, duplicate pairs, injection attacks) |
| Groq API: `openai/gpt-oss-120b`, `openai/gpt-oss-20b` | Inside the product: complaint triage, routing agent (tool calling), RAG reply drafting, LLM-judge in evaluation |
| `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` | Inside the product: multilingual embeddings for duplicate linking and retrieval |

Both members reviewed the generated code, ran the application, the 28 functional tests and the evaluation
ourselves, checked the synthetic data labels against our labelling guideline, and can explain every component of
the system.

Signed: Abdullah Tahir (21i-0708) ______________   Abdullah Shoaib (21i-0645) ______________
