from __future__ import annotations

from datetime import date

import pytest

from posaoradar.normalize import (
    compile_term,
    fold_diacritics,
    matching_terms,
    normalize_text,
    parse_amount,
    parse_deadline,
    parse_dmy,
    parse_dmy_range,
    parse_number,
    parse_required_years,
    parse_salary,
    sanitize_snippet,
    transliterate,
)


class TestNormalizeText:
    def test_cyrillic_becomes_latin(self) -> None:
        assert (
            normalize_text("Програмер Ђорђе Љубиша Његош Џон")
            == "programer djordje ljubisa njegos dzon"
        )

    def test_diacritics_fold_and_case_is_lowered(self) -> None:
        assert normalize_text("ŠABAC Čačak Đ ć ž") == "sabac cacak dj c z"

    def test_cyrillic_and_latin_spellings_agree(self) -> None:
        assert normalize_text("Нови Сад") == normalize_text("Novi Sad") == "novi sad"

    def test_symbol_tokens_survive(self) -> None:
        assert normalize_text("C# / C++ and .NET") == "c# c++ and .net"

    def test_digit_ranges_and_decimal_commas(self) -> None:
        assert normalize_text("3-5 godina, 1,5 godine") == "3~5 godina 1.5 godine"

    def test_whitespace_and_punctuation_collapse(self) -> None:
        assert normalize_text("  Front-End Developer (m/f) ") == "front end developer m f"

    def test_helpers(self) -> None:
        assert transliterate("ЉЊ") == "ljnj"
        assert fold_diacritics("đš") == "djs"


class TestTerms:
    def test_term_matches_at_word_start(self) -> None:
        term = compile_term("programer")
        assert term.found_in(normalize_text("Senior programera i programerka"))
        assert not term.found_in(normalize_text("reprogramer"))

    def test_whole_word_term(self) -> None:
        qa = compile_term("=qa")
        assert qa.found_in("qa engineer")
        assert not qa.found_in("qatar airways")

    def test_symbol_terms(self) -> None:
        assert compile_term("c#").found_in(normalize_text("C# developer"))
        assert compile_term(".net").found_in(normalize_text(".NET developer"))
        assert not compile_term(".net").found_in(normalize_text("asp.net developer"))

    def test_intern_does_not_match_internal_contest(self) -> None:
        assert not compile_term("=intern").found_in(normalize_text("Interni konkurs"))
        assert compile_term("=intern").found_in(normalize_text("Software Intern"))

    def test_empty_term_is_rejected(self) -> None:
        with pytest.raises(ValueError, match="empty term"):
            compile_term("=")

    def test_matching_terms_returns_labels(self) -> None:
        terms = [compile_term("java"), compile_term("=php"), compile_term("front-end")]
        assert matching_terms("java and front end", terms) == ["java", "front end"]


class TestDates:
    def test_full_date_with_and_without_trailing_dot(self) -> None:
        assert parse_dmy("do 25.12.2026.") == date(2026, 12, 25)
        assert parse_dmy("rok 5. 1. 2027") == date(2027, 1, 5)

    def test_invalid_date_is_none(self) -> None:
        assert parse_dmy("31.02.2026.") is None
        assert parse_dmy("no date here") is None

    def test_range(self) -> None:
        assert parse_dmy_range("07.12.2026. - 07.01.2027.") == (date(2026, 12, 7), date(2027, 1, 7))
        assert parse_dmy_range("07.12.2026.") == (date(2026, 12, 7), None)
        assert parse_dmy_range("nothing") == (None, None)
        assert parse_dmy_range("31.02.2026. 01.03.2026.") == (date(2026, 3, 1), None)

    def test_short_deadline_uses_current_year(self) -> None:
        assert parse_deadline("do 19/12", date(2026, 12, 11)) == date(2026, 12, 19)

    def test_short_deadline_rolls_into_next_year(self) -> None:
        assert parse_deadline("do 05/01", date(2026, 12, 28)) == date(2027, 1, 5)

    def test_short_deadline_with_impossible_date(self) -> None:
        assert parse_deadline("do 31/02", date(2026, 12, 11)) is None

    def test_relative_deadline_words_and_digits(self) -> None:
        published = date(2026, 12, 1)
        text = "Рок за подношење пријава је осам дана од дана оглашавања"
        assert parse_deadline(text, date(2026, 12, 11), published) == date(2026, 12, 9)
        assert parse_deadline(
            "rok je 15 dana od dana objavljivanja", date(2026, 12, 11), published
        ) == date(2026, 12, 16)

    def test_relative_deadline_needs_publication_date(self) -> None:
        assert parse_deadline("rok osam dana od dana objavljivanja", date(2026, 12, 11)) is None

    def test_no_deadline(self) -> None:
        assert parse_deadline("whenever", date(2026, 12, 11)) is None

    def test_parse_number(self) -> None:
        assert parse_number("tri") == 3.0
        assert parse_number("1.5") == 1.5
        assert parse_number("many") is None


