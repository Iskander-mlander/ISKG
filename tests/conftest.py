"""Pytest fixtures for ISKG tests."""

from collections.abc import Generator

import pytest

from iskg import Application
from iskg.app import TestLoop


@pytest.fixture
def app() -> Generator[Application, None, None]:
    """Create a fresh Application for each test."""
    app = Application("test")
    yield app
    app._running = False
    app._window = None


@pytest.fixture
def test_loop(app: Application) -> Generator[TestLoop, None, None]:
    """Create a headless TestLoop for the given application."""
    loop = app.test_loop()
    yield loop
    loop.stop()
