"""The edge, called with wire bytes, on the professor's real library."""

from __future__ import annotations

import json
from pathlib import Path

from cellertz.application.mrna_library_transport import handle_mrna_library

_FIXTURE = Path(__file__).parent / "fixtures" / "mrna_fluc_kozak" / "fluc_kozak_full_library.json"
_REFERENCES = ("codonscope_validated", "benchmark")


def _body(generated_only: bool = True) -> bytes:
    rows = json.loads(_FIXTURE.read_text())
    if generated_only:
        rows = [row for row in rows if row["strategy"] not in _REFERENCES]
    return json.dumps({"records": [{k: v for k, v in row.items() if k != "pareto"} for row in rows]}).encode()


def test_his_campaign_analyses_to_his_numbers() -> None:
    status, payload = handle_mrna_library(_body())
    assert status == 200
    assert payload["status"] == "library_analysed"
    assert payload["records"] == 2173
    assert payload["front"] == 109
    assert payload["strands_available"] is False
    assert payload["execution_authorized"] is False
    assert [bin_["count"] for bin_ in payload["bins"]] == [11, 11, 11, 11, 10, 11, 11, 11, 11, 11]
    assert payload["composition"]["t025"] == {"records": 500, "front": 56}


def test_the_references_join_the_front_when_sent() -> None:
    """113 = 109 + the 4 references that are themselves non-dominated."""
    status, payload = handle_mrna_library(_body(generated_only=False))
    assert status == 200
    assert payload["records"] == 2180
    assert payload["front"] == 113


def test_the_evaluate_spelling_is_accepted_too() -> None:
    body = json.dumps(
        {"records": [{"naturalness": 0.8, "te_mean": 4.0, "half_life_h": 5.0, "strategy": "t05"}]}
    ).encode()
    status, payload = handle_mrna_library(body)
    assert status == 200
    assert payload["front"] == 1


def test_a_record_missing_an_axis_is_refused() -> None:
    body = json.dumps({"records": [{"nat": 0.8, "te": 4.0}]}).encode()
    status, payload = handle_mrna_library(body)
    assert status == 400
    assert payload["reason"] == "missing_or_wrong_half_life_h:0"


def test_an_empty_list_is_refused() -> None:
    status, payload = handle_mrna_library(b'{"records": []}')
    assert status == 400
    assert payload["reason"] == "records_missing"


def test_not_json_is_refused() -> None:
    status, payload = handle_mrna_library(b"nao sou json")
    assert status == 400
    assert payload["reason"] == "body_not_json"
