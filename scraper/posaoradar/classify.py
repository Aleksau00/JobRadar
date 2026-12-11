"""Classification (prd.md §6): drop rules, place, category, level, type, score and tier.

``Classifier`` compiles all config terms once. ``classify`` is a pure function of one
``RawJob``: no network, no clock (the caller passes ``today``).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date

from posaoradar.config import FilterConfig, SourceHint, Tiers
from posaoradar.models import (
    UNKNOWN_PLACE,
    Category,
    DropReason,
    EmploymentType,
    Level,
    OpportunityType,
    RawJob,
    Salary,
    Sector,
    Tier,
    WorkMode,
)
from posaoradar.normalize import (
    Term,
    compile_terms,
    matching_terms,
    normalize_text,
    parse_required_years,
    parse_salary,
)

_POSTAL_CODE = re.compile(r"(?<!\d)\d{5}(?!\d)")
_SALARY_WORDS = re.compile(r"\bplat[aeu]\b|zarad|salary|\bneto\b|\bbruto\b|primanja")
_INTERNAL_HEAD_CHARS = 400
_LEVEL_ORDER = (Level.INTERN, Level.JUNIOR, Level.MEDIOR, Level.SENIOR)


@dataclass
class Classification:
    """Everything the pipeline learns about one listing."""

    drop: DropReason | None
    sector: Sector
    places: list[str] = field(default_factory=list)
    category: Category | None = None
    level: Level = Level.UNKNOWN
    required_years: float | None = None
    opportunity_type: OpportunityType = OpportunityType.JOB
    employment_type: EmploymentType | None = None
    work_mode: WorkMode = WorkMode.UNKNOWN
    salary: Salary | None = None
    tags: list[str] = field(default_factory=list)
    score: float = 0.0
    tier: Tier | None = None
    reasons: list[str] = field(default_factory=list)


@dataclass
class _PlaceRule:
    slug: str
    names: list[Term]
    areas: list[Term]
    postal_codes: frozenset[str]


@dataclass
class _CategoryRule:
    category: Category
    terms: list[Term]
    exclude: list[Term]


def decide_tier(
    tiers: Tiers,
    *,
    programme_source: bool,
    level: Level,
    years: float | None,
    places: list[str],
    score: float,
    min_score: float,
    category: Category | None,
) -> Tier:
    """The §6.6 table: the first rule that matches sets the tier. Unstated years count as 0."""
    if programme_source:
        return Tier.CORE
    effective_years = years if years is not None else 0.0
    rule = tiers.list_only
    if (
        level in rule.levels
        or effective_years > rule.over_years
        or (rule.unknown_place and places == [UNKNOWN_PLACE])
    ):
        return Tier.LIST_ONLY
    if score < min_score or category is None:
        return Tier.POSSIBLE
    core = tiers.core
    if category in core.categories and level in core.levels and effective_years <= core.max_years:
        return Tier.CORE
    adjacent = tiers.adjacent
    if (
        category in adjacent.categories
        and level in adjacent.levels
        and effective_years <= adjacent.max_years
    ):
        return Tier.ADJACENT
    return Tier.STRETCH


class Classifier:
    def __init__(self, cfg: FilterConfig) -> None:
        self._cfg = cfg
        self._places = [
            _PlaceRule(
                slug=slug,
                names=compile_terms(place.names),
                areas=compile_terms(place.areas),
                postal_codes=frozenset(place.postal_codes),
            )
            for slug, place in cfg.places.items()
        ]
        self._generic_locations = compile_terms(cfg.generic_locations)
        self._remote_terms = compile_terms(cfg.remote_terms)
        self._foreign_terms = compile_terms(cfg.foreign_terms)
        self._categories = [
            _CategoryRule(cat, compile_terms(rule.title), compile_terms(rule.exclude))
            for cat, rule in cfg.categories.items()
        ]
        self._programme_terms = compile_terms(cfg.opportunity_types[OpportunityType.PROGRAMME])
        self._internship_terms = compile_terms(cfg.opportunity_types[OpportunityType.INTERNSHIP])
        self._paid_terms = compile_terms(cfg.paid_courses.terms)
        self._paid_unless = compile_terms(cfg.paid_courses.unless)
        self._internal_terms = compile_terms(cfg.internal_contest.terms)
        self._internal_unless = compile_terms(cfg.internal_contest.unless)
        self._negative_any = compile_terms(cfg.negative.any)
        self._negative_always = compile_terms(cfg.negative.always)
        self._negative_public = compile_terms(cfg.negative.public_sector)
        self._negative_city = compile_terms(cfg.negative.city_pages)
        levels = cfg.levels
        self._levels: dict[Level, list[Term]] = {
            Level.INTERN: compile_terms(levels.intern),
            Level.JUNIOR: compile_terms(levels.junior),
            Level.MEDIOR: compile_terms(levels.medior),
            Level.SENIOR: compile_terms(levels.senior),
        }
        # Longest rank first, so "samostalni savetnik" wins over "savetnik".
        self._ranks: list[tuple[Term, Level]] = sorted(
            ((compile_terms([name])[0], lvl) for name, lvl in levels.public_ranks.items()),
            key=lambda pair: len(pair[0].label),
            reverse=True,
        )
        self._hints: dict[str, SourceHint] = {
            normalize_text(key): hint for key, hint in cfg.source_hints.items()
        }
        self._employment = [(kind, compile_terms(t)) for kind, t in cfg.employment_types.items()]
        self._tags = [(label, compile_terms(t)) for label, t in cfg.tech_tags.items()]
        self._public_employer = compile_terms(cfg.public_employer_terms)

    # --- public API ---------------------------------------------------------------------

    def classify(self, raw: RawJob, today: date) -> Classification:
        title_n = normalize_text(raw.title)
        desc_n = normalize_text(raw.description)
        employer_n = normalize_text(raw.employer)
        sector = raw.sector or (
            Sector.PUBLIC if matching_terms(employer_n, self._public_employer) else Sector.PRIVATE
        )
        result = Classification(drop=None, sector=sector)

        drop = self._drop_before_places(raw, title_n, desc_n, sector)
        if drop is not None:
            result.drop = drop
            return result

        places, place_drop = self._resolve_places(raw, title_n, desc_n)
        result.places = places
        if place_drop is not None:
            result.drop = place_drop
            return result
        result.reasons.extend(f"place:{p}" for p in places)

        category, score, hints = self._score(raw, title_n, desc_n, employer_n, result.reasons)
        result.category, result.score = category, round(score, 2)
        if not raw.programme_source and score < self._cfg.scoring.possible_score:
            result.drop = DropReason.NO_IT_SIGNAL
            return result

        result.level = self._level(raw, title_n, sector, hints, result.reasons)
        result.required_years = parse_required_years(f"{raw.title}. {raw.description}")
        if result.required_years is not None:
            result.reasons.append(f"years:{result.required_years:g}")
        result.opportunity_type = self._opportunity(raw, title_n, hints)
        result.employment_type = self._employment_type(raw, title_n, desc_n)
        result.work_mode = self._work_mode(raw)
        result.salary = self._salary(raw, desc_n)
        result.tags = self._tech_tags(raw, title_n, desc_n)
        result.tier = decide_tier(
            self._cfg.tiers,
            programme_source=raw.programme_source,
            level=result.level,
            years=result.required_years,
            places=places,
            score=score,
            min_score=self._cfg.scoring.min_score,
            category=category,
        )
        return result

    # --- drop rules ---------------------------------------------------------------------

    def _drop_before_places(  # noqa: PLR0911
        self, raw: RawJob, title_n: str, desc_n: str, sector: Sector
    ) -> DropReason | None:
        head = f"{title_n} {desc_n[:_INTERNAL_HEAD_CHARS]}"
        if matching_terms(head, self._internal_terms) and not matching_terms(
            head, self._internal_unless
        ):
            return DropReason.INTERNAL_CONTEST

        full = f"{title_n} {desc_n}"
        if matching_terms(full, self._paid_terms) and not matching_terms(full, self._paid_unless):
            return DropReason.PAID_COURSE

        if raw.programme_source:
            return None
        if matching_terms(title_n, self._negative_always):
            return DropReason.NEGATIVE_TITLE
        if matching_terms(title_n, self._negative_any) and not self._title_has_core_term(title_n):
            return DropReason.NEGATIVE_TITLE
        if sector is Sector.PUBLIC and matching_terms(title_n, self._negative_public):
            return DropReason.NEGATIVE_TITLE
        if (
            raw.city_page
            and matching_terms(title_n, self._negative_city)
            and not matching_terms(title_n, self._programme_terms)
        ):
            return DropReason.NEGATIVE_TITLE
        return None

    def _title_has_core_term(self, title_n: str) -> bool:
        """A dev, QA or ops term in the title keeps a job that has a soft negative word."""
        wanted = (Category.DEV, Category.QA, Category.OPS)
        return any(
            matching_terms(title_n, rule.terms)
            for rule in self._categories
            if rule.category in wanted
        )

    # --- places (§6.2) ------------------------------------------------------------------

    def _match_places(self, text_n: str, *, include_areas: bool) -> list[str]:
        found: list[str] = []
        codes = set(_POSTAL_CODE.findall(text_n))
        for rule in self._places:
            hit = matching_terms(text_n, rule.names) or bool(codes & rule.postal_codes)
            if include_areas and not hit:
                hit = bool(matching_terms(text_n, rule.areas))
            if hit:
                found.append(rule.slug)
        return found

    def _resolve_places(
        self, raw: RawJob, title_n: str, desc_n: str
    ) -> tuple[list[str], DropReason | None]:
        location_n = normalize_text(raw.location_text)
        is_remote = raw.work_mode_hint is WorkMode.REMOTE or bool(
            matching_terms(location_n, self._remote_terms)
        )
        structured = self._match_places(location_n, include_areas=True) if location_n else []
        if structured:
            return structured, None
        meaningful = bool(location_n) and not self._is_generic_location(location_n)
        if meaningful and not raw.programme_source:
            # The ad names a place and none of ours is in it: elsewhere (or foreign remote work).
            foreign = bool(matching_terms(location_n, self._foreign_terms))
            return [], DropReason.REMOTE_ONLY if (is_remote or foreign) else DropReason.ELSEWHERE
        # No usable structured location: look for one of our places in the title and text.
        free_text = self._match_places(f"{title_n} {desc_n}", include_areas=False)
        if free_text:
            return free_text, None
        if is_remote and not raw.programme_source:
            return [], DropReason.REMOTE_ONLY
        return [UNKNOWN_PLACE], None

    def _is_generic_location(self, location_n: str) -> bool:
        remaining = location_n
        for term in self._generic_locations:
            remaining = term.pattern.sub(" ", remaining)
        return not remaining.strip()

    # --- category and score (§6.3) ------------------------------------------------------

    def _matching_hints(self, raw: RawJob) -> list[SourceHint]:
        return [
            hint
            for label in raw.source_categories
            if (hint := self._hints.get(normalize_text(label))) is not None
        ]

    def _score(
        self,
        raw: RawJob,
        title_n: str,
        desc_n: str,
        employer_n: str,
        reasons: list[str],
    ) -> tuple[Category | None, float, list[SourceHint]]:
        scoring = self._cfg.scoring
        hints = self._matching_hints(raw)
        best: tuple[float, Category | None] = (0.0, None)
        best_reasons: list[str] = []
        for rule in self._categories:
            if rule.exclude and (
                matching_terms(title_n, rule.exclude) or matching_terms(employer_n, rule.exclude)
            ):
                continue
            title_hits = matching_terms(title_n, rule.terms)
            desc_hits = [h for h in matching_terms(desc_n, rule.terms) if h not in title_hits]
            score = scoring.title_weight * min(len(title_hits), scoring.title_hit_cap)
            score += scoring.description_weight * min(len(desc_hits), scoring.description_hit_cap)
            hint_score = sum(h.weight for h in hints if h.category is rule.category)
            score += hint_score
            if score > best[0]:
                best = (score, rule.category)
                best_reasons = [f"title:{t}" for t in title_hits]
                best_reasons += [f"desc:{t}" for t in desc_hits]
        reasons.extend(best_reasons)
        reasons.extend(
            f"category:{label}"
            for label in raw.source_categories
            if normalize_text(label) in self._hints
        )
        general = sum(h.weight for h in hints if h.category is None)
        return best[1], best[0] + general, hints

    # --- level, type, mode, salary, tags ------------------------------------------------

    def _level(
        self,
        raw: RawJob,
        title_n: str,
        sector: Sector,
        hints: list[SourceHint],
        reasons: list[str],
    ) -> Level:
        text = f"{title_n} {normalize_text(raw.seniority_hint)}"
        for level in _LEVEL_ORDER:
            hits = matching_terms(text, self._levels[level])
            if hits:
                reasons.append(f"level:{hits[0]}")
                return level
        if sector is Sector.PUBLIC:
            for term, rank_level in self._ranks:
                if term.found_in(title_n):
                    reasons.append(f"rank:{term.label}")
                    return rank_level
        for hint in hints:
            if hint.level is not None:
                return hint.level
        return Level.UNKNOWN

    def _opportunity(self, raw: RawJob, title_n: str, hints: list[SourceHint]) -> OpportunityType:
        if raw.programme_source or matching_terms(title_n, self._programme_terms):
            return OpportunityType.PROGRAMME
        if matching_terms(title_n, self._internship_terms) or any(
            h.opportunity is OpportunityType.INTERNSHIP for h in hints
        ):
            return OpportunityType.INTERNSHIP
        return OpportunityType.JOB

    def _employment_type(self, raw: RawJob, title_n: str, desc_n: str) -> EmploymentType | None:
        text = f"{normalize_text(raw.employment_hint)} {title_n} {desc_n}"
        for kind, terms in self._employment:
            if matching_terms(text, terms):
                return kind
        return None

    @staticmethod
    def _work_mode(raw: RawJob) -> WorkMode:
        if raw.work_mode_hint is WorkMode.REMOTE:
            # Remote work in one of our places is kept (recall first) but shown as unknown.
            return WorkMode.UNKNOWN
        return raw.work_mode_hint

    @staticmethod
    def _salary(raw: RawJob, desc_n: str) -> Salary | None:
        salary = parse_salary(raw.salary_text)
        if salary is None and _SALARY_WORDS.search(desc_n):
            salary = parse_salary(raw.description)
        return salary

    def _tech_tags(self, raw: RawJob, title_n: str, desc_n: str) -> list[str]:
        text = " ".join([title_n, normalize_text(" ".join(raw.tags)), desc_n])
        return [label for label, terms in self._tags if matching_terms(text, terms)]
