"""M2 adapters: parsers on the saved fixtures, plus small inline pages for the cases the
fixtures do not cover. No network: ``FixtureFetcher`` and tiny fakes answer every request."""

from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import date
from pathlib import Path

import pytest

from posaoradar.config import AppConfig, CompanyConfig, WatchConfig
from posaoradar.http import FetchError
from posaoradar.models import RawJob, Sector, WorkMode
from posaoradar.offline import FixtureFetcher
from posaoradar.sources import REGISTRY, build_adapters
from posaoradar.sources.ats import AtsAdapter, lever_url, parse_lever, posting_to_raw
from posaoradar.sources.base import ParseError
from posaoradar.sources.city_sites import (
    GradBeogradAdapter,
    GradLoznicaAdapter,
    GradNoviSadAdapter,
    GradSabacAdapter,
    parse_beograd,
    parse_loznica,
    parse_novi_sad,
    parse_sabac,
)
from posaoradar.sources.common import (
    embedded_text,
    get_with_retry,
    looks_like_job_contest,
    page_text,
    parse_long_date,
)
from posaoradar.sources.ite import IteAdapter, KarijeraIteAdapter, parse_contest_list, parse_feed
from posaoradar.sources.moja_prva_plata import MojaPrvaPlataAdapter, parse_positions_page
from posaoradar.sources.nsz_poslovi_pdf import (
    NszPoslovPdfAdapter,
    parse_archive,
    split_ads,
)
from posaoradar.sources.nsz_programmes import NszProgrammesAdapter, parse_calls
from posaoradar.sources.page_watch import PageWatchAdapter, content_hash
from posaoradar.sources.startit import StartitAdapter, parse_listing

TODAY = date(2026, 12, 11)


def read(fixtures: Path, name: str) -> str:
    return (fixtures / name).read_text(encoding="utf-8")


class MapFetcher:
    """Answers from a dict of URL -> page; counts requests; PDFs come from ``pdfs``."""

    def __init__(self, pages: Mapping[str, str], pdfs: Mapping[str, str] | None = None) -> None:
        self.pages = dict(pages)
        self.pdfs = dict(pdfs or {})
        self.requests: list[str] = []

    def get(self, url: str, params: Mapping[str, str] | None = None) -> str:
        self.requests.append(url if not params else f"{url}?{params}")
        if url not in self.pages:
            raise FetchError(f"no page for {url}")
        return self.pages[url]

    def post_form(self, url: str, data: Mapping[str, str]) -> str:
        raise FetchError("not expected")

    def get_pdf_text(self, url: str) -> str:
        self.requests.append(url)
        if url not in self.pdfs:
            raise FetchError(f"no pdf for {url}")
        return self.pdfs[url]


# --- common helpers --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Јавни конкурс - 28. октобар 2026.", date(2026, 10, 28)),
        ("конкурс - 08. априла 2026.", date(2026, 4, 8)),
        ("конкурс - 27. мај 2026.", date(2026, 5, 27)),
        ("конкурс - 09. јул 2025.", date(2025, 7, 9)),
        ("konkurs - 05. mart 2025.", date(2025, 3, 5)),
        ("konkurs - 31. februar 2025.", None),
        ("konkurs bez datuma", None),
    ],
)
def test_serbian_long_dates(text: str, expected: date | None) -> None:
    assert parse_long_date(text) == expected


def test_job_contest_title_filter() -> None:
    assert looks_like_job_contest("ЈАВНИ КОНКУРС ЗА ПОПУЊАВАЊЕ ИЗВРШИЛАЧКИХ РАДНИХ МЕСТА")
    assert looks_like_job_contest("Oglas za prijem pripravnika")
    assert not looks_like_job_contest("Javni konkurs za dodelu sredstava iz budžeta")
    assert not looks_like_job_contest("Oglas o otuđenju pokretnih stvari")


