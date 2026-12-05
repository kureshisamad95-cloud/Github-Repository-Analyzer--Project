import requests
import pytest

from github_analyzer import (
    GitHubAnalyzer,
    GitHubAPIError,
    RepositoryInputError,
    calculate_language_distribution,
    parse_repository_input,
)


class FakeResponse:
    def __init__(self, status_code=200, payload=None, headers=None, json_error=False):
        self.status_code = status_code
        self.payload = payload
        self.headers = headers or {}
        self.json_error = json_error

    def json(self):
        if self.json_error:
            raise ValueError("not JSON")
        return self.payload


class FakeSession:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def get(self, url, headers, timeout):
        self.calls.append((url, headers, timeout))
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def repository_details():
    return {
        "name": "demo",
        "full_name": "sample/demo",
        "owner": {"login": "sample", "html_url": "https://github.com/sample"},
        "description": "A demo repository",
        "html_url": "https://github.com/sample/demo",
        "stargazers_count": 12,
        "forks_count": 3,
        "open_issues_count": 2,
        "watchers_count": 8,
        "subscribers_count": 5,
        "default_branch": "main",
        "created_at": "2024-01-01T00:00:00Z",
        "updated_at": "2024-02-01T00:00:00Z",
        "license": {"spdx_id": "MIT"},
    }


def success_session():
    return FakeSession(
        [
            FakeResponse(payload=repository_details()),
            FakeResponse(payload={"Python": 75, "HTML": 25}),
            FakeResponse(
                payload=[
                    {
                        "login": "contributor",
                        "avatar_url": "https://example.test/avatar.png",
                        "html_url": "https://github.com/contributor",
                        "contributions": 4,
                    }
                ]
            ),
        ]
    )


@pytest.mark.parametrize(
    "value, expected",
    [
        ("sample/demo", ("sample", "demo")),
        ("https://github.com/sample/demo", ("sample", "demo")),
        ("https://github.com/sample/demo.git", ("sample", "demo")),
        ("https://www.github.com/sample/demo/", ("sample", "demo")),
    ],
)
def test_valid_repository_inputs(value, expected):
    assert parse_repository_input(value) == expected


@pytest.mark.parametrize(
    "value",
    [
        "",
        "sample",
        "sample/demo/extra",
        "https://example.com/sample/demo",
        "http://github.com/sample/demo",
        "https://github.com/sample",
        "bad_owner/demo",
        "sample/../other",
        "https://github.com/sample/demo/tree/main",
        "https://github.com:invalid/sample/demo",
        "https://github.com/sample//demo",
    ],
)
def test_invalid_repository_inputs(value):
    with pytest.raises(RepositoryInputError):
        parse_repository_input(value)


def test_analyze_success_calls_official_endpoints_and_builds_result():
    session = success_session()
    result = GitHubAnalyzer(token="test-token", session=session).analyze("sample/demo")

    assert result["full_name"] == "sample/demo"
    assert result["stars"] == 12
    assert result["watchers"] == 5
    assert result["languages"][0] == {"name": "Python", "bytes": 75, "percentage": 75.0}
    assert result["contributors"][0]["login"] == "contributor"
    assert len(session.calls) == 3
    assert all(call[1]["Authorization"] == "Bearer test-token" for call in session.calls)
    assert all(call[2] == 10 for call in session.calls)
    assert session.calls[2][0].endswith("/contributors?per_page=100&page=1")


def test_repository_not_found_is_reported():
    analyzer = GitHubAnalyzer(session=FakeSession([FakeResponse(status_code=404)]))
    with pytest.raises(GitHubAPIError, match="Repository not found") as error:
        analyzer.analyze("sample/missing")
    assert error.value.status_code == 404


def test_rate_limit_includes_reset_time():
    reset = "1893456000"
    response = FakeResponse(
        status_code=403,
        headers={"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": reset},
    )
    analyzer = GitHubAnalyzer(session=FakeSession([response]))
    with pytest.raises(GitHubAPIError, match="rate limit exceeded") as error:
        analyzer.analyze("sample/demo")
    assert error.value.status_code == 429
    assert error.value.reset_at == reset
    assert "UTC" in error.value.user_message


def test_network_failure_is_reported_without_crashing():
    session = FakeSession([requests.ConnectionError("offline")])
    analyzer = GitHubAnalyzer(session=session)
    with pytest.raises(GitHubAPIError, match="internet connection") as error:
        analyzer.analyze("sample/demo")
    assert error.value.status_code == 503


def test_language_percentages_and_zero_total():
    assert calculate_language_distribution({"Python": 3, "HTML": 1}) == [
        {"name": "Python", "bytes": 3, "percentage": 75.0},
        {"name": "HTML", "bytes": 1, "percentage": 25.0},
    ]
    assert calculate_language_distribution({"Empty": 0})[0]["percentage"] == 0


def test_invalid_json_is_reported():
    analyzer = GitHubAnalyzer(session=FakeSession([FakeResponse(json_error=True)]))
    with pytest.raises(GitHubAPIError, match="invalid response"):
        analyzer.analyze("sample/demo")


def test_optional_contributor_failure_does_not_hide_repository():
    session = FakeSession(
        [
            FakeResponse(payload=repository_details()),
            FakeResponse(payload={}),
            requests.Timeout("slow"),
        ]
    )
    result = GitHubAnalyzer(session=session).analyze("sample/demo")
    assert result["full_name"] == "sample/demo"
    assert result["contributors"] == []
    assert result["warnings"]


def test_optional_language_rate_limit_warning_preserves_reset_time():
    response = FakeResponse(
        status_code=403,
        headers={"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "1893456000"},
    )
    session = FakeSession(
        [
            FakeResponse(payload=repository_details()),
            response,
            FakeResponse(payload=[]),
        ]
    )
    result = GitHubAnalyzer(session=session).analyze("sample/demo")
    assert any("rate limit exceeded" in warning for warning in result["warnings"])
    assert any("UTC" in warning for warning in result["warnings"])