class TestRequiredYears:
    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            ("3+ years of experience", 3.0),
            ("Minimum 2 years of experience with Java", 2.0),
            ("3-5 years experience", 3.0),
            ("najmanje tri godine radnog iskustva", 3.0),
            ("најмање 5 година радног искуства у струци", 5.0),
            ("iskustvo od 1,5 godina", 1.5),
            ("6 meseci iskustva", 0.5),
            ("bez radnog iskustva", 0.0),
            ("Radno iskustvo: Није битно", 0.0),
            ("no experience required", 0.0),
            ("Founded 20 years ago, we are a leading company", None),
            ("", None),
        ],
    )
    def test_cases(self, text: str, expected: float | None) -> None:
        assert parse_required_years(text) == expected

    def test_smallest_requirement_wins(self) -> None:
        text = "2 years of experience in Java, 5 years of experience in management is a plus"
        assert parse_required_years(text) == 2.0

    def test_number_without_experience_word_is_ignored(self) -> None:
        assert parse_required_years("our team has 10 years of history") is None


class TestSalary:
    def test_range_with_currency_net_and_period(self) -> None:
        salary = parse_salary("Plata 1.500 - 2.000 EUR neto mesečno")
        assert salary is not None
        assert (salary.min, salary.max, salary.currency, salary.net, salary.period) == (
            1500.0, 2000.0, "EUR", True, "month",
        )  # fmt: skip

    def test_single_amount_in_dinars_gross(self) -> None:
        salary = parse_salary("120000 RSD bruto")
        assert salary is not None
        assert (salary.min, salary.max, salary.currency, salary.net) == (
            120000.0,
            120000.0,
            "RSD",
            False,
        )

    def test_currency_first_and_year_period(self) -> None:
        salary = parse_salary("€40000 per year")
        assert salary is not None
        assert (salary.min, salary.currency, salary.period) == (40000.0, "EUR", "year")

    def test_no_salary(self) -> None:
        assert parse_salary("") is None
        assert parse_salary("competitive salary") is None

    @pytest.mark.parametrize(
        ("token", "expected"),
        [("1.500", 1500.0), ("1,500.50", 1500.5), ("1.500,5", 1500.5), ("2 000", 2000.0),
         ("1500,5", 1500.5), ("2,5", 2.5), ("12", 12.0), ("", None), ("a", None)],
    )  # fmt: skip
    def test_amounts(self, token: str, expected: float | None) -> None:
        assert parse_amount(token) == expected


class TestSnippet:
    def test_short_text_is_unchanged(self) -> None:
        assert sanitize_snippet("Short  text.") == "Short text."

    def test_sentences_with_contacts_are_removed(self) -> None:
        text = "Develop APIs. Send your CV to jobs@example.com today. Call 064 123 4567 now. Team of 5."
        assert sanitize_snippet(text) == "Develop APIs. Team of 5."

    def test_dates_are_not_mistaken_for_phone_numbers(self) -> None:
        assert sanitize_snippet("Rok je 25.12.2026. godine.") == "Rok je 25.12.2026. godine."

    def test_urls_are_removed(self) -> None:
        assert sanitize_snippet("See https://example.com/job for more.") == "See for more."

    def test_long_text_is_cut_at_a_word_boundary(self) -> None:
        snippet = sanitize_snippet("word " * 200)
        assert len(snippet) <= 280
        assert snippet.endswith("…")
        assert "wor…" not in snippet

    def test_long_text_without_spaces(self) -> None:
        assert len(sanitize_snippet("x" * 500)) == 280