def test_page_text_falls_back_to_the_text_embedded_in_inline_json() -> None:
    long_text = "Javni konkurs za popunjavanje radnog mesta programer " * 3
    html = (
        "<html><body><nav>menu</nav><p>kratko</p>"
        f'<script>window.__DATA__ = {{"body": "<p>{long_text}</p>", "x": "kratko"}}</script>'
        "</body></html>"
    )
    assert "programer" in embedded_text(html)
    text = page_text(html)
    assert "kratko" in text and "programer" in text and "menu" not in text


# --- Startit ---------------------------------------------------------------------------------


def test_startit_cards(fixtures_dir: Path) -> None:
    jobs = parse_listing(
        read(fixtures_dir, "startit/listing_poslovi_trimmed.html"), "https://startit.rs", TODAY
    )
    assert len(jobs) == 8
    first = jobs[0]
    assert first.source == "startit"
    assert first.source_id == "senior-software-engineer-audio-infotainment-platform"
    assert first.title == "Senior Software Engineer - Audio Infotainment Platform"
    assert first.employer == "Rivian VW Group Technologies"
    assert first.location_text == "Beograd"
    assert first.deadline == date(2026, 12, 12)  # "do 12/12": the year comes from today
    assert first.tags[:2] == ["audio", "embedded"]
    assert first.source_categories == ["startit/poslovi"]


def test_startit_deadline_in_january_belongs_to_the_next_year(fixtures_dir: Path) -> None:
    html = read(fixtures_dir, "startit/listing_poslovi_trimmed.html")
    jobs = parse_listing(html, "https://startit.rs", date(2026, 12, 20))
    assert any(job.deadline == date(2027, 1, 8) for job in jobs)


def test_startit_adapter_and_a_changed_page(fixtures_dir: Path) -> None:
    adapter = StartitAdapter(
        FixtureFetcher(fixtures_dir), {"base_url": "https://startit.rs"}, today=lambda: TODAY
    )
    assert len(adapter.fetch()) == 8
    broken = StartitAdapter(
        MapFetcher({"https://startit.rs/poslovi/": "<html><body>new design</body></html>"}),
        {"base_url": "https://startit.rs"},
    )
    with pytest.raises(ParseError):
        broken.fetch()
    no_title = "<div class='listing-oglas'><p>no link</p></div>"
    with pytest.raises(ParseError):
        parse_listing(no_title, "https://startit.rs", TODAY)


# --- ITE and karijera.ite.gov.rs -------------------------------------------------------------


def test_ite_contest_links(fixtures_dir: Path) -> None:
    jobs = parse_contest_list(
        read(fixtures_dir, "ite/javni-konkursi_trimmed.html"), "https://www.ite.gov.rs"
    )
    assert [j.source_id for j in jobs] == ["12988", "12376", "12209", "10395", "9513", "8532"]
    newest = jobs[0]
    assert newest.published == date(2026, 10, 28)
    assert (
        newest.title == "Јавни конкурс за попуњавање извршилачких радних места - 28. октобар 2026."
    )
    assert newest.sector is Sector.PUBLIC and newest.location_text == "Београд"
    assert jobs[2].published == date(2026, 4, 8)  # "08. априла 2026." (genitive)


def test_ite_skips_a_split_link_and_reads_a_date_without_a_space() -> None:
    html = (
        '<a href="/vest/1/a.php">Јавни</a><a href="/vest/1/a.php"> конкурс за радна места - 20. април 2022.</a>'
        '<a href="/vest/2/b.php">Јавни конкурс - 18. октобар2023.</a>'
    )
    jobs = parse_contest_list(html, "https://www.ite.gov.rs")
    assert [(j.source_id, j.published) for j in jobs] == [
        ("1", date(2022, 4, 20)),
        ("2", date(2023, 10, 18)),
    ]


