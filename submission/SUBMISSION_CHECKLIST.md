# Assignment 4 submission checklist (upload ONE package to the course portal)

| # | Required item (brief, Section 9) | File / action | Done |
|---|---|---|---|
| 1 | System demonstration paper, PDF and source | `submission/paper/main.tex` + `refs.bib` → compile (Overleaf or MiKTeX, IEEE template) → `GrievanceDesk_demo_paper.pdf`; include the `.tex` and `.bib` | [ ] |
| 2 | Product evaluation report | `submission/product_evaluation_report.md` → export to PDF | [ ] |
| 3 | Product documents | `docs/prd.md`, `docs/api.md` + `docs/openapi.json`, `docs/user_guide.md` (with deployment runbook) | [ ] |
| 4 | Shared documentation | `README.md`, `docs/architecture.md`, `docs/ai_card.md` | [ ] |
| 5 | Links | GitHub: https://github.com/Abdullah8168/GrievanceDesk-GenAI (instructor has access); deployed product: Render URL from the README | [ ] |
| 6 | AI evaluation datasets and results | `data/*.jsonl`, `results/eval_report.md`, `results/eval_results.json`, `results/human_eval/` (or the repository link with these paths) | [ ] |
| 7 | Investor pitch with updated Lean Canvas | `submission/pitch/GrievanceDesk_pitch.pptx` (Lean Canvas appendix slide) | [ ] |
| 8 | AI tool declaration | `submission/Track_and_AI_Tools_Declaration.md` → sign → PDF | [ ] |

## Before uploading

- [ ] All pull requests merged into `main`; CI green on `main`
- [ ] Deployed product reachable; `/api/health` shows `environment: production` and `tracing: "langfuse"`
- [ ] Full evaluation run with the LLM key (`python -m eval.run_eval`); real results committed
- [ ] Human evaluation sheets filled by both raters and scored (`python -m eval.human_eval score`)
- [ ] Load test run against the deployed URL; latency p50/p95 and cost added to the report
- [ ] No `[[A4-UPDATE]]` or `[[INPUT-NEEDED]]` marker left in `docs/` and `submission/` (`git grep -n "A4-UPDATE\|INPUT-NEEDED"`)
- [ ] Paper is 4 to 6 pages after compiling
- [ ] Both members have pushed commits and can explain every part (`Demo_and_Viva_Script.md`)
- [ ] No `.env`, keys or PDFs of the brief committed (`git ls-files | findstr /i ".env .pdf"` shows only `.env.example`)

## Live demo day

- [ ] Open the deployed URL 5 minutes early (free host sleeps when idle)
- [ ] Local backup running with a working `.env`
- [ ] Langfuse project, `/api/health` and GitHub Actions open in tabs
