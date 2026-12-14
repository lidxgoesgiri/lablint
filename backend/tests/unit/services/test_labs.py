"""Seeded lab profiles loaded from services/labs.json."""

from lablint.services.labs import labs


def test_labs_include_three_specific_and_general_profile() -> None:
    catalog = labs()
    assert set(catalog) >= {"pendulum", "ohms_law", "density", "general"}
    assert catalog["general"].title == "General physics lab"
    assert catalog["general"].profile.locale == "en"
    assert catalog["general"].profile.lab is None