def test_ite_adapter_reads_the_detail_of_a_new_contest(fixtures_dir: Path) -> None:
    detail = (
        "<html><body><main>"
        + "Programer, razvoj informacionih sistema. " * 12
        + "</main></body></html>"
    )
    pages = {
        "https://www.ite.gov.rs/tekst/4051/javni-konkursi.php": read(
            fixtures_dir, "ite/javni-konkursi_trimmed.html"
        ),
        "https://www.ite.gov.rs/vest/12988/javni-konkurs-za-popunjavanje-izvrsilackih-radnih-mesta.php": detail,
    }
    adapter = IteAdapter(
        MapFetcher(pages),
        {"base_url": "https://www.ite.gov.rs", "contests_path": "/tekst/4051/javni-konkursi.php"},
    )
    jobs = adapter.fetch()
    assert len(jobs) == 6
    assert "Programer" in adapter.enrich(jobs[0]).description
    with pytest.raises(ParseError):
        IteAdapter(
            MapFetcher({"https://www.ite.gov.rs/x": "<html></html>"}),
            {"base_url": "https://www.ite.gov.rs", "contests_path": "/x"},
        ).fetch()


def test_karijera_feed(fixtures_dir: Path) -> None:
    jobs = parse_feed(read(fixtures_dir, "karijera_ite/feed_trimmed.xml"))
    assert [j.source_id for j in jobs] == ["715", "671", "662"]
    assert jobs[0].published == date(2024, 12, 11)
    assert jobs[0].programme_source is True
    assert jobs[1].title == "Стручна пракса у јавној управи"


def test_karijera_feed_with_declared_namespaces_and_garbage() -> None:
    declared = (
        '<rss version="2.0" xmlns:dc="http://purl.org/dc/elements/1.1/"><channel><item>'
        "<title>Nova praksa</title><link>https://k.example/a</link><guid>https://k.example/?p=9</guid>"
        "<pubDate>Mon, 02 Dec 2026 10:00:00 +0000</pubDate><dc:creator>x</dc:creator></item></channel></rss>"
    )
    assert parse_feed(declared)[0].source_id == "9"
    with pytest.raises(ParseError):
        parse_feed("this is not xml <<<")
    with pytest.raises(ParseError):
        parse_feed("<rss><channel><item><title></title></item></channel></rss>")
    adapter = KarijeraIteAdapter(
        MapFetcher({"https://k.example/feed/": declared}), {"feed_url": "https://k.example/feed/"}
    )
    assert len(adapter.fetch()) == 1


# --- NSZ programme calls ---------------------------------------------------------------------


def test_nsz_programme_calls_all_closed_in_the_fixture(fixtures_dir: Path) -> None:
    html = read(fixtures_dir, "nsz_programmes/nzs-konkursi_10_trimmed.html")
    assert parse_calls(html, ["strucna praksa", "pripravnistv"]) == []  # every 2026 call is closed


def test_nsz_programme_calls_open_call_becomes_a_programme_item(fixtures_dir: Path) -> None:
    html = read(fixtures_dir, "nsz_programmes/nzs-konkursi_10_trimmed.html")
    opened = html.replace(" - ЗАТВОРЕН", "").replace(
        "--zatvoren", ""
    )  # reopen the work-experience call
    jobs = parse_calls(opened, ["strucne prakse"])
    assert [j.source_id for j in jobs] == ["77520"]
    assert jobs[0].programme_source is True and jobs[0].published == date(2026, 3, 23)
    assert jobs[0].employer == "Национална служба за запошљавање"
    # a call that matches no keyword (employer training) is not raised
    assert all("ОБУКА" not in j.title for j in parse_calls(opened, ["strucne prakse"]))


def test_nsz_programme_page_without_items_is_a_parse_error() -> None:
    with pytest.raises(ParseError):
        parse_calls("<html><body>redesign</body></html>", ["strucna praksa"])
    adapter = NszProgrammesAdapter(
        MapFetcher({"https://n.example/sadrzaji/nzs-konkursi/10": "<html></html>"}),
        {"base_url": "https://n.example"},
    )
    with pytest.raises(ParseError):
        adapter.fetch()


