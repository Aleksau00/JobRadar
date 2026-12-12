# PosaoRadar backend (`scraper/`)

Python 3.12. One run (`python -m posaoradar run --data-dir data`) fetches the due sources, classifies and deduplicates their listings, sends alerts and writes `state.json`, `public/jobs.json` and `public/meta.json` into the data directory. The design notes (rules, architecture, feed schema) are kept outside this repository; code comments that cite `prd.md` refer to them.

```
posaoradar/
  models.py      pydantic models: RawJob (adapter output), Job (the public feed), State
  config.py      typed loading of config/*.yaml (unknown keys are errors)
  normalize.py   §6.1 normalisation, dates and deadlines, experience, salary, snippets
  classify.py    §6 drop rules, place, category, level, type, score, tier
  dedupe.py      canonical keys and fuzzy cross-source matching
  lifecycle.py   new/known/merged jobs, closing, pruning, source health
  pipeline.py    one scheduled run, with no disk and no clock
  store.py       reading and writing the three JSON files
  http.py        polite HTTP: robots.txt, delays, back-off
  notify.py      the notifier interface, ntfy, and FCM + ntfy combined
  fcm.py         push through Firebase Cloud Messaging (HTTP v1)
  offline.py     a fake "web" that serves tests/fixtures
  sources/       one adapter per source: fetch() -> list[RawJob]
  __main__.py    the command line
tests/           pytest; fixtures/ (saved pages), golden/ (labelled ads)
scripts/smoke.py manual live check (about ten polite requests)
```

## Commands

```powershell
py -3.12 -m venv .venv
.venv/Scripts/python -m pip install -r requirements-dev.txt
.venv/Scripts/python -m pytest                      # tests + coverage + golden-set precision/recall
.venv/Scripts/python -m ruff check .; .venv/Scripts/python -m ruff format --check .
.venv/Scripts/python -m mypy                        # strict
# from the repository root:
$env:PYTHONPATH = "scraper"
python -m posaoradar run --data-dir data --fixtures scraper/tests/fixtures --dry-run
```

`python -m posaoradar test-push` sends one test message through FCM; it needs `FCM_SERVICE_ACCOUNT_JSON` in the environment (in Actions: *Run workflow* with *test_push*).

`--fixtures DIR` answers every request from saved pages (no network). `--dry-run` writes and sends nothing. `--force` ignores the per-source intervals, `--only suk,helloworld` limits the sources, `--now 2026-12-11T12:00:00+01:00` fakes the clock.

## Python idioms used (for a Java/C#/TypeScript reader)

- **`from __future__ import annotations`** at the top of each file: type hints are evaluated lazily, so a class can name itself or a later class in a hint.
- **pydantic `BaseModel`** is a validated data class: it checks and converts the data when you create it (`Job.model_validate_json(text)` is like deserialising with validation). `model_dump(mode="json")` turns it back into plain JSON data.
- **`StrEnum`**: an enum whose members *are* strings, so `Tier.CORE == "core"` and it serialises as `"core"`.
- **`@dataclass`**: a plain class with generated constructor and equality (like a C# record, but mutable here).
- **`Protocol`** (`Fetcher`, `Notifier`): a structural interface. Any class with the right methods fits; it does not have to declare that it implements it.
- **`ABC` and `@abstractmethod`** (`SourceAdapter`): a normal abstract base class.
- **Comprehensions** such as `[j.id for j in jobs if j.status is Status.OPEN]` are loops that build a list. `is` compares identity (used for enum members); `==` compares values.
- **`dict.get(key)` returns `None` for a missing key**, `dict.setdefault(key, value)` inserts it if missing and returns what is stored.
- **`with path.open() as handle:`** is C#'s `using` / Java's try-with-resources.
- **`# noqa: CODE`** silences one ruff lint rule on that line; each one has a reason next to it. **`# type: ignore`** is avoided.
- **Regular expressions** are compiled once (`re.compile`) and written with `r"..."` raw strings so backslashes are not interpreted twice. `(?<![a-z0-9])` means "not preceded by a letter or digit": that is how a term matches only at the *start* of a word.
- **Generators** (`(x for x in ...)`) appear only in tests.
