from __future__ import annotations

from datetime import date

import pytest

from posaoradar.classify import Classification, Classifier, decide_tier
from posaoradar.config import AppConfig
from posaoradar.models import (
    Category,
    DropReason,
    EmploymentType,
    Level,
    OpportunityType,
    Sector,
    Tier,
    WorkMode,
)
from tests.helpers import make_raw

TODAY = date(2026, 12, 11)


def classify(classifier: Classifier, **overrides: object) -> Classification:
    return classifier.classify(make_raw(**overrides), TODAY)


class TestPlaces:
    def test_name_in_structured_location(self, classifier: Classifier) -> None:
        assert classify(classifier, location_text="Novi Sad").places == ["novi-sad"]

    def test_cyrillic_and_several_places(self, classifier: Classifier) -> None:
        result = classify(classifier, location_text="Нови Сад, Београд")
        assert result.places == ["beograd", "novi-sad"]

    def test_belgrade_municipality_counts_in_structured_field_only(
        self, classifier: Classifier
    ) -> None:
        assert classify(classifier, location_text="Zvezdara").places == ["beograd"]
        # In free text "palilula" is ambiguous (there is one in Niš), so it is not enough.
        free = classify(classifier, location_text="", description="Kancelarija na Palilula")
        assert free.places == ["unknown"]

    def test_postal_code(self, classifier: Classifier) -> None:
        assert classify(classifier, location_text="15300 Лозница").places == ["loznica"]
        assert classify(classifier, location_text="11300 Smederevo").drop is DropReason.ELSEWHERE

    def test_nearby_town(self, classifier: Classifier) -> None:
        assert classify(classifier, location_text="Крупањ").places == ["krupanj"]

    def test_elsewhere_is_dropped(self, classifier: Classifier) -> None:
        assert classify(classifier, location_text="Niš").drop is DropReason.ELSEWHERE

    def test_foreign_remote_is_dropped_as_remote_only(self, classifier: Classifier) -> None:
        result = classify(classifier, location_text="Inostranstvo", work_mode_hint=WorkMode.REMOTE)
        assert result.drop is DropReason.REMOTE_ONLY

    def test_remote_with_one_of_our_places_is_kept_as_unknown_mode(
        self, classifier: Classifier
    ) -> None:
        result = classify(classifier, location_text="Beograd", work_mode_hint=WorkMode.REMOTE)
        assert result.drop is None
        assert result.work_mode is WorkMode.UNKNOWN

    def test_generic_location_gives_unknown_place_and_list_only(
        self, classifier: Classifier
    ) -> None:
        result = classify(classifier, location_text="Srbija")
        assert result.places == ["unknown"]
        assert result.tier is Tier.LIST_ONLY

    def test_place_found_in_title_when_location_is_empty(self, classifier: Classifier) -> None:
        result = classify(classifier, location_text="", title="Junior Java Developer (Šabac)")
        assert result.places == ["sabac"]

    def test_empty_location_and_remote_hint_is_remote_only(self, classifier: Classifier) -> None:
        result = classify(classifier, location_text="", work_mode_hint=WorkMode.REMOTE)
        assert result.drop is DropReason.REMOTE_ONLY

    def test_hybrid_mode_is_passed_through(self, classifier: Classifier) -> None:
        assert classify(classifier, work_mode_hint=WorkMode.HYBRID).work_mode is WorkMode.HYBRID


