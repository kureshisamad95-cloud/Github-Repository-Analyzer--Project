from github_analyzer import GitHubAPIError
from app import create_app


class StubAnalyzer:
    @staticmethod
    def parse_repository_input(value):
        if value == "bad":
            from github_analyzer import RepositoryInputError
            raise RepositoryInputError("Enter a valid repository.")
        return tuple(value.split("/", 1))

    @staticmethod
    def analyze(value):
        if value == "sample/missing":
            raise GitHubAPIError("Repository not found.", 404)
        return {
            "full_name": value,
            "name": value.split("/")[-1],
            "owner": value.split("/")[0],
            "owner_url": "https://github.com/" + value.split("/")[0],
            "description": None,
            "html_url": "https://github.com/" + value,
            "stars": 1,
            "forks": 2,
            "open_issues": 3,
            "watchers": 4,
            "default_branch": "main",
            "created_at": "2024-01-01",
            "updated_at": "2024-01-02",
            "license": "MIT",
            "languages": [],
            "contributors": [],
            "contributors_note": "May be incomplete.",
            "warnings": [],
            "collected_at": "2024-01-03 00:00:00 UTC",
        }


def test_flask_pages_and_analysis_route(tmp_path):
    app = create_app(StubAnalyzer())
    app.config.update(TESTING=True, CACHE_ENABLED=False, DATABASE_PATH=str(tmp_path / "cache.sqlite3"))
    client = app.test_client()

    assert client.get("/").status_code == 200
    assert client.get("/about").status_code == 200
    assert client.get("/compare").status_code == 200
    result = client.post("/analyze", data={"repository": "sample/demo"})
    assert result.status_code == 200
    assert b"sample/demo" in result.data
    missing = client.post("/analyze", data={"repository": "sample/missing"})
    assert missing.status_code == 404
    invalid = client.post("/analyze", data={"repository": "bad"})
    assert invalid.status_code == 400


def test_compare_requires_two_to_five_unique_repositories():
    app = create_app(StubAnalyzer())
    app.config.update(TESTING=True, CACHE_ENABLED=False)
    client = app.test_client()

    assert client.post("/compare", data={"repositories": ["sample/one"]}).status_code == 400
    assert client.post(
        "/compare",
        data={"repositories": ["sample/one", "sample/two"]},
    ).status_code == 200
    assert client.post(
        "/compare",
        data={"repositories": ["sample/one", "sample/one"]},
    ).status_code == 400
