"""Adapters against the saved M0 fixtures. No network: a fake ``Fetcher`` serves the files."""

from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import date
from pathlib import Path

import pytest

from posaoradar.http import FetchError
from posaoradar.models import RawJob, Sector, WorkMode
from posaoradar.offline import FixtureFetcher
from posaoradar.sources import REGISTRY, helloworld, infostud, nsz_search, suk
from posaoradar.sources.base import ParseError


def read(fixtures: Path, relative: str) -> str:
    return (fixtures / relative).read_text(encoding="utf-8")


class TestHelloWorld:
    def test_listing_cards(self, fixtures_dir: Path) -> None:
        html = read(fixtures_dir, "helloworld/listing_programiranje_sorted_newest_trimmed.html")
        jobs = helloworld.parse_listing(html, "https://www.helloworld.rs", "programiranje")
        assert [j.source_id for j in jobs] == [
            "770973",
            "770843",
            "770626",
            "770660",
            "770661",
            "770498",
        ]
        tiac = jobs[2]
        assert tiac.title == "Databricks Data Engineer"
        assert tiac.employer == "TIAC d.o.o."
        assert tiac.location_text == "Novi Sad"
        assert tiac.work_mode_hint is WorkMode.HYBRID
        assert (
            tiac.url == "https://www.helloworld.rs/posao/Databricks-Data-Engineer/TIAC-d.o.o/770626"
        )
        assert tiac.source_categories == ["helloworld/programiranje"]

    def test_card_date_is_the_deadline_and_remote_is_detected(self, fixtures_dir: Path) -> None:
        html = read(fixtures_dir, "helloworld/listing_programiranje_sorted_newest_trimmed.html")
        first = helloworld.parse_listing(html, "https://www.helloworld.rs", "programiranje")[0]
        assert first.deadline == date(2026, 12, 26)
        assert first.published is None
        assert first.location_text == "Inostranstvo, Inostranstvo"
        assert first.work_mode_hint is WorkMode.REMOTE
        assert first.tags[:2] == ["AWS", "Docker"]

    def test_seniority_button_and_next_link(self, fixtures_dir: Path) -> None:
        html = read(fixtures_dir, "helloworld/listing_programiranje_sorted_newest_trimmed.html")
        jobs = helloworld.parse_listing(html, "https://www.helloworld.rs", "programiranje")
        assert jobs[4].seniority_hint == "Senior"
        assert helloworld.parse_next_url(html, "https://www.helloworld.rs") == (
            "https://www.helloworld.rs/oglasi-za-posao/stranica/30"
            "?sort=p_vreme_postavljanja_sort&cat=281&disable_saved_search=0"
        )
        assert helloworld.parse_total(html) == 73
        assert helloworld.parse_next_url("<html></html>", "https://x.invalid") is None

    def test_place_and_mode_split(self) -> None:
        assert helloworld.split_place_and_mode("Novi Sad | Hibrid") == ("Novi Sad", WorkMode.HYBRID)
        assert helloworld.split_place_and_mode("Beograd | Kancelarija") == (
            "Beograd",
            WorkMode.ONSITE,
        )
        assert helloworld.split_place_and_mode("Beograd")[1] is WorkMode.UNKNOWN

    def test_detail_json_ld(self, fixtures_dir: Path) -> None:
        detail = helloworld.parse_detail(
            read(fixtures_dir, "helloworld/detail_jobposting_jsonld.html")
        )
        assert detail.date_posted == date(2026, 12, 7)
        assert detail.valid_through == date(2026, 12, 23)
        assert detail.remote
        assert "Full Stack Mobile Developer" in detail.description

    def test_detail_without_json_ld_is_a_parse_error(self) -> None:
        with pytest.raises(ParseError):
            helloworld.parse_detail("<html><script type='application/ld+json'>{bad</script></html>")

    def test_card_without_title_link_is_a_parse_error(self) -> None:
        with pytest.raises(ParseError):
            helloworld.parse_listing("<h3><a data-job-id=''>x</a></h3>", "https://x.invalid", "c")

    def test_adapter_crawls_pages_and_merges_categories(self, fixtures_dir: Path) -> None:
        fetcher = FixtureFetcher(fixtures_dir)
        options = {
            "base_url": "https://www.helloworld.rs",
            "categories": [
                {"label": "programiranje", "path": "/oglasi-za-posao/programiranje"},
                {"label": "qa", "path": "/oglasi-za-posao/qa"},
            ],
            "max_pages": 2,
        }
        adapter = helloworld.HelloWorldAdapter(fetcher, options)
        jobs = adapter.fetch()
        assert len(jobs) == 6
        # page 2 of programiranje (the rel=next link) and the empty qa page were requested
        assert any("/stranica/30" in url for url in fetcher.requests)
        assert any(url.endswith("/oglasi-za-posao/qa") for url in fetcher.requests)

    def test_enrich_adds_publication_date(self, fixtures_dir: Path) -> None:
        class Detail:
            def get(self, url: str, params: Mapping[str, str] | None = None) -> str:
                return read(fixtures_dir, "helloworld/detail_jobposting_jsonld.html")

            def post_form(self, url: str, data: Mapping[str, str]) -> str:
                raise AssertionError

            def get_pdf_text(self, url: str) -> str:
                raise AssertionError

        adapter = helloworld.HelloWorldAdapter(Detail(), {})
        raw = RawJob(source="helloworld", source_id="1", url="https://x.invalid/1", title="t")
        out = adapter.enrich(raw)
        assert out.published == date(2026, 12, 7)
        assert out.deadline == date(2026, 12, 23)
        assert out.work_mode_hint is WorkMode.REMOTE


