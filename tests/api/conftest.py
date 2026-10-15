"""Fixtures partagées par les tests de l'API et du client."""

from collections.abc import Iterator

import pytest

from tests.api.doubles import StubPointSetManager


@pytest.fixture
def stub_manager() -> Iterator[StubPointSetManager]:
    """Un `PointSetManager` local, arrêté à la fin du test."""
    stub = StubPointSetManager()
    yield stub
    stub.stop()
