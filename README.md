# Porto Open Data Dataset Alerts with n8n, Google Sheets and Slack

This repository contains an importable **n8n workflow** and a matching **GitHub Action** that run the [Porto Open Data Scraper](https://apify.com/benthepythondev/porto-open-data-scraper) Apify Actor, keep only unseen datasets from dadosabertos.cm-porto.pt for 30 days, filter by publisher, and send a digest to Slack with optional Google Sheets rows. It is built for policy analysts, journalists, researchers, civic technologists and data engineers tracking new datasets from the Porto municipal open data portal.

The workflow runs with an Apify API token and n8n workflow static data. It needs no database, LLM key or separate scraping code. dadosabertos.cm-porto.pt itself needs no login, cookie or API key.

## What is in this repository

- `workflows/porto-open-data-datasets.json`: importable n8n workflow with sticky notes, a Set node for every search setting, 30-day only-new deduplication, a publisher filter, normalized dataset fields, a Slack digest and Google Sheets append.
- `action.yml` and `scripts/run_porto_datasets.py`: composite GitHub Action and standard-library Python CLI that run the same Actor and write a JSON array, a CSV and a plain-text digest.
- `examples/real-run.json`: five real rows from the live Actor run on 18 December 2026 (run `v5dUnd92MmhDvcEZx`, dataset `MalJuOOPRHnZms0Gp`). Rows include `Condicionamentos não programados` and `Condicionamentos de trânsito` from the Município do Porto and `Horários, paragens e rotas da STCP` from STCP.
- `examples/input-real-run.json`: the input used for the live run (`query: ""`, `maxResults: 5`).
- `data/actor.json`: snapshot of the public Apify Store metadata and pricing events.
- `tests/`: offline tests for the workflow JSON, the Code node logic, the runner CLI and the published bundle.
- `docs/listing-research.md` and `docs/launch-plan.md`: listing research and launch notes.

## Quick start in n8n

1. Create an n8n **HTTP Request** credential of type **Header Auth**. Set the header name to `Authorization` and the value to `Bearer YOUR_APIFY_TOKEN` (the full header looks like `Authorization: Bearer YOUR_APIFY_TOKEN`). Never put a token in the workflow JSON.
2. In n8n, create a new workflow, choose **Import from File** and select `workflows/porto-open-data-datasets.json`.
3. Open **Set search settings** and edit the search values. The defaults watch the whole portal with an empty query, keep up to 10 datasets and leave the Slack webhook placeholder to replace. Set `query` to a keyword such as `mobilidade`, `estacionamento` or `residuos`, or leave it empty to watch the latest datasets across the catalogue.
4. Select your Header Auth credential on **Run Porto Open Data Scraper**.
5. Replace the Slack webhook URL in **Set search settings** and the Google Sheet ID on **Append to Google Sheets**. Disable either destination node if you only need one.
6. Click **Execute workflow** once to confirm rows, then activate **Daily schedule**.

If no datasets are returned, or every returned dataset was seen in the last 30 days, the Code node returns no items and the Slack and Sheets nodes are skipped.

## Search settings

| Setting | Default | What it does |
|---|---|---|
| `query` | empty | Keyword sent to the Actor, matched against dataset name, title and description. Examples: `mobilidade`, `estacionamento`, `residuos`. Leave empty to watch the latest datasets from all publishers. Up to 200 characters. |
| `maxResults` | `10` | Maximum datasets requested from the Actor. Accepts 1 to 1000. Keep it small for a daily monitor. |
| `organization` | empty | Optional local filter matched against `organization_title` and `organization_name`, for example `municipio-do-porto` or `STCP`. |
| `slackWebhookUrl` | placeholder | Slack incoming webhook used by **Send Slack digest**. |

The workflow sends `query` and `maxResults` as the Actor input schema expects. The publisher filter runs in the Code node after the Actor returns rows.

## Output fields

Each new dataset becomes one normalized row with these fields:

| Field | Example |
|---|---|
| `dataset_id` | `539db002-9e19-11f1-84ed-6abdb6d5cf34` |
| `name` | `condicionamentos-nao-programados` |
| `title` | `Condicionamentos não programados` |
| `publisher` | `Município do Porto` |
| `publisher_slug` | `municipio-do-porto` |
| `tag` | `Condicionamentos` |
| `resource_name` | `Condicionamento não programados` |
| `resource_url` | `https://dadosabertos.cm-porto.pt/dataset/.../download/ext-condicionamentos-nao-programados-geojson.geojson` |
| `dataset_url` | `https://dadosabertos.cm-porto.pt/dataset/condicionamentos-nao-programados` |
| `description` | Organization description from the Actor output |
| `dataset_type` | `dataset` |
| `source` | `Porto Open Data` |
| `scraped_at` | `2026-12-18T03:59:10.388671+00:00` |

The Actor returns one flat row per dataset with `id`, `organization_id`, `organization_name`, `organization_title`, `tags_id`, `tags_name`, `resources_id`, `resources_name`, `resources_url`, `name`, `title`, `url`, `description`, `type`, `source` and `scraped_at`. It exposes the first tag and first resource of each dataset (`tags.0` and `resources.0`). The workflow keeps those values and adds `publisher`, `tag`, `resource_name`, `dataset_url` and `resource_url` aliases for spreadsheets. Open `dataset_url` for the full resource list. The Actor's `description` field holds the publishing organization's description, not the dataset notes.

The Slack digest lists the new datasets with publisher, tag, resource name, resource URL and dataset link. Google Sheets receives one flattened row per new dataset. Malformed links such as `http://https://...` are repaired to `https://...` in `dataset_url` and `resource_url`.

## GitHub Action

The same repository ships a composite GitHub Action for scheduled or CI runs without n8n:

```yaml
name: Porto open data digest

on:
  schedule:
    - cron: "0 8 * * 1-5"
  workflow_dispatch:

jobs:
  porto-open-data:
    runs-on: ubuntu-latest
    steps:
      - uses: benthepythondev00/porto-open-data-scraper-n8n-workflow@v1.0.0
        id: porto
        with:
          apify_token: ${{ secrets.APIFY_TOKEN }}
          query: "mobilidade"
          max_results: "25"
          organization: ""
          only_new: "true"
          state_path: "porto-datasets-seen.json"
          output_path: "porto-datasets.json"
          csv_path: "porto-datasets.csv"
      - run: echo "${{ steps.porto.outputs.digest }}"
```

The Action writes the JSON array to `output_path`, the flat CSV to `csv_path` and exposes four outputs: `count`, `digest`, `output_path` and `csv_path`. Keep `state_path` in a cache or commit it between runs so `only_new` suppresses dataset IDs seen in the last 30 days.

Run the same runner locally with Python 3.9 or newer:

```bash
APIFY_TOKEN=your_token python3 scripts/run_porto_datasets.py \
  --query "mobilidade" \
  --organization "municipio-do-porto" \
  --max-results 25 \
  --only-new \
  --output porto-datasets.json \
  --csv-output porto-datasets.csv
```

Add `--dry-run` to print the Actor input and filters without making a request.

## Cost

The workflow and runner code are MIT licensed and free. Apify bills the Actor separately under pay-per-event pricing. Every run charges a start event plus the per-result event for each dataset the Actor saves to its dataset.

As of 18 December 2026, the Apify Store page listed the Actor from $2.00 per 1,000 results, and the Free plan event prices were $0.0025 per saved dataset and $0.00005 per run start (about $2.00 per 1,000 datasets plus the start event). A run returning 100 datasets therefore costs about $0.25 plus the start event and platform usage. Check the [Actor page](https://apify.com/benthepythondev/porto-open-data-scraper) for current rates before your first paid run.

The n8n deduplication and publisher filter run after the Actor returns rows, so a scheduled run still pays for every dataset the Actor saves, including datasets you saw on an earlier day. Keep `query`, `organization` and `maxResults` narrow to keep runs small.

When a query matches no datasets, the Actor fails the run with HTTP 400 `run-failed` instead of returning an empty dataset. The HTTP Request node stops the workflow and sends no alert, so widen the query or clear the filter.

## Data licence and attribution

Porto Open Data publishes each dataset under its own licence. On 18 December 2026 the dadosabertos.cm-porto.pt catalogue returned 61 datasets labelled Creative Commons CCZero, 1 Open Data Commons Attribution License, 2 Open Data Commons Open Database License (ODbL) and 3 datasets without a licence field. Read the [Porto Open Data terms](https://dadosabertos.cm-porto.pt/termos-e-condicoes) before redistributing datasets. The terms state that data can be consulted, searched and reused under the licence applicable to each dataset. Preserve `publisher`, `dataset_url` and `resource_url` so you can honour attribution, and check the licence on each dataset page. This repository is an independent automation package and is not affiliated with or endorsed by the Município do Porto or any publisher on the portal.

## Compared with other n8n and GitHub options

| Option | What it offers | How this repository differs |
|---|---|---|
| [doggo/ckan-opendata-exporter](https://apify.com/doggo/ckan-opendata-exporter) | Generic CKAN portal exporter: `$0.01` per run start plus `$0.001` per dataset; 3 total users, 2 monthly users; no ratings on 18 December 2026. | Ships no n8n workflow, GitHub Action or 30-day dataset dedupe. Ours adds an importable workflow, Action, digest, CSV and publisher filter around the `$2.00` per 1,000 row Actor. |
| [parseforge/dati-gov-it-italy-open-data-scraper](https://apify.com/parseforge/dati-gov-it-italy-open-data-scraper) | Italy `dati.gov.it` CKAN catalog with 14 separately billed row events; `$0.054` start plus `$0.007` per dataset row on Free; 2 total users; 5.0 from 1 rating. | Covers Italy only, no n8n workflow or GitHub Action. Ours targets Porto with one flat row per dataset and two delivery paths. |
| [hipersoft/ckan-open-data-scraper](https://apify.com/hipersoft/ckan-open-data-scraper) | Generic CKAN portals with organization and format filters; `$0.00005` start plus `$0.001` per dataset; 2 total users; no ratings. | Has no importable workflow, Slack or Sheets delivery or cross-run dedupe. Ours adds the automation layer with n8n static data and a state file. |
| [plain-build/ckan-open-data-scraper](https://apify.com/plain-build/ckan-open-data-scraper) | Italy `dati.gov.it` and South Australia `data.sa.gov.au` CKAN catalogs; `$0.00005` start plus `$0.0015` per dataset; 2 total users; 5 of 7 runs succeeded in 30 days. | Limited to two portals, no n8n workflow or GitHub Action, and its last 30 days show 2 failed runs. Ours wraps an Actor with 29 of 29 successful runs in 30 days. |
| [themineworks/socrata-open-data](https://apify.com/themineworks/socrata-open-data) | Socrata government portals with SoQL filters; `$0.005` start plus `$0.001` per record; 12 total users, 1 monthly; no ratings. | Covers Socrata portals, not Porto's CKAN portal, and ships no workflow package. |
| [ondics/n8n-nodes-ckan](https://github.com/ondics/n8n-nodes-ckan) | Community n8n node for any CKAN API; MIT; 4 stars. | Requires installing a community node and building the workflow; open issues report a broken Datastore Search filter and missing sort parameter. Ours is one importable workflow with no community node. |
| [ondics/ckan-n8n-workflows](https://github.com/ondics/ckan-n8n-workflows) | German CKAN admin and maintenance workflows; no license file; 4 stars. | Built for managing a CKAN instance with an API token, not monitoring the Porto catalogue. Ours works read-only against the public portal through the Actor. |
| [Mamoo85/open-data-actor-workflows](https://github.com/Mamoo85/open-data-actor-workflows) | 29 open-data and lead-generation actor workflows for n8n, Make and Zapier; MIT; 0 stars. | No Porto or dadosabertos.cm-porto.pt workflow, and its README says a full n8n import with Google Sheets credentials was not run. Ours adds 30-day dataset dedupe, Slack digest and a tested Action. |

## FAQ

### What does the workflow return?

One row per new dadosabertos.cm-porto.pt dataset with dataset ID, name, title, publisher title and slug, tag, resource name, resource URL, dataset URL, publisher description, dataset type, source and scrape time.

### Does it send only new datasets?

Yes. The Code node stores seen dataset IDs in n8n workflow static data for 30 days. Repeated runs skip datasets already seen in that window and send nothing when no new datasets remain. The GitHub Action does the same with `--only-new` and a JSON state file.

### Does it need a database or LLM key?

No. The only external credential is an Apify API token. Slack and Google Sheets are optional destinations. There is no database, Airtable or AI provider key.

### How much does a run cost?

Apify pay-per-event pricing applies: a start event plus one per-result event for every dataset saved to the dataset. The exact rates are on the [Porto Open Data Scraper Actor page](https://apify.com/benthepythondev/porto-open-data-scraper). On the Free plan on 18 December 2026 that is $0.00005 per run start and $0.0025 per saved dataset.

### What happens when the query returns no results?

The Actor fails the run with HTTP 400 `run-failed` rather than saving an empty dataset. The n8n HTTP Request node stops the workflow, so no empty Slack message or Sheets row is sent. Widen the query, clear the publisher filter or check the portal.

### What happens when the Actor fails?

The Apify endpoint returns an error and the n8n HTTP Request node stops the workflow, so no partial or stale alert is sent. Check the Actor run log in Apify Console and retry later.

### Does it need a dadosabertos.cm-porto.pt login or API key?

No. The Actor reads the public dadosabertos.cm-porto.pt CKAN API, which needs no portal account, login or API key. Only your Apify API token is needed to run the Actor.

### What queries work?

Plain keywords such as `mobilidade`, `estacionamento`, `ciclovias` or `residuos` work. Leave `query` empty to watch the latest datasets across the whole catalogue. Queries are limited to 200 characters in the runner.

### How do I watch only one publisher?

Set `organization` to part of the publisher title or slug, for example `municipio-do-porto`, `STCP`, `metro-do-porto` or `porto-digital`. The filter matches `organization_title` and `organization_name` case-insensitively.

### Why is the description the same for many datasets?

The Actor maps its `description` field to the publishing organization's description in the CKAN response. Dataset-level notes are not part of the Actor output. Open `dataset_url` on dadosabertos.cm-porto.pt to read the dataset notes and the full resource list.

## Development

```bash
python3 -m unittest discover -s tests -v
node tests/workflow_code_harness.mjs
python3 scripts/generate_snapshot.py --check
```

The test suite validates the workflow structure, input mapping, empty-result and failure handling, 30-day deduplication, publisher filter, digest format, normalized fields, mock HTTP requests, the committed real run and the live Actor snapshot.

## Attribution

Built on the **Porto Open Data Scraper** Actor by benthepythondev on Apify: [https://apify.com/benthepythondev/porto-open-data-scraper](https://apify.com/benthepythondev/porto-open-data-scraper). Use the Actor page for the live input schema, output schema and pricing. Every digest ends with `Powered by https://apify.com/benthepythondev/porto-open-data-scraper`.