def test_nsz_programme_adapter_uses_the_default_keywords(fixtures_dir: Path) -> None:
    adapter = NszProgrammesAdapter(
        FixtureFetcher(fixtures_dir), {"base_url": "https://www.nsz.gov.rs"}
    )
    assert adapter.fetch() == []
    assert adapter.may_be_empty


# --- Moja prva plata -------------------------------------------------------------------------


def test_moja_prva_plata_empty_cycle(fixtures_dir: Path) -> None:
    assert (
        parse_positions_page(read(fixtures_dir, "moja_prva_plata/pozicije_empty_trimmed.html"), "u")
        == []
    )


def test_moja_prva_plata_open_cycle_raises_one_programme_item(fixtures_dir: Path) -> None:
    html = read(fixtures_dir, "moja_prva_plata/pozicije_empty_trimmed.html")
    opened = html.replace("нису пронађени резултати претраге.", "")
    jobs = parse_positions_page(opened, "https://m.example/pozicije")
    assert len(jobs) == 1
    assert jobs[0].programme_source and jobs[0].source_id == "positions-open"
    assert jobs[0].url == "https://m.example/pozicije"


def test_moja_prva_plata_changed_page_is_a_parse_error() -> None:
    with pytest.raises(ParseError):
        parse_positions_page("<html><body>maintenance</body></html>", "u")
    adapter = MojaPrvaPlataAdapter(
        MapFetcher({"https://m.example/pozicije": "<html></html>"}),
        {"base_url": "https://m.example"},
    )
    with pytest.raises(ParseError):
        adapter.fetch()


# --- Lever (ATS) -----------------------------------------------------------------------------


def lever_postings(fixtures_dir: Path) -> list[RawJob]:
    company = CompanyConfig(name="Symphony", ats="lever", board="symphony", region="eu")
    body = read(fixtures_dir, "ats_lever/symphony_eu_postings_trimmed.json")
    return [posting_to_raw(p, company) for p in parse_lever(body)]


def test_lever_postings(fixtures_dir: Path) -> None:
    jobs = lever_postings(fixtures_dir)
    assert len(jobs) == 4
    strategist, advisor, architect, engineer = jobs
    assert strategist.source == "ats_companies"
    assert strategist.source_id == "lever-symphony-35ea98b2-8d93-480c-98ae-118e96de8890"
    assert strategist.work_mode_hint is WorkMode.REMOTE
    assert (
        strategist.location_text == "Brazil, Brazil, Romania"
    )  # not Serbia: classified as elsewhere
    assert architect.location_text == "Serbia"  # a country list with Serbia is Serbia-wide
    assert architect.work_mode_hint is WorkMode.HYBRID
    assert engineer.published == date(2025, 1, 30)
    assert advisor.employment_hint == "Remote"


def test_lever_url_depends_on_the_region() -> None:
    eu = CompanyConfig(name="S", ats="lever", board="symphony", region="eu")
    us = CompanyConfig(name="S", ats="lever", board="x")
    assert lever_url(eu) == "https://api.eu.lever.co/v0/postings/symphony?mode=json"
    assert lever_url(us) == "https://api.lever.co/v0/postings/x?mode=json"


def test_lever_garbage_is_a_parse_error() -> None:
    for body in ("not json", '{"a": 1}', '[{"id": 1}]'):
        with pytest.raises(ParseError):
            parse_lever(body)


def test_ats_adapter_fetches_every_company_and_fails_as_a_whole(fixtures_dir: Path) -> None:
    symphony = CompanyConfig(name="Symphony", ats="lever", board="symphony", region="eu")
    adapter = AtsAdapter(FixtureFetcher(fixtures_dir), {}, companies=[symphony])
    assert len(adapter.fetch()) == 4
    unknown = CompanyConfig(name="Nobody", ats="lever", board="nobody", region="eu")
    broken = AtsAdapter(FixtureFetcher(fixtures_dir), {}, companies=[symphony, unknown])
    with pytest.raises(FetchError):
        broken.fetch()


