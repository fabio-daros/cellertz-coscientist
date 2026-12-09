"""Layer 1, measured against the professor's own published numbers.

The fixture is his Fluc campaign (Kozak UTRs). Every expected value below
comes either from that data or from his briefing
`FLuc_library_generation_and_prioritization.md` (2026-12-09).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from cellertz.domains.mrna_design.library import (
    LibraryRecord,
    LibraryRefused,
    analyse_library,
    deciles,
    deduplicate,
    pareto_front,
)

_FIXTURE = Path(__file__).parent / "fixtures" / "mrna_fluc_kozak"
_REFERENCES = ("codonscope_validated", "benchmark")


def _library() -> list[LibraryRecord]:
    raw = json.loads((_FIXTURE / "fluc_kozak_full_library.json").read_text())
    return [
        LibraryRecord(
            naturalness=row["nat"],
            te_mean=row["te"],
            half_life_h=row["hl"],
            strategy=row["strategy"],
            label=row.get("id", ""),
        )
        for row in raw
    ]


def _generated() -> list[LibraryRecord]:
    return [record for record in _library() if record.strategy not in _REFERENCES]


def _shortlist() -> list[dict]:
    return json.loads((_FIXTURE / "fluc_kozak_shortlist10.json").read_text())["items"]


def test_the_front_equals_the_one_he_published() -> None:
    """113 = 109 generated + the 4 references that are themselves non-dominated."""
    records = _library()
    front = pareto_front(records)
    assert len(front) == 113
    assert {index for index in front} == {i for i, r in enumerate(records) if json.loads(
        (_FIXTURE / "fluc_kozak_full_library.json").read_text())[i]["pareto"]}


def test_the_front_composition_is_his() -> None:
    """His briefing, section 5: t025 56, t05 24, beam150 12, t10 10, beam50 6, codonusage 1."""
    analysis = analyse_library(_generated())
    assert len(analysis.front) == 109
    on_front = {name: counts["front"] for name, counts in analysis.composition.items()}
    assert on_front == {
        "t025": 56,
        "t05": 24,
        "beam150": 12,
        "t10": 10,
        "beam50": 6,
        "codonusage": 1,
        "t001": 0,
        "greedy": 0,
    }


def test_the_axis_ranges_are_his() -> None:
    """Section 5: naturalness 0.309-0.825, TE 3.31-5.15, half-life 4.35-17.61 h."""
    ranges = analyse_library(_generated()).ranges
    assert ranges["naturalness"] == pytest.approx([0.309, 0.825], abs=0.001)
    assert ranges["te_mean"] == pytest.approx([3.31, 5.15], abs=0.01)
    assert ranges["half_life_h"] == pytest.approx([4.35, 17.61], abs=0.01)


def test_his_bin_edges_including_the_banker_rounding() -> None:
    """round(54.5) is 54 in Python, so one bin of 109 holds 10 and not 11."""
    records = _generated()
    bins = deciles(pareto_front(records), records)
    assert [bin_.count for bin_ in bins] == [11, 11, 11, 11, 10, 11, 11, 11, 11, 11]


def test_each_of_his_ten_picks_falls_in_its_own_decile() -> None:
    """His shortlist is naturalness-stratified: one design per decile, in order."""
    records = _generated()
    bins = deciles(pareto_front(records), records)
    for pick, bin_ in zip(_shortlist(), bins):
        assert bin_.naturalness_low <= pick["nat"] <= bin_.naturalness_high


def test_the_first_decile_pick_is_reproduced_exactly() -> None:
    """Bin 1 has nothing to measure distance against, so the median alone decides.

    This is the one pick that does not need the strands the library omits.
    """
    records = _generated()
    bins = deciles(pareto_front(records), records)
    chosen = records[bins[0].pick]
    his = _shortlist()[0]
    assert chosen.naturalness == pytest.approx(his["nat"])
    assert chosen.te_mean == pytest.approx(his["te"])
    assert chosen.strategy == his["strat"]


def test_without_strands_no_pick_claims_to_use_distance() -> None:
    """The published library has no strands, so the report must not imply Hamming."""
    records = _generated()
    analysis = analyse_library(records)
    assert analysis.strands_available is False
    assert analysis.duplicates_dropped == 0
    assert not any(bin_.pick_by_distance for bin_ in analysis.bins)


def test_with_strands_the_duplicates_go_and_distance_decides() -> None:
    """He dedupes on strand because the per-file index collapses designs."""
    shared = "ACGT" * 10
    records = [
        LibraryRecord(0.9, 5.0, 10.0, "a", strand=shared),
        LibraryRecord(0.8, 4.0, 9.0, "b", strand=shared),
        LibraryRecord(0.7, 3.0, 8.0, "c", strand="TGCA" * 10),
    ]
    kept, dropped = deduplicate(records)
    assert dropped == 1
    assert [record.strategy for record in kept] == ["a", "c"]
    analysis = analyse_library(records)
    assert analysis.strands_available is True
    assert analysis.duplicates_dropped == 1


def test_dominated_designs_are_off_the_front() -> None:
    records = [
        LibraryRecord(0.9, 5.0, 10.0, "best"),
        LibraryRecord(0.8, 4.0, 9.0, "dominated"),
        LibraryRecord(0.1, 9.0, 1.0, "corner"),
    ]
    assert [records[i].strategy for i in pareto_front(records)] == ["best", "corner"]


def test_an_empty_library_is_refused() -> None:
    with pytest.raises(LibraryRefused, match="library_is_empty"):
        analyse_library([])


def test_a_metric_that_is_not_a_number_is_refused() -> None:
    with pytest.raises(LibraryRefused, match="te_mean_not_a_number"):
        LibraryRecord(0.5, float("nan"), 1.0, "x")
