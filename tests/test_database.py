import time

from database import get_cached_analysis, set_cached_analysis


def test_cache_round_trip_and_expiration(tmp_path, monkeypatch):
    database_path = str(tmp_path / "cache" / "repositories.sqlite3")
    analysis = {"full_name": "sample/demo", "stars": 12}
    now = time.time()
    monkeypatch.setattr("database.time.time", lambda: now)

    set_cached_analysis("sample/demo", analysis, database_path)
    assert get_cached_analysis("sample/demo", database_path, 60) == analysis
    assert get_cached_analysis("sample/demo", database_path, -1) is None