class TestInfostud:
    def test_it_listing(self, fixtures_dir: Path) -> None:
        page = infostud.parse_page(
            read(fixtures_dir, "infostud/listing_oglasi-za-posao-it_p1_trimmed.html")
        )
        assert page.total == 114
        raws = [infostud.card_to_raw(c, "https://poslovi.infostud.com") for c in page.cards]
        job = next(r for r in raws if r.source_id == "770552")
        assert job.title == "Saradnik za IT podršku u maloprodaji"
        assert job.employer == "Sport Vision d.o.o."
        assert job.location_text == "Beograd"
        assert job.published == date(2026, 12, 8)  # onlineViewDate = publication
        assert job.deadline == date(2026, 12, 23)  # expirationDate = deadline
        assert job.source_categories == ["infostud/IT", "infostud/tag/Podrška"]
        assert job.url.endswith("/770552")

    def test_work_from_home_flag(self, fixtures_dir: Path) -> None:
        page = infostud.parse_page(
            read(fixtures_dir, "infostud/listing_oglasi-za-posao-it_p1_trimmed.html")
        )
        ai = infostud.card_to_raw(
            next(c for c in page.cards if c.id == 768844), "https://x.invalid"
        )
        assert ai.work_mode_hint is WorkMode.REMOTE

    def test_missing_next_data_is_a_parse_error(self) -> None:
        with pytest.raises(ParseError):
            infostud.parse_page("<html></html>")

    def test_changed_json_shape_is_a_parse_error(self) -> None:
        html = '<script id="__NEXT_DATA__">{"props": {"pageProps": {}}}</script>'
        with pytest.raises(ParseError):
            infostud.parse_page(html)

    def test_salary_text_accepts_text_object_or_nothing(self) -> None:
        assert infostud._salary_text("1000 EUR") == "1000 EUR"
        assert infostud._salary_text({"from": 1000, "to": 2000}) == "1000 2000"
        assert infostud._salary_text(None) == ""

    def test_adapter_merges_pages_and_stops_on_an_empty_page(self, fixtures_dir: Path) -> None:
        fetcher = FixtureFetcher(fixtures_dir)
        adapter = infostud.InfostudAdapter(
            fetcher,
            {
                "base_url": "https://poslovi.infostud.com",
                "pages": ["/oglasi-za-posao-it", "/oglasi-za-posao-it-praktikant"],
                "max_pages": 5,
            },
        )
        ids = {j.source_id for j in adapter.fetch()}
        assert {"770552", "769304", "770010"} <= ids


