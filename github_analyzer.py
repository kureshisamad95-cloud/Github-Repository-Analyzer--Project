"""GitHub REST API client and repository analysis helpers."""

import logging
import re
from datetime import datetime, timezone
from urllib.parse import urlsplit

import requests

from config import API_BASE_URL, API_TIMEOUT, GITHUB_TOKEN

logger = logging.getLogger(__name__)

OWNER_PATTERN = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$")
REPOSITORY_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$")


class RepositoryInputError(ValueError):
    """Raised when a repository name or URL is not accepted."""


class GitHubAPIError(Exception):
    """An API failure with a safe message suitable for displaying to a user."""

    def __init__(self, user_message, status_code=502, reset_at=None):
        super().__init__(user_message)
        self.user_message = user_message
        self.status_code = status_code
        self.reset_at = reset_at


def parse_repository_input(value):
    """Return a validated (owner, repository) pair."""
    if not isinstance(value, str) or not value.strip():
        raise RepositoryInputError("Enter a GitHub repository URL or owner/repository.")

    value = value.strip()
    if "://" in value:
        try:
            parsed = urlsplit(value)
            port = parsed.port
        except ValueError as error:
            raise RepositoryInputError("Enter a valid GitHub repository URL.") from error
        if (
            parsed.scheme.lower() != "https"
            or parsed.hostname is None
            or parsed.hostname.lower() not in ("github.com", "www.github.com")
            or parsed.username is not None
            or parsed.password is not None
            or port not in (None, 443)
            or parsed.query
            or parsed.fragment
        ):
            raise RepositoryInputError("Use a public repository URL from https://github.com.")
        path = parsed.path.strip("/")
        segments = path.split("/") if path else []
        if len(segments) != 2:
            raise RepositoryInputError("The GitHub URL must contain both an owner and repository name.")
        owner, repository = segments
    else:
        if "/" not in value or value.count("/") != 1:
            raise RepositoryInputError("Enter the repository as owner/repository.")
        owner, repository = value.split("/", 1)

    if repository.lower().endswith(".git"):
        repository = repository[:-4]
    if (
        not OWNER_PATTERN.fullmatch(owner)
        or not REPOSITORY_PATTERN.fullmatch(repository)
        or repository in (".", "..")
        or repository.endswith(".")
    ):
        raise RepositoryInputError("The owner or repository name contains invalid characters.")
    return owner, repository


def calculate_language_distribution(language_bytes):
    """Convert GitHub's language byte counts into percentage rows."""
    if not isinstance(language_bytes, dict):
        raise GitHubAPIError("GitHub returned invalid language data.")
    cleaned = {}
    for language, byte_count in language_bytes.items():
        if (
            not isinstance(language, str)
            or not isinstance(byte_count, int)
            or isinstance(byte_count, bool)
        ):
            raise GitHubAPIError("GitHub returned invalid language data.")
        if byte_count < 0:
            raise GitHubAPIError("GitHub returned invalid language data.")
        cleaned[language] = byte_count

    total = sum(cleaned.values())
    return [
        {
            "name": language,
            "bytes": count,
            "percentage": round((count / total) * 100, 1) if total else 0,
        }
        for language, count in sorted(cleaned.items(), key=lambda item: item[1], reverse=True)
    ]


