
import pytest

import services.osm_cache as cache


@pytest.fixture
def isolated_cache(tmp_path, monkeypatch):
    """Use a temporary SQLite database for every test."""

    monkeypatch.setattr(cache, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(
        cache,
        "DB_PATH",
        tmp_path / "test_cache.db"
    )

    cache.initialize_cache()

    return cache


def test_save_and_retrieve_cache(isolated_cache):
    key = isolated_cache.build_cache_key(
        "venue", 21.1498, 79.0820, 10
    )

    data = [{"name": "Test Venue"}]

    isolated_cache.save_cache(key, data)

    result = isolated_cache.get_cache(key)

    assert result is not None
    assert result["data"] == data
    assert result["is_stale"] is False


def test_fresh_cache_is_available(isolated_cache):
    key = "test:fresh"

    isolated_cache.save_cache(
        key,
        [{"name": "Fresh Vendor"}]
    )

    result = isolated_cache.get_cache(key)

    assert result is not None
    assert result["data"][0]["name"] == "Fresh Vendor"


def test_expired_cache_is_rejected(isolated_cache, monkeypatch):
    key = "test:expired"

    isolated_cache.save_cache(
        key,
        [{"name": "Old Vendor"}]
    )

    monkeypatch.setattr(
        isolated_cache,
        "CACHE_TTL_SECONDS",
        -1
    )

    result = isolated_cache.get_cache(key)

    assert result is None


def test_stale_cache_can_be_retrieved(
    isolated_cache,
    monkeypatch
):
    key = "test:stale"

    isolated_cache.save_cache(
        key,
        [{"name": "Old Vendor"}]
    )

    monkeypatch.setattr(
        isolated_cache,
        "CACHE_TTL_SECONDS",
        -1
    )

    result = isolated_cache.get_cache(
        key,
        allow_stale=True
    )

    assert result is not None
    assert result["data"][0]["name"] == "Old Vendor"
    assert result["is_stale"] is True


def test_delete_cache(isolated_cache):
    key = "test:delete"

    isolated_cache.save_cache(
        key,
        [{"name": "Temporary Vendor"}]
    )

    deleted = isolated_cache.delete_cache(key)

    assert deleted is True
    assert isolated_cache.get_cache(key) is None