class TestDropRules:
    def test_internal_contest(self, classifier: Classifier) -> None:
        result = classify(classifier, title="Interni konkurs za programera", sector=Sector.PUBLIC)
        assert result.drop is DropReason.INTERNAL_CONTEST

    def test_internal_contest_in_cyrillic_description(self, classifier: Classifier) -> None:
        result = classify(classifier, description="Интерни конкурс за попуњавање радних места")
        assert result.drop is DropReason.INTERNAL_CONTEST

    def test_joint_internal_and_public_contest_is_kept(self, classifier: Classifier) -> None:
        text = "Интерни и јавни конкурс. Јавни конкурс за програмера."
        assert classify(classifier, description=text).drop is None

    def test_paid_course_is_dropped_unless_free(self, classifier: Classifier) -> None:
        paid = classify(classifier, title="Java kurs", description="Školarina je 300 evra.")
        assert paid.drop is DropReason.PAID_COURSE
        free = classify(
            classifier, title="Java kurs", description="Školarina se ne plaća, kurs je besplatan."
        )
        assert free.drop is None

    def test_soft_negative_dropped_without_a_core_term(self, classifier: Classifier) -> None:
        result = classify(classifier, title="Sales Manager")
        assert result.drop is DropReason.NEGATIVE_TITLE

    def test_soft_negative_kept_with_a_dev_term(self, classifier: Classifier) -> None:
        result = classify(classifier, title="Java Developer - sales platform")
        assert result.drop is None

    def test_always_negative_dropped_even_with_dev_term(self, classifier: Classifier) -> None:
        result = classify(classifier, title="Business Developer (software)")
        assert result.drop is DropReason.NEGATIVE_TITLE

    def test_public_sector_negatives(self, classifier: Classifier) -> None:
        title = "Javni poziv za subvencije za razvoj softvera"
        assert (
            classify(classifier, title=title, sector=Sector.PUBLIC).drop
            is DropReason.NEGATIVE_TITLE
        )
        assert classify(classifier, title=title, sector=Sector.PRIVATE).drop is None

    def test_city_page_javni_poziv_is_negative_unless_programme(
        self, classifier: Classifier
    ) -> None:
        grants = classify(classifier, title="Javni poziv za programere", city_page=True)
        assert grants.drop is DropReason.NEGATIVE_TITLE
        programme = classify(
            classifier, title="Javni poziv - Academy za programere", city_page=True
        )
        assert programme.drop is None

    def test_no_it_signal(self, classifier: Classifier) -> None:
        assert classify(classifier, title="Vozač").drop is DropReason.NO_IT_SIGNAL


class TestCategoryAndScore:
    def test_title_hit_is_classified(self, classifier: Classifier) -> None:
        result = classify(classifier, title="Software Engineer")
        assert result.category is Category.DEV
        assert result.score == 3.0

    @pytest.mark.parametrize(
        ("title", "category"),
        [
            ("QA Engineer", Category.QA),
            ("Tester softvera", Category.QA),
            ("Sistem administrator", Category.OPS),
            ("DevOps Engineer", Category.OPS),
            ("Nastavnik informatike i računarstva", Category.TEACHING),
            ("Poslovni analitičar", Category.ADJACENT),
            ("Saradnik za IT podršku", Category.OPS),
        ],
    )
    def test_categories(self, classifier: Classifier, title: str, category: Category) -> None:
        assert classify(classifier, title=title).category is category

    def test_whole_word_terms_do_not_match_inside_words(self, classifier: Classifier) -> None:
        assert classify(classifier, title="Qatar sales").drop is not None

    def test_teaching_excludes_university_posts(self, classifier: Classifier) -> None:
        result = classify(
            classifier,
            title="Asistent za informatiku i računarstvo",
            employer="Fakultet tehničkih nauka",
        )
        assert result.category is not Category.TEACHING

    def test_description_hits_weigh_one_each(self, classifier: Classifier) -> None:
        result = classify(
            classifier, title="Specijalista", description="Radite sa Java i Python tehnologijama"
        )
        assert result.category is Category.DEV
        assert result.score == 2.0
        assert result.tier is Tier.POSSIBLE

    def test_one_description_hit_is_below_possible(self, classifier: Classifier) -> None:
        result = classify(classifier, title="Specijalista", description="Znanje Java")
        assert result.drop is DropReason.NO_IT_SIGNAL

    def test_source_hint_adds_to_category(self, classifier: Classifier) -> None:
        result = classify(
            classifier, title="Integration Engineer", source_categories=["helloworld/programiranje"]
        )
        assert result.category is Category.DEV
        assert "category:helloworld/programiranje" in result.reasons

    def test_general_hint_alone_is_possible(self, classifier: Classifier) -> None:
        result = classify(classifier, title="Specijalista", source_categories=["infostud/IT"])
        assert result.tier is Tier.POSSIBLE
        assert result.category is None

    def test_reasons_list_matched_terms_and_place(self, classifier: Classifier) -> None:
        reasons = classify(classifier, title="Junior Java Developer").reasons
        assert "place:novi-sad" in reasons
        assert "title:developer" in reasons
        assert "level:junior" in reasons


