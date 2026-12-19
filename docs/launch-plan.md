# Launch week: Porto Open Data Dataset Alerts with n8n, Google Sheets and Slack (github)

Date: 2026-12-18

## Day 1

- Engine job publishes `benthepythondev00/porto-open-data-scraper-n8n-workflow`, pushes the verified bundle, creates the `v1.0.0` release for the GitHub Action, reads back the raw README, workflow JSON, `action.yml`, runner, snapshot and examples, and records the asset through `ecosystem_dist.record_asset` and `organic.record_route`.
- Engine job adds repository topics for `n8n`, `n8n-workflow`, `porto`, `open-data`, `ckan`, `dados-abertos`, `apify`, `portugal`, `github-actions` and `workflow-automation`.

## Day 2-3

- Engine job reads GitHub repository traffic (views, clones), stars, forks and release downloads for `porto-open-data-scraper-n8n-workflow`.
- Draft for Ben only: one short factual reply in an n8n community, civic tech or data journalism thread where someone asks for Porto open data, CKAN or Portugal open-data monitoring, disclosing authorship and linking the repository. No unsolicited posts and no n8n template submission, since Ben skipped n8n template submissions on 2026-10-06.
- Engine job watches Apify Actor runs for `porto-open-data-scraper` and refreshes the real-run example and README run date after later successful runs.

## Day 4-7

- Engine job compares the Apify Actor run count for `porto-open-data-scraper` with the day 1 baseline (123 total runs on 2026-12-18 before the live checks, 2 total users, 1 monthly user, 29 successful runs in the last 30 days, 0 ratings) to check for referral runs.
- Engine job refreshes `data/actor.json` if Apify pricing or metadata drifts.
- Engine job answers any GitHub issue with setup problems and fixes the workflow JSON, runner or CSV output if a real import error is reported.

## Measure

- GitHub repository views: at least 50 by day 7
- GitHub clones and release downloads: at least 10 by day 7
- New Apify runs for `porto-open-data-scraper`: at least 1 attributable to the repository by day 7
- Workflow import or CLI failures reported: 0 unresolved by day 7
