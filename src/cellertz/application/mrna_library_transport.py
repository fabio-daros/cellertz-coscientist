"""JSON edge for layer-1 prioritization. Stdlib HTTP only.

Like the construct check, this COMPUTES and returns. It stores nothing and
starts nothing, so it works today, with Codonscope out of reach: the caller
brings an already-evaluated library and gets back the front and the deciles.

Two field spellings are accepted because the professor publishes two: the
`evaluate` output writes `naturalness`/`te_mean`/`half_life_h`, and his
published library files write `nat`/`te`/`hl`.
"""

from __future__ import annotations

import json
from typing import Any

from cellertz.domains.mrna_design import LibraryRecord, LibraryRefused, analyse_library

MRNA_LIBRARY_PATH = "/api/mrna-library"
_BODY_KEYS = frozenset({"records"})
_RECORD_KEYS = frozenset(
    {"naturalness", "te_mean", "half_life_h", "nat", "te", "hl", "strategy", "id", "label", "strand", "sequence"}
)
# shortcut: one request holds the whole library. His UTR-pair work reaches
# 192,864 constructs; raise this and stream when a campaign that size arrives.
_MAX_RECORDS = 50_000
_AXES = (("naturalness", "nat"), ("te_mean", "te"), ("half_life_h", "hl"))


def _rejected(reason: str) -> dict[str, Any]:
    return {"status": "library_rejected", "reason": reason, "analysed": False}


def _record(entry: dict[str, Any], index: int) -> LibraryRecord:
    values: dict[str, float] = {}
    for long_name, short_name in _AXES:
        value = entry.get(long_name, entry.get(short_name))
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            raise LibraryRefused(f"missing_or_wrong_{long_name}:{index}")
        values[long_name] = float(value)
    strategy = entry.get("strategy", "")
    label = entry.get("label", entry.get("id", ""))
    strand = entry.get("strand", "")
    for name, value in (("strategy", strategy), ("label", label), ("strand", strand)):
        if not isinstance(value, str):
            raise LibraryRefused(f"{name}_not_a_string:{index}")
    return LibraryRecord(strategy=strategy, label=label, strand=strand, **values)


def handle_mrna_library(body: bytes) -> tuple[int, dict[str, Any]]:
    """Pool, dedupe, Pareto, deciles. The reply is what the Results tab draws."""

    try:
        payload_in = json.loads(body)
    except (json.JSONDecodeError, TypeError, ValueError):
        return 400, _rejected("body_not_json")
    if not isinstance(payload_in, dict):
        return 400, _rejected("body_not_an_object")
    unknown = sorted(set(payload_in) - _BODY_KEYS)
    if unknown:
        return 400, _rejected(f"unknown_keys:{','.join(unknown)}")

    raw = payload_in.get("records")
    if not isinstance(raw, list) or not raw:
        return 400, _rejected("records_missing")
    if len(raw) > _MAX_RECORDS:
        return 400, _rejected(f"too_many_records:{len(raw)}")

    records: list[LibraryRecord] = []
    for index, entry in enumerate(raw):
        if not isinstance(entry, dict):
            return 400, _rejected(f"record_not_an_object:{index}")
        extra = sorted(set(entry) - _RECORD_KEYS)
        if extra:
            return 400, _rejected(f"unknown_record_keys:{index}:{','.join(extra)}")
        try:
            records.append(_record(entry, index))
        except LibraryRefused as refused:
            return 400, _rejected(str(refused))

    try:
        analysis = analyse_library(records)
    except LibraryRefused as refused:
        return 400, _rejected(str(refused))

    payload = analysis.to_dict()
    payload["status"] = "library_analysed"
    payload["analysed"] = True
    # No design here is approved for anything. The screen must not read a
    # decile pick as a decision to synthesize.
    payload["execution_authorized"] = False
    return 200, payload
