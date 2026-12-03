"""The edge, called the way the HTTP server calls it: with raw bytes.

Written after a live probe returned 400 body_not_an_object: the handler took a
dict while conversation_transport hands every handler `self.rfile.read(...)`.
"""

from __future__ import annotations

import json
from pathlib import Path

from cellertz.application.mrna_construct_transport import handle_mrna_construct
from cellertz.domains.mrna_design.construct import translate

_FIXTURE = Path(__file__).parent / "fixtures" / "mrna_fluc_kozak" / "fluc_kozak_shortlist10.json"


def _campaign_body() -> bytes:
    data = json.loads(_FIXTURE.read_text())
    cds = data["items"][0]["cds"]
    return json.dumps(
        {
            "protein": translate(cds),
            "blocks": [
                {"name": "hbb_5utr_kozak", "sequence": data["utr5"], "masked": True},
                {"name": "coding_region", "sequence": cds, "masked": False},
                {"name": "stop", "sequence": data["stop"], "masked": True},
                {"name": "hbb_3utr", "sequence": data["utr3"], "masked": True},
            ],
        }
    ).encode()


def test_raw_bytes_from_the_wire_validate() -> None:
    status, payload = handle_mrna_construct(_campaign_body())
    assert status == 200
    assert payload["status"] == "construct_validated"
    assert payload["valid"] is True
    assert payload["length"] == 1978
    assert payload["mask"] == "0-59,1709-1978"
    assert payload["execution_authorized"] is False


def test_a_failed_check_is_two_hundred() -> None:
    body = json.loads(_campaign_body())
    body["blocks"] = [b for b in body["blocks"] if b["name"] != "stop"]
    status, payload = handle_mrna_construct(json.dumps(body).encode())
    assert status == 200
    assert payload["valid"] is False
    assert [c["name"] for c in payload["checks"] if not c["ok"]] == ["stop_codon_follows"]


def test_not_json_is_refused() -> None:
    status, payload = handle_mrna_construct(b"nao sou json")
    assert status == 400
    assert payload["reason"] == "body_not_json"


def test_a_json_list_is_refused() -> None:
    status, payload = handle_mrna_construct(b"[]")
    assert status == 400
    assert payload["reason"] == "body_not_an_object"