class TestLevelAndYears:
    @pytest.mark.parametrize(
        ("title", "level"),
        [
            ("Java Intern", Level.INTERN),
            ("Praksa za programere", Level.INTERN),
            ("Junior Developer", Level.JUNIOR),
            ("Developer bez iskustva", Level.JUNIOR),
            ("Medior QA Engineer", Level.MEDIOR),
            ("Senior Developer", Level.SENIOR),
            ("Sr. Developer", Level.SENIOR),
            ("Team Lead Developer", Level.SENIOR),
            ("Software Developer", Level.UNKNOWN),
        ],
    )
    def test_level_from_title(self, classifier: Classifier, title: str, level: Level) -> None:
        assert classify(classifier, title=title).level is level

    def test_interni_is_not_intern(self, classifier: Classifier) -> None:
        result = classify(classifier, title="Programer", description="o internim stvarima")
        assert result.level is Level.UNKNOWN

    def test_level_from_source_seniority_field(self, classifier: Classifier) -> None:
        assert (
            classify(classifier, title="Developer", seniority_hint="Senior").level is Level.SENIOR
        )

    def test_level_hint_from_source_category(self, classifier: Classifier) -> None:
        result = classify(classifier, title="Developer", source_categories=["helloworld/prakse"])
        assert result.level is Level.INTERN
        assert result.opportunity_type is OpportunityType.INTERNSHIP

    def test_public_ranks_only_for_public_sector(self, classifier: Classifier) -> None:
        title = "Samostalni savetnik za informacione tehnologije"
        public = classify(classifier, title=title, sector=Sector.PUBLIC, location_text="Beograd")
        private = classify(classifier, title=title, sector=Sector.PRIVATE, location_text="Beograd")
        assert public.level is Level.SENIOR  # "samostalni savetnik" beats "savetnik"
        assert private.level is Level.UNKNOWN

    def test_junior_rank(self, classifier: Classifier) -> None:
        result = classify(
            classifier, title="Referent za IT podršku", sector=Sector.PUBLIC, location_text="Šabac"
        )
        assert result.level is Level.JUNIOR

    def test_required_years_are_parsed_from_description(self, classifier: Classifier) -> None:
        result = classify(classifier, description="Minimum 4 years of experience")
        assert result.required_years == 4.0
        assert result.tier is Tier.LIST_ONLY


