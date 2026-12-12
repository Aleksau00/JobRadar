# JobRadar

A personal, zero-cost job alert for new **entry-level IT jobs, internships, first-job programmes and public-sector contests** in Loznica, Šabac, Novi Sad, Belgrade and six nearby towns (Serbia).

It collects listings from job boards and public-sector sites, keeps the ones that fit a junior Computer Science graduate and publishes them as a small JSON feed. An Android app, **JobRadar**, shows the feed, tracks applications and sends notifications ([`app/`](app/)).

> **Status**
>
> | Milestone | State |
> |---|---|
> | Source research (what each site offers and allows) | done |
> | Backend core: classification, deduplication, interim alerts through [ntfy](https://ntfy.sh) | done |
> | More sources: city sites, the weekly NSZ "Poslovi" PDF, company career pages, programmes | done |
> | Flutter Android app | released |
> | Push notifications through Firebase Cloud Messaging | built, not yet confirmed on a phone |

## How it works

- A GitHub Actions workflow runs every 30 minutes by day and hourly at night. Each run fetches the sources that are due, then:
  1. normalises the text (Serbian Cyrillic and Latin, with or without diacritics);
  2. classifies each job by place, category, seniority and opportunity type, and puts it in a tier (`core`, `adjacent`, `stretch`, `possible` or `list_only`);
  3. deduplicates ads that appear on several sites;
  4. pushes new matches to the app through Firebase Cloud Messaging ([ntfy](https://ntfy.sh) is the backup channel);
  5. commits the state to an orphan `data` branch and publishes the feed to GitHub Pages.
- Everything runs on free tiers: nothing runs on a personal computer, and no payment method is attached to any service.
- The matching rules are plain YAML in [`config/`](config/), so tuning them needs no code changes.

### Sources

| Source | Kind |
|---|---|
| HelloWorld | IT job board |
| Infostud | general job board |
| NSZ job search | National Employment Service listings |
| SUK | state-administration contests |
| Startit, company career pages (Lever) | IT job board, employers' own listings |
| City sites of Belgrade, Novi Sad, Šabac and Loznica; ITE; the NSZ "Poslovi" PDF | public-sector and school contests |
| *Moja prva plata*, NSZ programme calls, watched pages | first-job programmes |

## Polite scraping

- The scrapers obey `robots.txt`, make at most one request per 2 seconds per host and identify themselves with an honest User-Agent that links to this repository.
- Detail pages are fetched only for new items, and the published feed holds just a title, employer, places, dates, a link and a snippet of up to 280 characters. It never holds full ad texts or contact details.
- This is a personal, non-commercial project. If you run one of the sites and want a source removed, open an issue.

## Development

Python 3.12. From the [`scraper/`](scraper/) folder:

```powershell
py -3.12 -m venv .venv
.venv/Scripts/python -m pip install -r requirements-dev.txt
.venv/Scripts/python -m pytest                    # tests, coverage and golden-set precision/recall
.venv/Scripts/python -m ruff check .
.venv/Scripts/python -m mypy
```

Run the whole pipeline offline against the saved test pages, writing nothing:

```powershell
$env:PYTHONPATH = "scraper"
python -m posaoradar run --data-dir data --fixtures scraper/tests/fixtures --dry-run
```

More in [`scraper/README.md`](scraper/README.md).

## Repository layout

```
.github/workflows/   ci.yml (lint, types, tests), scrape.yml (the scheduled pipeline) and
                     release-app.yml (signed APK on v* tags)
app/                 the Flutter Android app
config/              classification rules, sources, schedules (YAML)
scraper/             the Python backend, with its tests and saved test pages
```

## Setup (owner only)

1. In *Settings → Pages*, set the source to **GitHub Actions**.
2. Add a repository secret `NTFY_TOPIC`: a long random topic name, which acts as the password. Subscribe to it in the ntfy app on your phone.
3. Set up Firebase for push and add `FCM_SERVICE_ACCOUNT_JSON`: see [`app/README.md`](app/README.md#push-firebase-once).
4. Keep secret scanning and push protection on.
5. Start the first run from *Actions → scrape → Run workflow* with *force* ticked. It only records what the sources list, so alerts start from the second run.