def test_config_rejects_an_ats_that_was_not_verified() -> None:
    with pytest.raises(ValueError, match="unsupported ATS"):
        CompanyConfig(name="X", ats="greenhouse", board="x")


# --- city sites ------------------------------------------------------------------------------


def test_sabac_blocks(fixtures_dir: Path) -> None:
    jobs = parse_sabac(
        read(fixtures_dir, "grad_sabac/javni-i-interni-konkursi_trimmed.html"),
        "https://www.sabac.rs/x/",
    )
    titles = [j.title for j in jobs]
    assert titles[0].startswith("ЈАВНИ КОНКУРС ЗА ПОПУЊАВАЊЕ ИЗВРШИЛАЧКИХ РАДНИХ МЕСТА")
    assert jobs[0].published == date(2026, 9, 4) and jobs[0].url.endswith(".pdf")
    assert jobs[1].published == date(2026, 8, 21) and "ИНТЕРНИ" in jobs[1].title
    assert not any(t.lower().startswith(("образац", "obrazac", "списак")) for t in titles)
    assert len({j.source_id for j in jobs}) == len(jobs)
    assert all(
        j.city_page and j.sector is Sector.PUBLIC and j.location_text == "Шабац" for j in jobs
    )


def test_sabac_page_without_dated_blocks_is_a_parse_error() -> None:
    with pytest.raises(ParseError):
        parse_sabac("<html><body><p>nothing</p></body></html>", "https://www.sabac.rs/x/")


def test_novi_sad_rows(fixtures_dir: Path) -> None:
    jobs = parse_novi_sad(
        read(fixtures_dir, "grad_novi_sad/contest_p0_trimmed.html"),
        "https://www.novisad.rs/lat/contest",
    )
    assert len(jobs) == 6
    assert jobs[1].title == "INTERNI KONKURSI GRADSKE UPRAVE ZA INSPEKCIJSKE POSLOVE"
    assert jobs[1].published == date(2026, 12, 2)
    assert (
        jobs[1].url
        == "https://www.novisad.rs/lat/interni-konkursi-gradske-uprave-za-inspekcijske-poslove"
    )
    assert jobs[1].source_id == "interni-konkursi-gradske-uprave-za-inspekcijske-poslove"
    with pytest.raises(ParseError):
        parse_novi_sad(
            '<div class="views-row"><p>x</p></div>', "https://www.novisad.rs/lat/contest"
        )


def test_novi_sad_adapter_reads_pages_until_one_is_empty(fixtures_dir: Path) -> None:
    fetcher = FixtureFetcher(fixtures_dir)
    adapter = GradNoviSadAdapter(
        fetcher, {"url": "https://www.novisad.rs/lat/contest", "max_pages": 3}
    )
    assert len(adapter.fetch()) == 6
    empty = GradNoviSadAdapter(MapFetcher({"https://n/c": "<html></html>"}), {"url": "https://n/c"})
    with pytest.raises(ParseError):
        empty.fetch()


def test_beograd_cards(fixtures_dir: Path) -> None:
    jobs = parse_beograd(
        read(fixtures_dir, "grad_beograd/gradski-oglasi-i-konkursi_trimmed.html"),
        "https://www.beograd.rs/cir/gradski-oglasi-i-konkursi",
    )
    assert [j.source_id for j in jobs] == ["116920", "116921", "116911", "116905", "116891"]
    assert jobs[0].employer == "Град Београд, Секретаријат за урбанизам и грађевинске послове"
    assert jobs[0].published == date(2026, 12, 11)
    assert jobs[0].url.startswith("https://www.beograd.rs/cir/gradski-oglasi-i-konkursi/a116920/")
    with pytest.raises(ParseError):
        parse_beograd(
            '<a class="simple-news-card__link" href="/x"><p>no id</p></a>',
            "https://www.beograd.rs/",
        )