class GitHubAnalyzer:
    """Fetch repository details from GitHub's official REST API."""

    def __init__(self, token=None, timeout=API_TIMEOUT, session=None):
        self.token = token if token is not None else GITHUB_TOKEN
        self.timeout = timeout
        self.session = session or requests
        self.headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "GitHub-Repository-Analyzer",
        }
        if self.token:
            self.headers["Authorization"] = "Bearer {}".format(self.token)

    @staticmethod
    def parse_repository_input(value):
        return parse_repository_input(value)

    def _get_json(self, endpoint, optional=False):
        try:
            response = self.session.get(
                "{}/{}".format(API_BASE_URL.rstrip("/"), endpoint.lstrip("/")),
                headers=self.headers,
                timeout=self.timeout,
            )
        except requests.RequestException as error:
            logger.warning("GitHub request failed: %s", error.__class__.__name__)
            if optional:
                return None
            raise GitHubAPIError(
                "Could not connect to GitHub. Check your internet connection and try again.",
                status_code=503,
            ) from error

        if response.status_code in (403, 429):
            reset_at = response.headers.get("X-RateLimit-Reset")
            remaining = response.headers.get("X-RateLimit-Remaining")
            if response.status_code == 429 or remaining == "0":
                reset_text = ""
                if reset_at and reset_at.isdigit():
                    try:
                        reset_time = datetime.fromtimestamp(int(reset_at), tz=timezone.utc)
                    except (OverflowError, OSError, ValueError):
                        pass
                    else:
                        reset_text = " Try again after {} UTC.".format(
                            reset_time.strftime("%Y-%m-%d %H:%M:%S")
                        )
                error = GitHubAPIError(
                    "GitHub API rate limit exceeded.{}".format(reset_text),
                    status_code=429,
                    reset_at=reset_at,
                )
            else:
                error = GitHubAPIError(
                    "GitHub denied this API request. Try again later.",
                    status_code=403,
                )
            raise error
        if response.status_code == 404:
            if optional:
                return None
            raise GitHubAPIError(
                "Repository not found. Check the owner and repository name, and ensure it is public.",
                status_code=404,
            )
        if response.status_code >= 500:
            if optional:
                return None
            raise GitHubAPIError(
                "GitHub is temporarily unavailable. Please try again later.",
                status_code=502,
            )
        if not 200 <= response.status_code < 300:
            if optional:
                return None
            raise GitHubAPIError(
                "GitHub could not complete the request (HTTP {}).".format(response.status_code),
                status_code=502,
            )
        if response.status_code == 204:
            return None
        try:
            payload = response.json()
        except (ValueError, requests.exceptions.JSONDecodeError) as error:
            if optional:
                return None
            raise GitHubAPIError("GitHub returned an invalid response. Please try again.", 502) from error
        if not isinstance(payload, (dict, list)):
            if optional:
                return None
            raise GitHubAPIError("GitHub returned an invalid response. Please try again.", 502)
        return payload

    def analyze(self, repository_input):
        owner, repository = parse_repository_input(repository_input)
        base = "repos/{}/{}".format(owner, repository)
        details = self._get_json(base)
        if not isinstance(details, dict):
            raise GitHubAPIError("GitHub returned incomplete repository data.")

        try:
            languages_raw = self._get_json(base + "/languages", optional=True)
            language_warning = None
        except GitHubAPIError as error:
            languages_raw = None
            language_warning = error.user_message
        if languages_raw is None:
            languages_raw = {}
            if language_warning is None:
                language_warning = "Language data is currently unavailable."
        languages = calculate_language_distribution(languages_raw)

        try:
            contributors_raw = self._get_json(
                base + "/contributors?per_page=100&page=1",
                optional=True,
            )
            contributor_warning = None
        except GitHubAPIError as error:
            contributors_raw = None
            contributor_warning = error.user_message
        if contributors_raw is None:
            contributors_raw = []
            if contributor_warning is None:
                contributor_warning = "Contributor data is currently unavailable."
        elif not isinstance(contributors_raw, list):
            contributors_raw = []
            contributor_warning = "GitHub returned invalid contributor data."
        else:
            contributor_warning = None

        owner_data = details.get("owner") or {}
        if not isinstance(owner_data, dict):
            owner_data = {}
        license_data = details.get("license") or {}
        if not isinstance(license_data, dict):
            license_data = {}

        def safe_count(value):
            return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else 0

        def safe_text(value, fallback):
            return value if isinstance(value, str) and value else fallback

        contributors = []
        for item in contributors_raw:
            if not isinstance(item, dict):
                continue
            login = item.get("login")
            if not isinstance(login, str):
                continue
            avatar_url = item.get("avatar_url")
            profile_url = item.get("html_url")
            contributors.append(
                {
                    "login": login,
                    "avatar_url": avatar_url if isinstance(avatar_url, str) else "",
                    "html_url": profile_url if isinstance(profile_url, str) else "https://github.com/{}".format(login),
                    "contributions": safe_count(item.get("contributions")),
                }
            )

        warnings = [warning for warning in (language_warning, contributor_warning) if warning]
        return {
            "full_name": safe_text(details.get("full_name"), "{}/{}".format(owner, repository)),
            "name": safe_text(details.get("name"), repository),
            "owner": safe_text(owner_data.get("login"), owner),
            "owner_url": safe_text(owner_data.get("html_url"), "https://github.com/{}".format(owner)),
            "description": details.get("description") if isinstance(details.get("description"), str) else None,
            "html_url": safe_text(details.get("html_url"), "https://github.com/{}/{}".format(owner, repository)),
            "stars": safe_count(details.get("stargazers_count")),
            "forks": safe_count(details.get("forks_count")),
            "open_issues": safe_count(details.get("open_issues_count")),
            "watchers": safe_count(details.get("subscribers_count"))
            if details.get("subscribers_count") is not None
            else safe_count(details.get("watchers_count")),
            "default_branch": safe_text(details.get("default_branch"), "Not available"),
            "created_at": safe_text(details.get("created_at"), "Not available"),
            "updated_at": safe_text(details.get("updated_at"), "Not available"),
            "license": safe_text(
                license_data.get("spdx_id"),
                safe_text(license_data.get("name"), "Not specified"),
            ),
            "languages": languages,
            "contributors": contributors,
            "contributors_note": (
                "This view requests the first 100 contributors. GitHub may paginate or omit "
                "some contributors, so this list may be incomplete."
            ),
            "warnings": warnings,
            "collected_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        }
