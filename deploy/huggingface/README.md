---
title: GrievanceDesk
emoji: 📨
colorFrom: indigo
colorTo: blue
sdk: docker
app_port: 8000
pinned: false
short_description: Multilingual university complaint triage and routing
---

# GrievanceDesk

GrievanceDesk sorts, routes and tracks university complaints written in English, Urdu or Roman Urdu.
Complaints are triaged by an LLM with a deterministic safety layer, routed by a tool-calling agent that staff
confirm, linked to duplicates, tracked against SLAs, and answered with source-grounded reply drafts.

- Submit a complaint on the home page and follow it with the tracking link.
- Staff console: `/login`. The demo staff password is shared by the team.
- API documentation: `/docs`. Health and model information: `/api/health`.

This Space is deployed automatically from the `main` branch of
[Abdullah8168/GrievanceDesk-GenAI](https://github.com/Abdullah8168/GrievanceDesk-GenAI).
Data is reset whenever the Space restarts.
