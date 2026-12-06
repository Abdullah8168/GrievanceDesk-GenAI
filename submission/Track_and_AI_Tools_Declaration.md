# AI-4009 Generative AI - Assignment 4 Declarations

**Project:** GrievanceDesk - AI-Powered Complaint Triage and Routing Platform for Universities
**Group:** Abdullah Tahir (21i-0708), Abdullah Shoaib (21i-0645)
**Supervisor:** Dr. Akhtar Jamil (TA: Sohaib Sulman)
**Repository:** https://github.com/Abdullah8168/GrievanceDesk-GenAI

## 1. Track declaration

We declare that our project follows the **Pure Product** track, as approved by Dr. Akhtar Jamil for Assignment 3.
Our track evidence is the system demonstration paper, the product evaluation report and the product documents
(PRD, API documentation, user guide with deployment runbook).

## 2. AI tools declaration

### Tools used to build the product and write the documents

| Tool | Used for |
|---|---|
| Claude (Anthropic), via Claude Code | Generating, refactoring and debugging code; Docker, CI/CD and deployment configuration; observability integration; writing functional tests; generating synthetic evaluation data (complaints, routing and drafting cases, prompt-injection and noisy inputs); drafting the documentation, the demonstration paper, the product evaluation report, the pitch outline and this declaration |

### AI models used inside the product

| Model / service | Used for |
|---|---|
| `gpt-oss-120b` and `gpt-oss-20b` through an OpenAI-compatible API (Groq during development and Assignment 3 evaluation; Cerebras for the deployed product) | Complaint triage, routing agent (tool calling), RAG reply drafting, LLM judge in the evaluation |
| `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` | Multilingual embeddings for duplicate linking and SOP retrieval (TF-IDF fallback on the free host) |
| Langfuse Cloud | Tracing of model and tool calls (model, prompt version, latency, tokens, cost, errors); not a generative tool |

### How we used and checked the generated work

- Both members reviewed every change through pull requests, ran the application, the functional tests and the
  evaluation, and can explain every component.
- Synthetic evaluation data was checked against `docs/labelling_guideline.md`; evaluation numbers in our
  documents come only from our own runs (`results/`), never from the AI tool.
- Human evaluation ratings were given by people, not by an AI model; the LLM judge was compared against them.
- Market size, pricing and the funding ask in the pitch are our own proposals and are labelled as such.

## 3. Contribution statement

Both members contributed to Assignment 4, each owning complete components and reviewing the other's work.

| Member | Components owned |
|---|---|
| Abdullah Tahir (21i-0708), AI lead | Triage, safety layer and prompt fixes; duplicate linking; RAG reply assistant; extended evaluation sets, robustness and injection tests; human evaluation and judge agreement; AI card; evaluation sections of the paper and report |
| Abdullah Shoaib (21i-0645), product lead | Deployment (Docker, Render), CI/CD pipeline, Langfuse observability, configuration and secrets hardening; analytics trends and weekly report; PRD, API documentation, user guide and runbook, architecture document; investor pitch and Lean Canvas |
| Both | Routing agent; demonstration paper; product evaluation report; demo and viva preparation |

Signed: Abdullah Tahir (21i-0708) ______________   Abdullah Shoaib (21i-0645) ______________
