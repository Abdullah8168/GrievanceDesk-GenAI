# Assignment 3 submission checklist (upload ONE package to Google Classroom)

| # | Required item | File / action | Done |
|---|---|---|---|
| 1 | Project proposal (Word or PDF) | Proposal doc -> Export -> Word or PDF. Fill the "[from /eval]" cells in Section 8 with your final numbers first | [ ] |
| 2 | Evidence of supervisor approval | Screenshots or PDF of the supervisor's feedback emails (both) | [ ] |
| 3 | Track declaration (Pure Product) | `submission/Track_and_AI_Tools_Declaration.md` -> paste into Word, sign, save as PDF | [ ] |
| 4 | GitHub repository link | https://github.com/Abdullah8168/GrievanceDesk-GenAI (add supervisor + partner as collaborators if private) | [ ] |
| 5 | Evaluation slides or dashboard | `python tools/export_eval.py` -> open `results/eval_dashboard.html` -> Ctrl+P -> Save as PDF; live: http://localhost:8000/eval | [ ] |
| 6 | AI tools declaration | Same file as item 3 | [ ] |

## Before uploading

- [ ] `python -m eval.run_eval --quick` finished (last line "Saved to ...")
- [ ] `python tools/export_eval.py` run after it
- [ ] `python -m pytest -q` shows 28 passed
- [ ] Results committed and pushed (`git add results/eval_report.md results/eval_results.json results/eval_dashboard.html results/triage_predictions.csv`)
- [ ] Abdullah Shoaib has pushed at least one commit from his own account
- [ ] Both members have read `Demo_and_Viva_Script.md` and can explain every part
