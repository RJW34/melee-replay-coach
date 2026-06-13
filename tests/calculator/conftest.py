"""Pytest fixtures for iKneeData calculator tests."""
import pytest
import pytest_asyncio

from mra.calculator import BrowserCalculator


@pytest_asyncio.fixture
async def calculator():
    """Create a BrowserCalculator instance for testing.

    Uses headless mode and disables caching for clean tests.
    """
    calc = BrowserCalculator(
        headless=True,
        cache_enabled=False,
        request_delay_ms=200,
    )
    yield calc
    await calc.close()


@pytest_asyncio.fixture
async def cached_calculator(tmp_path):
    """Create a BrowserCalculator with caching enabled."""
    cache_path = tmp_path / "test_cache.db"
    calc = BrowserCalculator(
        headless=True,
        cache_enabled=True,
        cache_path=str(cache_path),
        request_delay_ms=200,
    )
    yield calc
    await calc.close()
