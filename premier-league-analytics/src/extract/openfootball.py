"""Download, validate and preserve Premier League OpenFootball snapshots."""

import json
import logging
import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from tempfile import NamedTemporaryFile

import requests
from requests.adapters import HTTPAdapter
from urllib3.util import Retry

BASE_URL = "https://raw.githubusercontent.com/openfootball/football.json"
DEFAULT_REVISION = "254520874b77d916d77ce64888e7889963b4efc6"
DEFAULT_SEASONS = ("2023-24", "2024-25", "2025-26", "2026-27")
LOGGER = logging.getLogger(__name__)


class ExtractionError(Exception):
    """A source document could not be retrieved or validated."""


@dataclass(frozen=True)
class Coverage:
    fixtures: int
    teams: int
    scored_fixtures: int
    latest_scored_date: date | None


def create_session() -> requests.Session:
    session = requests.Session()
    retries = Retry(
        total=3,
        allowed_methods={"GET"},
        status_forcelist={429, 500, 502, 503, 504},
        backoff_factor=0.5,
        backoff_max=5,
        retry_after_max=60,
        raise_on_status=False,
    )
    session.mount(f"{BASE_URL}/", HTTPAdapter(max_retries=retries))
    session.headers["User-Agent"] = "PremierLeagueAnalytics/1.0"
    return session


def season_matches(body: bytes, season: str) -> list:
    try:
        payload = json.loads(body)
    except (ValueError, UnicodeError) as exc:
        raise ExtractionError(f"{season}: invalid JSON") from exc

    expected_name = f"English Premier League {season.replace('-', '/')}"
    if not isinstance(payload, dict) or payload.get("name") != expected_name:
        raise ExtractionError(f"{season}: expected league name {expected_name!r}")

    matches = payload.get("matches")
    if not isinstance(matches, list) or not matches:
        raise ExtractionError(f"{season}: expected a non-empty matches list")
    return matches


def full_time_score(score: object, label: str) -> tuple[int, int] | None:
    full_time = score.get("ft") if isinstance(score, dict) else score
    if full_time is None:
        return None
    if (
        not isinstance(full_time, list)
        or len(full_time) != 2
        or any(type(goals) is not int or goals < 0 for goals in full_time)
    ):
        raise ExtractionError(f"{label} has an invalid full-time score")
    return full_time[0], full_time[1]


def parse_season_document(body: bytes, season: str) -> Coverage:
    matches = season_matches(body, season)
    teams = set()
    fixtures = set()
    score_dates = []
    for index, match in enumerate(matches, start=1):
        label = f"{season}: fixture {index}"
        if not isinstance(match, dict):
            raise ExtractionError(f"{label} is not an object")

        home, away = match.get("team1"), match.get("team2")
        if not all(isinstance(team, str) and team.strip() for team in (home, away)):
            raise ExtractionError(f"{label} has missing or invalid teams")
        pair = (home.strip(), away.strip())
        if pair[0] == pair[1] or pair in fixtures:
            raise ExtractionError(
                f"{label} has the same team twice or a duplicate pairing"
            )
        fixtures.add(pair)
        teams.update(pair)

        try:
            match_date = date.fromisoformat(match["date"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ExtractionError(f"{label} has a missing or invalid date") from exc

        if full_time_score(match.get("score"), label) is not None:
            score_dates.append(match_date)

    return Coverage(
        len(fixtures), len(teams), len(score_dates), max(score_dates, default=None)
    )


def snapshot_path(raw_dir: Path, season: str, revision: str) -> Path:
    if (
        not re.fullmatch(r"[0-9]{4}-[0-9]{2}", season)
        or int(season[-2:]) != (int(season[:4]) + 1) % 100
    ):
        raise ExtractionError(f"Invalid season {season!r}; expected YYYY-YY")
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ExtractionError("Use a full lowercase Git commit SHA for --revision")

    return raw_dir / "openfootball" / revision / season / "en.1.json"


def extract_season(
    session: requests.Session,
    raw_dir: Path,
    season: str,
    revision: str,
    *,
    refresh: bool = False,
) -> Coverage:
    destination = snapshot_path(raw_dir, season, revision)
    if not refresh and destination.is_file():
        coverage = parse_season_document(destination.read_bytes(), season)
        LOGGER.info("Used local snapshot for %s at %s", season, revision)
        return coverage

    url = f"{BASE_URL}/{revision}/{season}/en.1.json"
    try:
        response = session.get(url, timeout=(5, 30))
        response.raise_for_status()
    except requests.RequestException as exc:
        raise ExtractionError(f"{season}: OpenFootball request failed: {exc}") from exc
    if response.status_code != 200:
        raise ExtractionError(
            f"{season}: expected HTTP 200, received {response.status_code}"
        )

    coverage = parse_season_document(response.content, season)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=destination.parent, delete=False) as output:
        temporary_path = Path(output.name)
        try:
            output.write(response.content)
            output.close()
            temporary_path.replace(destination)
        finally:
            temporary_path.unlink(missing_ok=True)
    LOGGER.info("Saved OpenFootball snapshot for %s at %s", season, revision)
    return coverage


def extract_batch(
    raw_dir: Path, seasons: Iterable[str], revision: str, *, refresh: bool = False
) -> None:
    with create_session() as session:
        for season in dict.fromkeys(seasons):
            coverage = extract_season(
                session, raw_dir, season, revision, refresh=refresh
            )
            LOGGER.info(
                "%s: %d fixtures, %d teams, %d with a full-time score, latest scored date %s",
                season,
                coverage.fixtures,
                coverage.teams,
                coverage.scored_fixtures,
                coverage.latest_scored_date,
            )
