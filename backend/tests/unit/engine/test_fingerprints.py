"""Decision rule for fingerprints (PRD 10.4)."""

from lablint.engine.fingerprints import CATALOG, Candidate, decide, descriptive, scaled


def test_catalog_has_m01_to_m12() -> None:
    assert list(CATALOG) == [f"M-{i:02d}" for i in range(1, 13)]


def test_exactly_one_match_is_likely() -> None:
    d = decide(0.06, 2, [Candidate("M-01", 0.0558), Candidate("M-02", 0.013)])
    assert (d.fingerprint.code, d.fingerprint.confidence, d.fingerprint.reproduced) == (
        "M-01",
        "likely",
        0.06,
    )
    assert d.alternatives == [] and d.severity is None


def test_several_matches_are_all_possible_in_catalog_order() -> None:
    d = decide(
        1.1, 1, [Candidate("M-08", 1.104), Candidate("M-05", 1.062), Candidate("M-05", 0.1062)]
    )
    assert [(f.code, f.confidence) for f in (d.fingerprint, *d.alternatives)] == [
        ("M-05", "possible"),
        ("M-08", "possible"),
    ]


def test_no_match_is_unclassified() -> None:
    d = decide(9.71, 2, [Candidate("M-05", 96.18), Candidate("M-11", float("nan"))])
    assert (d.fingerprint.code, d.fingerprint.confidence) == (None, "unclassified")
    assert d.steps == []


def test_intermediate_rounding_wins_and_downgrades_to_info() -> None:
    d = decide(9.58, 2, [Candidate("M-06", 9.5800), Candidate("M-05", 9.58)])
    assert (d.fingerprint.code, d.fingerprint.confidence, d.severity) == ("M-06", "likely", "info")


def test_scaled_picks_prefix_or_percent() -> None:
    assert {c.code for c in scaled(1.0, True)} == {"M-05"}
    assert sorted(c.value for c in scaled(1.0, False)) == [0.01, 100.0]


def test_descriptive_swaps() -> None:
    # [1, 2, 3]: sd (n−1) = 1, sd (n) = √(2/3), se = 1/√3, half range = 1
    by_code = {c.code: c.value for c in descriptive("sd", [1.0, 2.0, 3.0])}
    assert abs(by_code["M-03"] - 3**-0.5) < 1e-12
    assert abs(by_code["M-04"] - (2 / 3) ** 0.5) < 1e-12
    assert by_code["M-10"] == 1.0
