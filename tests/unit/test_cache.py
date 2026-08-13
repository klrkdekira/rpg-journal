"""Unit tests for enrich cache."""

import tempfile

from rpg_journal.enrich.cache import EnrichCache, compute_cache_key


def test_compute_cache_key():
    key1 = compute_cache_key("attribute", "v1", "payload1")
    key2 = compute_cache_key("attribute", "v1", "payload1")
    key3 = compute_cache_key("attribute", "v1", "payload2")

    assert key1 == key2
    assert key1 != key3


def test_enrich_cache_store_and_retrieve():
    with tempfile.TemporaryDirectory() as tmp_dir:
        cache = EnrichCache(tmp_dir)
        key = compute_cache_key("attribute", "v1", "test")

        assert cache.get(key) is None

        resp = {"speaker_id": "kael"}
        cache.set(key, resp, "gpt-4o")

        cached = cache.get(key)
        assert cached == resp
