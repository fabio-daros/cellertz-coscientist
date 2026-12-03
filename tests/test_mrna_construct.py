"""The construct validator, against the professor's published Fluc campaign.

The fixture is his own data (tests/fixtures/mrna_fluc_kozak). The campaign he
ran is the positive case; the bug he actually hit is the regression.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from cellertz.domains.mrna_design import (
    BuildingBlock,
    Construct,
    ConstructRefused,
    translate,
    validate_construct,
)

FIXTURE = Path(__file__).parent / "fixtures" / "mrna_fluc_kozak"


def _campaign() -> tuple[str, str, str, list[str]]:
    data = json.loads((FIXTURE / "fluc_kozak_shortlist10.json").read_text())
    return data["utr5"], data["stop"], data["utr3"], [item["cds"] for item in data["items"]]


def _blocks(utr5: str, cds: str, stop: str, utr3: str) -> tuple[BuildingBlock, ...]:
    """His layout. The stop is FIXED, not designed: the mask covers it."""

    return (
        BuildingBlock("hbb_5utr_kozak", utr5, masked=True),
        BuildingBlock("fluc_cds", cds, masked=False),
        BuildingBlock("taa_stop", stop, masked=True),
        BuildingBlock("hbb_3utr", utr3, masked=True),
    )


def _declared_protein() -> str:
    """Derived from his first CDS, then used to judge the other nine.

    Not circular for those nine: it asserts that all ten of his designs encode
    one protein, which is the campaign's premise.
    """

    _, _, _, cds = _campaign()
    return translate(cds[0])


def test_his_campaign_validates_and_the_numbers_are_his() -> None:
    utr5, stop, utr3, cds = _campaign()
    assert (len(utr5), len(stop), len(utr3), len(cds[0])) == (59, 3, 266, 1650)

    construct = Construct(_blocks(utr5, cds[0], stop, utr3))
    assert construct.length == 1978
    assert construct.mask == "0-59,1709-1978"
    assert construct.designed_spans == ((59, 1709),)

    report = validate_construct(construct, _declared_protein())
    assert report.valid, report.failed


def test_every_one_of_his_ten_designs_passes() -> None:
    utr5, stop, utr3, cds = _campaign()
    protein = _declared_protein()
    assert len(protein) == 550
    for index, coding in enumerate(cds):
        report = validate_construct(Construct(_blocks(utr5, coding, stop, utr3)), protein)
        assert report.valid, f"design {index}: {report.failed}"


def test_the_bug_he_actually_hit_is_refused() -> None:
    """His one real rerun: the stop codon was missing from the construct."""

    utr5, stop, utr3, cds = _campaign()
    without_stop = Construct(
        (
            BuildingBlock("hbb_5utr_kozak", utr5, masked=True),
            BuildingBlock("fluc_cds", cds[0], masked=False),
            BuildingBlock("hbb_3utr", utr3, masked=True),
        )
    )
    report = validate_construct(without_stop, _declared_protein())
    assert not report.valid
    assert report.failed == ("stop_codon_follows",)
    assert without_stop.length == 1975  # the pre-stop length his decay script still asserts


def test_a_reference_carrying_an_in_frame_stop_is_refused() -> None:
    """The other half of his bug: references with stops in frame."""

    utr5, stop, utr3, cds = _campaign()
    broken = cds[0][:300] + "TAA" + cds[0][303:]
    report = validate_construct(Construct(_blocks(utr5, broken, stop, utr3)), _declared_protein())
    assert not report.valid
    assert "no_internal_stop" in report.failed
    assert "translates_back" in report.failed


def test_a_cds_for_another_protein_is_refused() -> None:
    utr5, stop, utr3, cds = _campaign()
    report = validate_construct(Construct(_blocks(utr5, cds[0], stop, utr3)), "MKV")
    assert not report.valid
    assert report.failed == ("translates_back",)


def test_an_undeclared_protein_never_passes() -> None:
    utr5, stop, utr3, cds = _campaign()
    report = validate_construct(Construct(_blocks(utr5, cds[0], stop, utr3)), None)
    assert not report.valid
    assert report.failed == ("translates_back",)
    detail = next(c.detail for c in report.checks if c.name == "translates_back")
    assert "declared" in detail


def test_a_frame_shift_is_refused_before_translation() -> None:
    utr5, stop, utr3, cds = _campaign()
    report = validate_construct(
        Construct(_blocks(utr5, cds[0][:-1], stop, utr3)), _declared_protein()
    )
    assert report.failed == ("in_frame",)


def test_two_designed_regions_are_refused_with_the_reason() -> None:
    utr5, stop, utr3, cds = _campaign()
    split = Construct(
        (
            BuildingBlock("hbb_5utr_kozak", utr5, masked=True),
            BuildingBlock("cds_head", cds[0][:600], masked=False),
            BuildingBlock("spacer", "GGG", masked=True),
            BuildingBlock("cds_tail", cds[0][600:], masked=False),
            BuildingBlock("taa_stop", stop, masked=True),
            BuildingBlock("hbb_3utr", utr3, masked=True),
        )
    )
    report = validate_construct(split, _declared_protein())
    assert report.failed == ("one_designed_region",)
    assert split.designed_spans == ((59, 659), (662, 1712))


def test_adjacent_fixed_blocks_merge_into_one_mask_span() -> None:
    utr5, stop, utr3, cds = _campaign()
    construct = Construct(_blocks(utr5, cds[0], stop, utr3))
    # taa_stop and hbb_3utr are both fixed and adjacent: one span, not two.
    assert construct.mask.count(",") == 1


@pytest.mark.parametrize(
    "sequence, reason",
    [("ACGN", "block_not_dna"), ("", "block_without_sequence")],
)
def test_a_block_that_is_not_dna_is_refused_at_construction(sequence: str, reason: str) -> None:
    with pytest.raises(ConstructRefused) as raised:
        BuildingBlock("bad", sequence, masked=False)
    assert reason in str(raised.value)


def test_the_report_serialises_what_the_screen_draws() -> None:
    utr5, stop, utr3, cds = _campaign()
    payload = validate_construct(
        Construct(_blocks(utr5, cds[0], stop, utr3)), _declared_protein()
    ).to_dict()
    assert payload["valid"] is True
    assert payload["length"] == 1978
    assert payload["mask"] == "0-59,1709-1978"
    assert [block["name"] for block in payload["blocks"]] == [
        "hbb_5utr_kozak",
        "fluc_cds",
        "taa_stop",
        "hbb_3utr",
    ]
    assert [block["masked"] for block in payload["blocks"]] == [True, False, True, True]
    assert {check["name"] for check in payload["checks"]} == {
        "one_designed_region",
        "in_frame",
        "no_internal_stop",
        "starts_with_methionine",
        "stop_codon_follows",
        "translates_back",
    }
