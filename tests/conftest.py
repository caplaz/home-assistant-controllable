"""Shared fixtures for Controllable tests."""

import pytest


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Load custom_components/controllable in every test."""
    yield