def test_loznica_table(fixtures_dir: Path) -> None:
    jobs = parse_loznica(
        read(fixtures_dir, "grad_loznica/konkursi_table_trimmed.html"),
        "https://www.loznica.rs/aktuelnosti/konkursi/",
    )
    assert [j.source_id for j in jobs] == [
        "2026-24",
        "2026-23",
        "2026-22",
        "2026-21",
        "2026-20",
        "2026-19",
    ]
    assert jobs[0].published == date(2026, 10, 12) and jobs[0].url.endswith(".pdf")
    assert not any(looks_like_job_contest(j.title) for j in jobs)  # M0: no job contest in the table
    adapter = GradLoznicaAdapter(
        MapFetcher({"https://l/k": "<html><table></table></html>"}), {"url": "https://l/k"}
    )
    with pytest.raises(ParseError):
        adapter.fetch()


def test_city_adapters_read_pdf_or_page_detail_and_skip_word_files() -> None:
    pdf = "https://www.sabac.rs/f/konkurs.pdf"
    fetcher = MapFetcher(
        {"https://b/a1": "<html><body><main>" + "Programer " * 40 + "</main></body></html>"},
        {pdf: "Informaticar, programer, sistem administrator"},
    )
    sabac = GradSabacAdapter(fetcher, {"url": "https://s"})
    assert sabac.has_detail and sabac.detail_decides
    base = RawJob(
        source="grad_sabac",
        source_id="1",
        url=pdf,
        title="Javni konkurs za popunjavanje radnih mesta",
    )
    assert "Informaticar" in sabac.enrich(base).description
    word = base.model_copy(update={"url": "https://www.sabac.rs/f/konkurs.docx", "description": ""})
    assert sabac.enrich(word).description == ""  # nothing requested
    assert fetcher.requests == [pdf]
    page = base.model_copy(update={"url": "https://b/a1", "description": ""})
    assert "Programer" in GradBeogradAdapter(fetcher, {"url": "https://b"}).enrich(page).description
    assert sabac.wants_detail(base)
    assert not sabac.wants_detail(
        base.model_copy(update={"title": "Javni poziv za dodelu sredstava"})
    )


# --- NSZ "Poslovi" PDF -----------------------------------------------------------------------


def fixture_issue_text(fixtures_dir: Path) -> str:
    return FixtureFetcher(fixtures_dir).get_pdf_text(
        "https://x/PDF_Arhiva_poslova/2026/Poslovi%201226.pdf"
    )


def test_archive_lists_issues_newest_first(fixtures_dir: Path) -> None:
    issues = parse_archive(
        read(fixtures_dir, "nsz_poslovi_pdf/archive_2026_trimmed.html"), "https://nsz.gov.rs/"
    )
    assert [i.number for i in issues] == ["1226", "1225", "1224", "1223", "1221-1222", "1220"]
    assert issues[0].published == date(2026, 12, 9)
    assert (
        issues[0].url
        == "https://nsz.gov.rs/filemanager/Files/PDF_Arhiva_poslova/2026/Poslovi%201226.pdf"
    )


def test_pdf_text_is_split_into_ads(fixtures_dir: Path) -> None:
    ads = split_ads(fixture_issue_text(fixtures_dir), date(2026, 12, 9))
    assert [a.employer for a in ads] == [
        "ПУ „ПОЛЕТАРАЦ“",
        "ГИМНАЗИЈА РАШКА",
        "УНИВЕРЗИТЕТ У БЕОГРАДУ ФАРМАЦЕУТСКИ ФАКУЛТЕТ",
        "АДВОКАТ [ИМЕ ПРЕЗИМЕ]",
        "ДОМ ЗДРАВЉА „ЗВЕЗДАРА“",
    ]
    school = ads[1]
    assert school.postal_code == "36350" and school.city == "Рашка"
    assert school.title.startswith("Наставник математике и рачунарства и информатике")
    pharmacy = ads[2]
    assert "програмер пословних и веб апликација" in pharmacy.title
    assert pharmacy.postal_code == "11010"  # the typo "Беогад" is resolved by the postal code
    assert ads[3].deadline == date(2027, 2, 1)
    for ad in ads:  # contact details never reach the cache
        assert "@" not in ad.text and "000/000" not in ad.text


