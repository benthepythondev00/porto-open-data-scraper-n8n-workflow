# Listing research: Porto Open Data Dataset Alerts with n8n, Google Sheets and Slack (github)

Date: 2026-12-18
Store: github

## Search terms

- `porto open data n8n`: rank before: not found of 3 (n8n template search for `porto open data` returned 3 unrelated port and Jira workflows on 2026-12-18; the same search returned 59 for `porto`)
- `porto n8n`: rank before: not found of 21 (GitHub repository search 2026-12-18; none is a Porto open data dataset monitor)
- `ckan n8n`: rank before: not found of 3 (GitHub repository search 2026-12-18: ondics/ckan-n8n-workflows, ondics/n8n-nodes-ckan and benthepythondev00/ireland-open-data-scraper-n8n-workflow)
- `open data n8n`: rank before: not found of 141 (GitHub repository search 2026-12-18; checked the top 6, none covers dadosabertos.cm-porto.pt)
- `porto` in Apify Store: our Actor `benthepythondev/porto-open-data-scraper` rank before: #2 of 18 (Apify Store API search 2026-12-18); `porto open data`: #18 of 100 returned; `open data scraper`, `ckan` and `portugal open data`: not found of 100
- `porto open data n8n workflow`: target repository `benthepythondev00/porto-open-data-scraper-n8n-workflow` was free on 2026-12-18 (`gh api repos/benthepythondev00/porto-open-data-scraper-n8n-workflow` answered 404)

## Rivals

