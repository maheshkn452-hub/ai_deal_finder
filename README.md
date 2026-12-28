# AI Deal Finder — Automated Multi-Source Shopping Assistant

**Personal AI Automation Project | Python · Gemini API · SearchApi · Telegram · GitHub Actions**

![Python](https://img.shields.io/badge/Python-3.11-3776AB) ![LLM](https://img.shields.io/badge/Model-Gemini%203.5--flash--lite-4285F4) ![Automation](https://img.shields.io/badge/Schedule-GitHub%20Actions-2088FF) ![Status](https://img.shields.io/badge/Status-Deployed-287745)

| Project information | Details |
|---|---|
| Developer | Mahesha Kothuru Narayanaswamy |
| Repository | `maheshkn452-hub/ai_deal_finder` (Private) |
| Primary use case | Automated daily laptop deal discovery & comparison |
| Data sources | Amazon.in (`amazon_search`) & Flipkart (`google_shopping`, `gl=in`) |
| AI engine | Google Gemini (`gemini-3.5-flash-lite`) via `google-genai` |
| Delivery channel | Telegram Bot API (`mahesha_deal_finder_bot`) |
| Hosting & schedule | GitHub Actions — Daily at 08:00 UTC (09:00 CET) |
| Current status | Live & automated |
| Last updated | 28 December 2026 |

## Overview

`ai_deal_finder` is a fully automated, zero-cost, cloud-based AI shopping assistant that fetches live laptop listings across Amazon.in and Flipkart, uses Gemini to evaluate and select the best overall deal, and delivers a clean, emoji-formatted summary with direct clickable links straight to Telegram.

Designed to run completely hands-free on GitHub Actions, the pipeline completes an end-to-end local run in approximately 4 seconds and a scheduled cloud run in approximately 45 seconds without requiring any always-on server or paid subscription.

## Contents

- [Architecture and workflow](#architecture-and-workflow)
- [Features](#features)
- [Tech stack](#tech-stack)
- [Repository structure](#repository-structure)
- [Local setup and commands](#local-setup-and-commands)
- [Cloud deployment (GitHub Actions)](#cloud-deployment-github-actions)
- [Limitations and future improvements](#limitations-and-future-improvements)

## Architecture and workflow

```mermaid
flowchart TD
    A[GitHub Actions Cron: 08:00 UTC Daily] --> B[Run main.py]
    B --> C[SearchApi: amazon_search — Amazon.in]
    B --> D[SearchApi: google_shopping — Flipkart / India]
    C --> E[Combine Top 10 Live Listings]
    D --> E
    E --> F[Gemini 3.5-flash-lite: Rank & Format Deal]
    F --> G[Telegram Bot API: Send Alert with Direct Links]