def test_pdf_deadline_typos_are_ignored() -> None:
    text = "ШКОЛА\n21000 Нови Сад, Улица 1\nНаставник информатике\nУСЛОВИ: x. Рок за пријаву 24.12.2028. године.\n"
    assert split_ads(text, date(2026, 12, 9))[0].deadline is None


def test_pdf_adapter_downloads_only_new_issues_and_caches_candidates(
    fixtures_dir: Path, tmp_path: Path
) -> None:
    options = {
        "base_url": "https://www.nsz.gov.rs",
        "archive_path": "/sadrzaj/pdf-arhiva-poslova/4108",
        "recent_issues": 2,
    }
    fetcher = FixtureFetcher(fixtures_dir)
    adapter = NszPoslovPdfAdapter(fetcher, options, tmp_path)
    jobs = adapter.fetch()
    pdf_requests = [r for r in fetcher.requests if r.endswith(".pdf")]
    assert len(pdf_requests) == 2
    assert {j.source_id.split("-")[0] for j in jobs} == {"1226", "1225"}
    teacher = next(j for j in jobs if "информатике" in j.title)
    assert teacher.location_text == "36350 Рашка" and teacher.published == date(2026, 12, 9)
    assert "@" not in (tmp_path / "nsz_poslovi_pdf.json").read_text(encoding="utf-8")

    again = FixtureFetcher(fixtures_dir)
    second = NszPoslovPdfAdapter(again, options, tmp_path).fetch()
    assert [r for r in again.requests if r.endswith(".pdf")] == []  # processed issues are cached
    assert sorted(j.source_id for j in second) == sorted(j.source_id for j in jobs)

    wider = NszPoslovPdfAdapter(again, {**options, "recent_issues": 3}, tmp_path).fetch()
    assert len([r for r in again.requests if r.endswith(".pdf")]) == 1  # only the new issue
    assert len(wider) > len(second)
    narrower = NszPoslovPdfAdapter(again, {**options, "recent_issues": 1}, tmp_path).fetch()
    assert {j.source_id.split("-")[0] for j in narrower} == {"1226"}  # old issues leave the cache


def test_pdf_adapter_structure_checks(tmp_path: Path) -> None:
    options = {"base_url": "https://n", "archive_path": "/a"}
    with pytest.raises(ParseError, match="issue links"):
        NszPoslovPdfAdapter(MapFetcher({"https://n/a": "<html></html>"}), options).fetch()
    archive = '<a href="/f/Poslovi%201.pdf">Број 1226 - 09.12.2026. године</a>'
    fetcher = MapFetcher(
        {"https://n/a": archive}, {"https://n/f/Poslovi%201.pdf": "format changed"}
    )
    with pytest.raises(ParseError, match="no ads"):
        NszPoslovPdfAdapter(fetcher, options, tmp_path).fetch()


# --- page watch ------------------------------------------------------------------------------

PAGE = WatchConfig(name="Programme", url="https://p.example/o-programu")


def watch(html: str, tmp_path: Path, today: date = TODAY) -> list[RawJob]:
    adapter = PageWatchAdapter(
        MapFetcher({PAGE.url: html}), {}, tmp_path, lambda: today, pages=[PAGE]
    )
    return adapter.fetch()


def test_content_hash_ignores_dates_whitespace_scripts_and_tokens() -> None:
    base = "<html><body><h1>Academy</h1><p>Applications open in spring.</p></body></html>"
    noisy = (
        "<html><head><script>var t=1</script></head><body><nav>Home 2026</nav><h1> Academy </h1>"
        "<p>Applications   open in spring.</p><footer>(c) 2027</footer>"
        '<input type="hidden" value="tok123"></body></html>'
    )
    assert content_hash(base) == content_hash(noisy)
    stamped = base.replace("spring.", "spring. Updated 11.12.2026.")
    assert content_hash(stamped) == content_hash(stamped.replace("11.12.2026", "18.12.2027"))
    assert content_hash(base) != content_hash(base.replace("spring", "autumn"))