class TestOtherFields:
    def test_programme_in_title(self, classifier: Classifier) -> None:
        result = classify(classifier, title="Symphony Future Experts academy for developers")
        assert result.opportunity_type is OpportunityType.PROGRAMME

    def test_internship_in_title(self, classifier: Classifier) -> None:
        result = classify(classifier, title="Java Internship")
        assert result.opportunity_type is OpportunityType.INTERNSHIP

    def test_employer_named_akademija_is_not_a_programme(self, classifier: Classifier) -> None:
        result = classify(
            classifier, employer="Akademija strukovnih studija", title="Java Developer"
        )
        assert result.opportunity_type is OpportunityType.JOB

    @pytest.mark.parametrize(
        ("hint", "expected"),
        [
            ("Određeno vreme", EmploymentType.FIXED_TERM),
            ("Puno radno vreme", EmploymentType.FULL_TIME),
            ("Skraćeno radno vreme", EmploymentType.PART_TIME),
            ("Zamena odsutnog", EmploymentType.SUBSTITUTE),
            ("Freelance", EmploymentType.FREELANCE),
            ("", None),
        ],
    )
    def test_employment_type(
        self, classifier: Classifier, hint: str, expected: EmploymentType | None
    ) -> None:
        assert classify(classifier, employment_hint=hint).employment_type is expected

    def test_neodredjeno_is_not_fixed_term(self, classifier: Classifier) -> None:
        assert classify(classifier, employment_hint="Neodređeno").employment_type is None

    def test_salary_from_source_field(self, classifier: Classifier) -> None:
        result = classify(classifier, salary_text="1.500 - 2.000 EUR neto")
        assert result.salary is not None
        assert result.salary.max == 2000.0

    def test_salary_from_description_needs_a_salary_word(self, classifier: Classifier) -> None:
        with_word = classify(classifier, description="Plata 2.000 EUR neto")
        without = classify(classifier, description="We have 2.000 EUR of cloud credit")
        assert with_word.salary is not None
        assert without.salary is None

    def test_tech_tags(self, classifier: Classifier) -> None:
        result = classify(
            classifier,
            title="Full Stack Developer (Java, React)",
            tags=["TypeScript"],
            description="SQL, Docker",
        )
        assert result.tags == ["java", "typescript", "sql", "react", "docker"]

    def test_java_tag_is_not_set_by_javascript(self, classifier: Classifier) -> None:
        assert "java" not in classify(classifier, title="JavaScript Developer").tags

    def test_public_sector_from_employer_name(self, classifier: Classifier) -> None:
        assert classify(classifier, employer="Ministarstvo finansija").sector is Sector.PUBLIC
        assert classify(classifier, employer="Acme d.o.o.").sector is Sector.PRIVATE

    def test_programme_source_is_always_core(self, classifier: Classifier) -> None:
        result = classify(
            classifier,
            title="Moja prva plata",
            location_text="",
            programme_source=True,
            employer="",
            source_id="mpp",
        )
        assert result.tier is Tier.CORE
        assert result.opportunity_type is OpportunityType.PROGRAMME


class TestTierTable:
    @pytest.mark.parametrize(
        ("kwargs", "expected"),
        [
            ({"level": Level.SENIOR}, Tier.LIST_ONLY),
            ({"years": 4.0}, Tier.LIST_ONLY),
            ({"places": ["unknown"]}, Tier.LIST_ONLY),
            ({"score": 2.0}, Tier.POSSIBLE),
            ({"category": None}, Tier.POSSIBLE),
            ({}, Tier.CORE),
            ({"years": 1.0}, Tier.CORE),
            ({"level": Level.INTERN}, Tier.CORE),
            ({"years": 1.5}, Tier.STRETCH),
            ({"years": 3.0}, Tier.STRETCH),
            ({"level": Level.MEDIOR}, Tier.STRETCH),
            ({"category": Category.ADJACENT}, Tier.ADJACENT),
            ({"category": Category.ADJACENT, "years": 2.0}, Tier.STRETCH),
            ({"programme_source": True, "level": Level.SENIOR}, Tier.CORE),
        ],
    )
    def test_first_matching_rule_wins(
        self, config: AppConfig, kwargs: dict[str, object], expected: Tier
    ) -> None:
        arguments: dict[str, object] = {
            "programme_source": False,
            "level": Level.UNKNOWN,
            "years": None,
            "places": ["novi-sad"],
            "score": 3.0,
            "min_score": 3.0,
            "category": Category.DEV,
        }
        arguments.update(kwargs)
        assert decide_tier(config.filters.tiers, **arguments) is expected  # type: ignore[arg-type]


