"""JSON edge for the mRNA construct validator. Stdlib HTTP only.

This endpoint COMPUTES and returns a report. It stores nothing, starts
nothing, and reaches no network: the whole check is deterministic, which is
why it is the one mRNA feature that works before Codonscope is reachable.

A failed check is a 200 with `valid: false`, not an error. Blocks that cannot
form a strand at all (not DNA, empty, duplicate names) are a 400.
"""

from __future__ import annotations

import json
from typing import Any

from cellertz.domains.mrna_design import BuildingBlock, Construct, ConstructRefused, validate_construct

MRNA_CONSTRUCT_PATH = "/api/mrna-construct"
_BODY_KEYS = frozenset({"protein", "blocks"})
_BLOCK_KEYS = frozenset({"name", "sequence", "masked"})
_MAX_BLOCKS = 32
_MAX_STRAND = 100_000


def _rejected(reason: str) -> dict[str, Any]:
    return {"status": "construct_rejected", "reason": reason, "valid": False}


def handle_mrna_construct(body: bytes) -> tuple[int, dict[str, Any]]:
    """Validate an assembly. The reply is the report the screen draws."""

    try:
        payload_in = json.loads(body)
    except (json.JSONDecodeError, TypeError, ValueError):
        return 400, _rejected("body_not_json")
    if not isinstance(payload_in, dict):
        return 400, _rejected("body_not_an_object")
    unknown = sorted(set(payload_in) - _BODY_KEYS)
    if unknown:
        return 400, _rejected(f"unknown_keys:{','.join(unknown)}")

    raw = payload_in.get("blocks")
    if not isinstance(raw, list) or not raw:
        return 400, _rejected("blocks_missing")
    if len(raw) > _MAX_BLOCKS:
        return 400, _rejected(f"too_many_blocks:{len(raw)}")

    blocks: list[BuildingBlock] = []
    total = 0
    for index, entry in enumerate(raw):
        if not isinstance(entry, dict):
            return 400, _rejected(f"block_not_an_object:{index}")
        extra = sorted(set(entry) - _BLOCK_KEYS)
        if extra:
            return 400, _rejected(f"unknown_block_keys:{index}:{','.join(extra)}")
        name, sequence, masked = entry.get("name"), entry.get("sequence"), entry.get("masked")
        if not isinstance(name, str) or not isinstance(sequence, str) or not isinstance(masked, bool):
            return 400, _rejected(f"block_fields_wrong_type:{index}")
        total += len(sequence)
        if total > _MAX_STRAND:
            return 400, _rejected(f"strand_too_long:{total}")
        try:
            blocks.append(BuildingBlock(name, sequence, masked=masked))
        except ConstructRefused as refused:
            return 400, _rejected(str(refused))

    protein = payload_in.get("protein")
    if protein is not None and not isinstance(protein, str):
        return 400, _rejected("protein_not_a_string")

    try:
        construct = Construct(tuple(blocks))
    except ConstructRefused as refused:
        return 400, _rejected(str(refused))

    report = validate_construct(construct, protein or None)
    payload = report.to_dict()
    payload["status"] = "construct_validated" if report.valid else "construct_invalid"
    # Nothing here is executable. The screen must not read this as approval.
    payload["execution_authorized"] = False
    payload["executable"] = False
    return 200, payload