class TestNszSearch:
    def test_listing_uses_the_work_place_from_the_comment(self, fixtures_dir: Path) -> None:
        html = read(fixtures_dir, "nsz_search/search_place51_vladimirci.html")
        jobs = nsz_search.parse_listing(html, "https://nsz.gov.rs")
        assert [j.source_id for j in jobs] == ["105312", "105310"]
        assert jobs[0].location_text == "Владимирци"  # the visible text says Шабац
        assert "Шабац" in jobs[0].employer
        assert jobs[0].deadline == date(2026, 12, 20)
        assert jobs[0].url == "https://nsz.gov.rs/employee/jobs/preview/105312"

    def test_total_and_belgrade_municipality(self, fixtures_dir: Path) -> None:
        html = read(fixtures_dir, "nsz_search/search_page1_trimmed.html")
        assert nsz_search.parse_total(html) == 435
        jobs = nsz_search.parse_listing(html, "https://nsz.gov.rs")
        assert len(jobs) == 5
        assert jobs[4].location_text == "Београд-Вождовац"

    def test_detail_page(self, fixtures_dir: Path) -> None:
        raw = RawJob(source="nsz_search", source_id="105157", url="u", title="t")
        out = nsz_search.parse_detail(
            read(fixtures_dir, "nsz_search/detail_preview_105157_trimmed.html"), raw
        )
        assert out.published == date(2026, 12, 7)
        assert out.deadline == date(2027, 1, 7)
        assert out.location_text == "Јагодина"
        assert out.source_categories == ["nsz/Информатика и програмирање"]
        assert "Radno iskustvo: Није битно" in out.description
        assert "support" in out.description.lower()
        assert "НАПОМЕНА" not in out.description
        assert out.employment_hint == "Одређено"

    def test_card_without_preview_link_is_a_parse_error(self) -> None:
        with pytest.raises(ParseError):
            nsz_search.parse_listing('<div class="single-job"></div>', "https://nsz.gov.rs")

    def test_adapter_stops_when_a_page_is_empty(self, fixtures_dir: Path) -> None:
        fetcher = FixtureFetcher(fixtures_dir)
        adapter = nsz_search.NszSearchAdapter(
            fetcher, {"base_url": "https://nsz.gov.rs", "max_pages": 30}
        )
        assert len(adapter.fetch()) == 5
        assert len(fetcher.requests) == 2  # page 1, then an empty page 2