class TestM2ProgrammesAndPaidCourses:
    """§6.4 as the M2 sources use it: programme and internship detection, paid courses."""

    @pytest.mark.parametrize(
        "title",
        [
            "Symphony Future Experts program za mlade programere",
            "Comtrade EDIT akademija za programere",
            "Java Bootcamp for graduates",
            "Program obuke za QA inženjere",
            "Graduate program - Software Engineer",
            "Академија за програмере",
            "Stručna praksa za mlade programere",
            "Garancija za mlade: program za QA tester",
        ],
    )
    def test_programme_titles(self, classifier: Classifier, title: str) -> None:
        assert classify(classifier, title=title).opportunity_type is OpportunityType.PROGRAMME

    @pytest.mark.parametrize(
        "title",
        [
            "Java Internship",
            "Praksa za studente - QA",
            "Praktikant, web developer",
            "Trainee Developer",
        ],
    )
    def test_internship_titles(self, classifier: Classifier, title: str) -> None:
        assert classify(classifier, title=title).opportunity_type is OpportunityType.INTERNSHIP

    def test_programme_sources_become_core_programme_items(self, classifier: Classifier) -> None:
        for title in (
            "Moja prva plata: employers' positions are open",
            "Page changed: Moja prva plata programme",
            "ЈАВНИ ПОЗИВ ЗА РЕАЛИЗАЦИЈУ МЕРЕ СТРУЧНЕ ПРАКСЕ У 2026. ГОДИНИ",
        ):
            result = classify(
                classifier, title=title, programme_source=True, location_text="", employer="NSZ"
            )
            assert result.drop is None
            assert result.tier is Tier.CORE and result.places == ["unknown"]

    def test_a_programme_term_keeps_a_city_javni_poziv(self, classifier: Classifier) -> None:
        kept = classify(
            classifier,
            title="Javni poziv za stručnu praksu mladih programera",
            city_page=True,
            sector=Sector.PUBLIC,
            location_text="Novi Sad",
        )
        grant = classify(
            classifier,
            title="Javni poziv za sufinansiranje razvoja softvera",
            city_page=True,
            sector=Sector.PUBLIC,
            location_text="Novi Sad",
        )
        assert kept.drop is None and grant.drop is DropReason.NEGATIVE_TITLE

    @pytest.mark.parametrize(
        "text",
        [
            "Kurs programiranja. Kotizacija 250 EUR.",
            "Курс Јава програмирања, школарина 30.000 динара",
            "Akademija: cena kursa je 400 evra, upis polaznika do 15. januara",
        ],
    )
    def test_paid_courses_are_dropped(self, classifier: Classifier, text: str) -> None:
        result = classify(classifier, title="Java akademija", description=text)
        assert result.drop is DropReason.PAID_COURSE

    def test_free_training_is_kept(self, classifier: Classifier) -> None:
        free = classify(
            classifier,
            title="Java akademija za programere",
            description="Obuka je besplatna, bez kotizacije. Upis polaznika traje do 15. januara.",
        )
        assert free.drop is None and free.opportunity_type is OpportunityType.PROGRAMME

    def test_school_informatics_teacher_from_the_poslovi_pdf_is_core(
        self, classifier: Classifier
    ) -> None:
        result = classify(
            classifier,
            source="nsz_poslovi_pdf",
            title="Наставник математике и рачунарства и информатике на одређено време",
            employer="ОШ „Јован Цвијић“",
            location_text="15000 Шабац",
            sector=Sector.PUBLIC,
        )
        assert result.drop is None and result.places == ["sabac"]
        assert result.category is Category.TEACHING
        assert result.tier is Tier.CORE
        assert result.employment_type is EmploymentType.FIXED_TERM

    def test_the_serbian_particle_bi_is_not_business_intelligence(
        self, classifier: Classifier
    ) -> None:
        """Found by the M2 golden set: "da bi" ("so that") once matched the old ``=bi`` term."""
        grant = classify(
            classifier,
            title="Javni konkurs za dodelu sredstava, pod nazivom „Da bi deca srećna rastu“",
            sector=Sector.PUBLIC,
            city_page=True,
        )
        assert grant.category is not Category.ADJACENT
        analyst = classify(classifier, title="BI Analyst")
        assert analyst.category is Category.ADJACENT
        assert (
            classify(classifier, title="Power BI izveštaji - junior").category is Category.ADJACENT
        )