- [doggo/ckan-opendata-exporter](https://apify.com/doggo/ckan-opendata-exporter): "CKAN Open Data Exporter: Government Datasets & Files"; `$0.01` per run start plus `$0.001` per result on Free (`from $0.70 / 1,000 results` on the Store page); 3 total users, 2 monthly users, no ratings; no n8n workflow, Action or cross-run dedupe.
- [parseforge/dati-gov-it-italy-open-data-scraper](https://apify.com/parseforge/dati-gov-it-italy-open-data-scraper): "Italy Open Data Scraper - dati.gov.it CKAN Catalog"; `$0.054` start plus `$0.007` per dataset row on Free with 14 separately billed row events; 2 total users, 1 monthly user, 5.0 from 1 rating; Italy only and no workflow package.
- [hipersoft/ckan-open-data-scraper](https://apify.com/hipersoft/ckan-open-data-scraper): "Open Data Scraper: CKAN Government Portals" (listing title uses a dash); `$0.00005` start plus `$0.001` per dataset; 2 total users, 1 monthly user, no ratings; no n8n workflow, Action, Slack or Sheets delivery.
- [plain-build/ckan-open-data-scraper](https://apify.com/plain-build/ckan-open-data-scraper): "CKAN Open Data Portals: Government Datasets"; `$0.00005` start plus `$0.0015` per dataset; 2 total users, 1 monthly user, no ratings; 5 of 7 runs succeeded in the last 30 days (2 failed).
- [themineworks/socrata-open-data](https://apify.com/themineworks/socrata-open-data): "Socrata Open Data Scraper | SoQL Filters, No API Key"; `$0.005` start plus `$0.001` per record; 12 total users, 1 monthly user, no ratings; Socrata portals only.
- [mikelmyers/open-data-release-contract-monitor](https://apify.com/mikelmyers/open-data-release-contract-monitor): "CKAN & Socrata Schema Change Monitor"; `$0.05` per source check; 3 total users, 2 monthly users, no ratings; schema change checks, not new dataset alerts.
- [ondics/n8n-nodes-ckan](https://github.com/ondics/n8n-nodes-ckan): community n8n node for any CKAN API; free MIT; 4 stars; open issues #10 and #11 report a broken Datastore Search filter and missing sort parameter.
- [ondics/ckan-n8n-workflows](https://github.com/ondics/ckan-n8n-workflows): German CKAN admin and maintenance workflows; free, no license file; 4 stars; requires a CKAN API token.
- [Mamoo85/open-data-actor-workflows](https://github.com/Mamoo85/open-data-actor-workflows): 29 open-data and lead-generation actor workflows for n8n, Make and Zapier; free MIT; 0 stars; no Porto workflow and its README says a full n8n import with Google Sheets credentials was not run.

## Applied

- Title: `Porto Open Data Dataset Alerts with n8n, Google Sheets and Slack`
- Repository: `benthepythondev00/porto-open-data-scraper-n8n-workflow` with tag `v1.0.0` so the GitHub Action is usable as `uses: benthepythondev00/porto-open-data-scraper-n8n-workflow@v1.0.0`
- Headline: Importable n8n workflow and GitHub Action that run the Porto Open Data Scraper Apify Actor, keep unseen dadosabertos.cm-porto.pt datasets for 30 days, filter by publisher, and send a digest to Slack with optional Google Sheets rows.
- Description: Leads with the concrete output (dataset ID, name, title, publisher title and slug, tag, resource name, resource URL, dataset URL, publisher description, type, source, scrape time), both delivery paths (n8n and GitHub Action), zero-database 30-day dedupe, publisher filter, JSON and CSV output, the single-tag and single-resource limits of the Actor output, and dated Apify cost facts. The FAQ answers buyer questions about cost, dedupe, credentials, queries, publisher filters, empty runs and the organization description field.
- Why: The CKAN Actors return rows but ship no n8n workflow, GitHub Action, 30-day dataset dedupe, Slack digest or Sheets rows. The existing n8n CKAN tools need a community node with open filter and sort issues, or a self-hosted CKAN admin token. No n8n template or GitHub workflow covers dadosabertos.cm-porto.pt, and the target repository name was free.

## Feature baseline

- Scheduled execution: baseline (7 of 9 rivals: all five Apify Actors run on schedules; the two n8n repos require a trigger; the Action example adds cron); ours: yes, tested by `test_workflow_shape` and the Action cron example in README
- Apify Actor run over HTTP with one token: baseline (5 of 9 rivals); ours: yes, tested by `test_http_node_maps_inputs_to_actor` and `test_cli_against_mock_apify_endpoint`
- Structured dataset fields (title, publisher, tag, resource, URL): baseline (7 of 9 rivals); ours: yes, tested by `test_committed_real_run_and_snapshot` and `test_runner_build_and_parse`
- Google Sheets delivery: baseline (4 of 9 rivals are workflow tools with Sheets examples; none of the CKAN Actors ships one); ours: yes, configured in the workflow JSON and covered by `test_workflow_shape`
- No external database required: baseline (7 of 9 rivals); ours: yes, tested by `test_code_node_harness` with n8n workflow static data and `test_runner_apply_seen` with a JSON state file
- No LLM provider key required: baseline (9 of 9 rivals); ours: yes, no LLM key or provider appears in the bundle, checked by `test_docs_and_metadata`
- Duplicate prevention across runs with a stable dataset ID: differentiator (0 of 9 rivals); ours: yes, tested by `test_code_node_harness` and `test_runner_apply_seen`
- Publisher filter after the Actor call: differentiator (hipersoft and plain-build Actors accept an org filter, but 0 of 9 workflow packages ship one); ours: yes, tested by `test_code_node_harness` and `test_runner_build_and_parse`
- Slack digest: differentiator (n8n gallery templates for other sources only); ours: yes, configured in the workflow JSON and digest format tested by `test_code_node_harness` and `test_runner_format_digest`
- GitHub Action plus release in the same package: differentiator (0 of 9 rivals); ours: yes, tested by `test_docs_and_metadata` and published as tag `v1.0.0`
- JSON, CSV and GitHub output from the runner: differentiator (0 of 9 rivals); ours: yes, tested by `test_cli_against_mock_apify_endpoint`
- Full resource arrays and per-dataset licence fields: differentiator (parseforge Italy and the Actor's CKAN source expose them; ours: missing because the Actor returns the first tag and first resource and no licence field)
- Native CKAN write operations: differentiator (ondics/n8n-nodes-ckan only); ours: no

## AI search (GEO/AEO)

- "How do I get daily alerts for new Porto open data datasets in n8n?": answered by the README "Quick start in n8n" steps and the workflow sticky note "Start here".
- "Is there an n8n workflow for Porto open data with only-new deduplication?": answered by the README intro and FAQ "Does it send only new datasets?".
- "Can I run the Porto Open Data Scraper from GitHub Actions?": answered by the README "GitHub Action" section and `action.yml`.
- "How much does the Porto Open Data Scraper cost per run?": answered by the README "Cost" section with dated Free plan event prices and the Actor page link.
- "Does dadosabertos.cm-porto.pt need a login or API key?": answered by the README FAQ "Does it need a dadosabertos.cm-porto.pt login or API key?".
- "How do I watch only datasets from the Município do Porto or STCP?": answered by the README "Search settings" `organization` row and FAQ "How do I watch only one publisher?".

## Rank after live

(day 7 and day 30 reads are appended here by the engine)