class TestSuk:
    def test_rows(self, fixtures_dir: Path) -> None:
        total, rows_html = suk.parse_response(
            read(fixtures_dir, "suk/get-applications_active_p1.json")
        )
        assert total == 8
        jobs = suk.parse_rows(rows_html, "https://www.suk.gov.rs")
        assert len(jobs) == 8
        first = jobs[0]
        assert first.source_id == "6b19222108f80"
        assert first.employer == "МИНИСТАРСТВО ФИНАНСИЈА"
        assert "виши буџетски инспектор" in first.title
        assert first.published == date(2026, 12, 9)
        assert first.deadline == date(2026, 12, 24)
        assert first.sector is Sector.PUBLIC
        assert first.url == "https://www.suk.gov.rs/konkurs/170/6b19222108f80"

    def test_row_without_position_gets_a_generic_title(self, fixtures_dir: Path) -> None:
        _, rows_html = suk.parse_response(read(fixtures_dir, "suk/get-applications_active_p1.json"))
        jobs = suk.parse_rows(rows_html, "https://www.suk.gov.rs")
        assert jobs[1].title == suk.NO_POSITION_TITLE

    def test_closed_rows_are_skipped(self) -> None:
        row = (
            "<tr><td>1.</td><td></td><td>O</td><td>P</td><td>01.01.2026</td><td>02.01.2026</td>"
            "<td><i class='inactive-app'></i></td><td><a class='app-more' href='/konkurs/170/abc1'></a></td></tr>"
        )
        assert suk.parse_rows(row, "https://www.suk.gov.rs") == []

    def test_bad_rows_and_bad_json_are_parse_errors(self) -> None:
        with pytest.raises(ParseError):
            suk.parse_rows("<tr><td>only one</td></tr>", "https://x.invalid")
        with pytest.raises(ParseError):
            suk.parse_response("not json")
        with pytest.raises(ParseError):
            suk.parse_rows("<tr>" + "<td></td>" * 8 + "</tr>", "https://x.invalid")

    def test_detail(self, fixtures_dir: Path) -> None:
        raw = RawJob(source="suk", source_id="x", url="u", title="t")
        out = suk.parse_detail(read(fixtures_dir, "suk/contest_detail_trimmed.html"), raw)
        assert out.location_text == "Београд"
        assert out.description.startswith("Јавни конкурс за попуњавање Извршилачких радних места")
        assert "најмање 5 година радног искуства" in out.description

    def test_adapter_paginates_until_the_total_is_reached(self, fixtures_dir: Path) -> None:
        fetcher = FixtureFetcher(fixtures_dir)
        adapter = suk.SukAdapter(
            fetcher, {"base_url": "https://www.suk.gov.rs", "page_size": 10, "max_pages": 5}
        )
        assert len(adapter.fetch()) == 8
        assert len(fetcher.requests) == 1


def test_registry_has_every_p0_and_p1_source() -> None:
    assert set(REGISTRY) == {
        "helloworld", "infostud", "nsz_search", "suk",  # M1
        "startit", "nsz_poslovi_pdf", "grad_sabac", "grad_novi_sad", "grad_beograd",
        "grad_loznica", "ite", "karijera_ite", "ats_companies", "moja_prva_plata",
        "nsz_programmes", "page_watch",  # M2
    }  # fmt: skip


def test_fixture_fetcher_raises_for_unknown_pages(fixtures_dir: Path) -> None:
    fetcher = FixtureFetcher(fixtures_dir)
    with pytest.raises(FetchError):
        fetcher.get("https://unknown.invalid/")
    with pytest.raises(FetchError):
        fetcher.post_form("https://unknown.invalid/", {})


def test_adapter_option_helpers() -> None:
    adapter = suk.SukAdapter(FixtureFetcher(Path(".")), {"base_url": 5, "page_size": "x"})
    with pytest.raises(TypeError):
        adapter.option_str("base_url")
    with pytest.raises(TypeError):
        adapter.option_int("page_size", 10)


def test_suk_adapter_scans_the_newest_pages_and_keeps_open_rows(fixtures_dir: Path) -> None:
    _, rows_html = suk.parse_response(read(fixtures_dir, "suk/get-applications_active_p1.json"))
    closed_row = rows_html.split("</tr>")[0].replace("active-app", "inactive-app") + "</tr>"
    closed_row = closed_row.replace("6b19222108f80", "closed0001")
    bodies = {"1": rows_html + closed_row, "2": closed_row.replace("closed0001", "closed0002")}
    posted: list[Mapping[str, str]] = []

    class Scripted:
        def get(self, url: str, params: Mapping[str, str] | None = None) -> str:
            raise AssertionError

        def post_form(self, url: str, data: Mapping[str, str]) -> str:
            posted.append(data)
            body = bodies.get(data["pageNumber"], "")
            return json.dumps([{"recordsCount": 4332}, {"html": body}])

        def get_pdf_text(self, url: str) -> str:
            raise AssertionError

    adapter = suk.SukAdapter(
        Scripted(), {"base_url": "https://x.invalid", "page_size": 10, "max_pages": 3}
    )
    jobs = adapter.fetch()
    assert len(jobs) == 8  # the two closed rows are skipped
    assert [p["pageNumber"] for p in posted] == [
        "1",
        "2",
        "3",
    ]  # stops at max_pages or an empty page
    assert all("filters[active]" not in p for p in posted)
