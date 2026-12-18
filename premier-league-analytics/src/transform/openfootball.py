"""Normalize OpenFootball fixtures and build analytical records."""

import logging
from dataclasses import dataclass
from datetime import date, time, timedelta
from unicodedata import normalize
from uuid import NAMESPACE_URL, uuid5

from src.extract.openfootball import ExtractionError, full_time_score, season_matches

LOGGER = logging.getLogger(__name__)
IDENTITY_NAMESPACE = uuid5(
    NAMESPACE_URL, "https://github.com/openfootball/football.json/en.1"
)
MONTH_NAMES = (
    "January February March April May June July August September October November December"
).split()
WEEKDAY_NAMES = "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split()


class QualityError(ValueError):
    """Input failed a transformation quality check."""


@dataclass(frozen=True)
class Team:
    team_id: str
    team_name: str


@dataclass(frozen=True)
class Fixture:
    match_id: str
    season_id: str
    date_id: int
    match_date: date
    kickoff_time: time | None
    matchday: str | None
    home_team_id: str
    away_team_id: str
    home_goals: int | None
    away_goals: int | None
    result_status: str


@dataclass(frozen=True)
class TeamMatch:
    match_id: str
    team_id: str
    opponent_team_id: str
    date_id: int
    season_id: str
    is_home: bool
    goals_for: int
    goals_against: int
    goal_difference: int
    result: str
    points: int


@dataclass(frozen=True)
class Season:
    season_id: str
    season_name: str
    start_date: date
    end_date: date


@dataclass(frozen=True)
class CalendarDate:
    date_id: int
    full_date: date
    day: int
    month: int
    month_name: str
    quarter: int
    year: int
    day_of_week: int
    day_name: str


@dataclass
class SeasonData:
    season: Season
    teams: dict[str, Team]
    fixtures: list[Fixture]
    team_matches: list[TeamMatch]
    coverage: dict


def club(raw_name: object) -> Team:
    if not isinstance(raw_name, str) or not raw_name.strip():
        raise QualityError("missing or invalid club name")
    display_name = " ".join(normalize("NFKC", raw_name).split())
    identity = uuid5(IDENTITY_NAMESPACE, f"team/{display_name.casefold()}")
    return Team(str(identity), display_name)


def date_key(value: date) -> int:
    return value.year * 10_000 + value.month * 100 + value.day


def calendar(start: date, end: date) -> list[CalendarDate]:
    rows = []
    for offset in range((end - start).days + 1):
        day = start + timedelta(days=offset)
        rows.append(
            CalendarDate(
                date_key(day),
                day,
                day.day,
                day.month,
                MONTH_NAMES[day.month - 1],
                (day.month - 1) // 3 + 1,
                day.year,
                day.isoweekday(),
                WEEKDAY_NAMES[day.weekday()],
            )
        )
    return rows


def _fixture(row: dict, season: str) -> tuple[Fixture, Team, Team]:
    if not isinstance(row, dict):
        raise QualityError("fixture must be an object")
    home = club(row.get("team1"))
    away = club(row.get("team2"))
    if home.team_id == away.team_id:
        raise QualityError("home and away clubs are identical")
    match_id = uuid5(
        IDENTITY_NAMESPACE, f"match/{season}/{home.team_id}/{away.team_id}"
    )
    match_date = date.fromisoformat(row["date"])
    if match_date.year not in (int(season[:4]), int(season[:4]) + 1):
        raise QualityError("fixture date is outside the season years")

    kickoff = None if row.get("time") in (None, "") else time.fromisoformat(row["time"])
    if kickoff is not None and kickoff.tzinfo is not None:
        raise QualityError("unexpected time zone offset on a source kickoff")
    matchday = row.get("round")
    if matchday is not None and not isinstance(matchday, str):
        raise QualityError("matchday must be text")
    matchday = (matchday or "").strip() or None
    score = full_time_score(row.get("score"), "fixture")
    home_goals, away_goals = score if score is not None else (None, None)
    fixture = Fixture(
        str(match_id),
        season,
        date_key(match_date),
        match_date,
        kickoff,
        matchday,
        home.team_id,
        away.team_id,
        home_goals,
        away_goals,
        "scored" if score is not None else "score_unavailable",
    )
    return fixture, home, away


def _appearance(
    fixture: Fixture,
    team: str,
    opponent: str,
    is_home: bool,
    scored: int,
    conceded: int,
) -> TeamMatch:
    difference = scored - conceded
    result, points = (
        ("W", 3) if difference > 0 else ("L", 0) if difference < 0 else ("D", 1)
    )
    return TeamMatch(
        fixture.match_id,
        team,
        opponent,
        fixture.date_id,
        fixture.season_id,
        is_home,
        scored,
        conceded,
        difference,
        result,
        points,
    )


def transform_season(body: bytes, season_id: str) -> SeasonData:
    source_rows = season_matches(body, season_id)
    teams = {}
    fixtures = {}
    duplicate_count = 0
    rejections = []
    for index, source_row in enumerate(source_rows, start=1):
        try:
            fixture, home, away = _fixture(source_row, season_id)
            previous = fixtures.get(fixture.match_id)
            if previous is not None and previous != fixture:
                raise QualityError(
                    "conflicting records for the same home and away pairing"
                )
        except (ExtractionError, KeyError, TypeError, ValueError) as exc:
            rejections.append(f"row {index}: {exc}")
            continue
        if previous is not None:
            duplicate_count += 1
            continue
        fixtures[fixture.match_id] = fixture
        for team in (home, away):
            prior = teams.get(team.team_id)
            teams[team.team_id] = (
                min(prior, team, key=lambda item: item.team_name) if prior else team
            )

    if rejections:
        LOGGER.error(
            "%s: received=%d valid_candidates=%d duplicates=%d rejected=%d",
            season_id,
            len(source_rows),
            len(fixtures),
            duplicate_count,
            len(rejections),
        )
        raise QualityError(f"{season_id}: " + "; ".join(rejections))

    ordered = sorted(fixtures.values(), key=lambda row: (row.match_date, row.match_id))
    team_matches = []
    scored_dates = []
    for fixture in ordered:
        home, away = fixture.home_goals, fixture.away_goals
        if home is None or away is None:
            continue
        team_matches.extend(
            (
                _appearance(
                    fixture,
                    fixture.home_team_id,
                    fixture.away_team_id,
                    True,
                    home,
                    away,
                ),
                _appearance(
                    fixture,
                    fixture.away_team_id,
                    fixture.home_team_id,
                    False,
                    away,
                    home,
                ),
            )
        )
        scored_dates.append(fixture.match_date)

    season = Season(
        season_id,
        season_id.replace("-", "/"),
        ordered[0].match_date,
        ordered[-1].match_date,
    )
    coverage = {
        "received": len(source_rows),
        "valid": len(ordered),
        "duplicates": duplicate_count,
        "rejected": 0,
        "teams": len(teams),
        "scored": len(scored_dates),
        "missing_full_time_score": len(ordered) - len(scored_dates),
        "missing_kickoff_time": sum(row.kickoff_time is None for row in ordered),
        "missing_matchday": sum(row.matchday is None for row in ordered),
        "latest_scored_date": max(scored_dates).isoformat() if scored_dates else None,
        "results_complete": len(scored_dates) == len(teams) * (len(teams) - 1),
    }
    LOGGER.info("%s: %s", season_id, coverage)
    return SeasonData(season, teams, ordered, team_matches, coverage)
