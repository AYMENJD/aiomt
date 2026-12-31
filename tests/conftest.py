"""The model for the tests with real translations: English and Arabic, 53 MB to download."""

import asyncio
import os

import pytest

import aiomt


@pytest.fixture(scope="session")
def cache() -> aiomt.ModelCache:
    if folder := os.environ.get("AIOMT_TEST_CACHE"):
        return aiomt.ModelCache(folder)
    if os.environ.get("AIOMT_TEST_DOWNLOAD") == "1":
        cache = aiomt.ModelCache()
        asyncio.run(asyncio.wait_for(cache.download("en", "ar"), 300))
        return cache
    pytest.skip("set AIOMT_TEST_CACHE or AIOMT_TEST_DOWNLOAD=1")