def test_page_watch_baseline_then_change_then_stable(tmp_path: Path) -> None:
    v1 = "<html><body><p>Applications open in spring.</p></body></html>"
    v2 = "<html><body><p>Applications are OPEN now. Apply!</p></body></html>"
    assert watch(v1, tmp_path) == []  # first look: baseline only
    assert watch(v1, tmp_path, date(2026, 12, 12)) == []
    changed = watch(v2, tmp_path, date(2026, 12, 13))
    assert len(changed) == 1
    item = changed[0]
    assert item.programme_source and item.url == PAGE.url and item.published == date(2026, 12, 13)
    assert item.title == "Page changed: Programme"
    again = watch(v2, tmp_path, date(2026, 12, 20))  # same change: same id, same detection date
    assert [(j.source_id, j.published) for j in again] == [(item.source_id, item.published)]
    v3 = "<html><body><p>Closed. See you next year.</p></body></html>"
    newest = watch(v3, tmp_path, date(2026, 12, 21))
    assert newest[0].source_id != item.source_id  # the next change alerts again


def test_page_watch_without_a_cache_folder_only_records_nothing() -> None:
    adapter = PageWatchAdapter(
        MapFetcher({PAGE.url: "<html><body>x</body></html>"}), {}, None, pages=[PAGE]
    )
    assert adapter.fetch() == [] and adapter.may_be_empty


def test_build_adapters_passes_companies_and_pages(config: AppConfig, tmp_path: Path) -> None:
    adapters = build_adapters(
        config, FixtureFetcher(tmp_path), cache_dir=tmp_path, today=lambda: TODAY
    )
    assert set(adapters) <= set(REGISTRY)
    ats = adapters["ats_companies"]
    watch_adapter = adapters["page_watch"]
    assert isinstance(ats, AtsAdapter) and [c.board for c in ats.companies] == ["symphony"]
    assert isinstance(watch_adapter, PageWatchAdapter) and watch_adapter.pages
    assert json.dumps(sorted(adapters)) == json.dumps(
        sorted(n for n, s in config.sources.items() if n in REGISTRY)
    )


# --- a flaky 404 (Moja prva plata) -----------------------------------------------------------


class Flaky404:
    """Answers HTTP 404 on every other request, as the live server was seen to do."""

    def __init__(self, page: str, failures: int) -> None:
        self.page, self.failures, self.calls = page, failures, 0

    def get(self, url: str, params: Mapping[str, str] | None = None) -> str:
        self.calls += 1
        if self.calls <= self.failures:
            raise FetchError(f"HTTP 404 for {url}")
        return self.page

    def post_form(self, url: str, data: Mapping[str, str]) -> str:
        raise FetchError("not expected")

    def get_pdf_text(self, url: str) -> str:
        raise FetchError("not expected")


def test_a_transient_404_is_retried_but_a_real_outage_still_fails(fixtures_dir: Path) -> None:
    page = read(fixtures_dir, "moja_prva_plata/pozicije_empty_trimmed.html")
    flaky = Flaky404(page, failures=2)
    adapter = MojaPrvaPlataAdapter(flaky, {"base_url": "https://m.example"})
    assert adapter.fetch() == [] and flaky.calls == 3
    gone = Flaky404(page, failures=10)
    with pytest.raises(FetchError, match="HTTP 404"):
        MojaPrvaPlataAdapter(gone, {"base_url": "https://m.example"}).fetch()
    assert gone.calls == 3
    server_error = MapFetcher({})  # a different error is not retried
    with pytest.raises(FetchError):
        get_with_retry(server_error, "https://m.example/x")
    assert len(server_error.requests) == 1
