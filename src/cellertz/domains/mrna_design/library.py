"""Layer 1 of the professor's prioritization: pool, dedupe, Pareto, deciles.

Ported from his `pareto_with_strands_kozak.py` and `select10_kozak.py`
(tests/fixtures/mrna_fluc_kozak/scripts/), which are the authority for every
rule here. Two of his quirks are deliberate, not accidents:

  - the bin edges are `round(i * n / 10)`, and Python rounds halves to even,
    so a front of 109 gives bins of 11,11,11,11,10,11,11,11,11,11.
  - the pick inside a bin maximises `min_hamming - 40 * |nat - median| / span`,
    so the first bin, which has nothing to compare against, is decided by the
    naturalness median alone.

All three axes are maximised. Nothing here reads a file or a clock.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import isfinite
from statistics import median

_PENALTY = 40.0  # his weight on straying from the bin's median naturalness
_BINS = 10


class LibraryRefused(Exception):
    """The library cannot be analysed at all."""


@dataclass(frozen=True)
class LibraryRecord:
    """One evaluated design. `strand` is "" when the library publishes none."""

    naturalness: float
    te_mean: float
    half_life_h: float
    strategy: str = ""
    label: str = ""
    strand: str = ""

    def __post_init__(self) -> None:
        for name in ("naturalness", "te_mean", "half_life_h"):
            value = getattr(self, name)
            if not isinstance(value, (int, float)) or isinstance(value, bool) or not isfinite(float(value)):
                raise LibraryRefused(f"{name}_not_a_number")

    @property
    def axes(self) -> tuple[float, float, float]:
        return (self.naturalness, self.te_mean, self.half_life_h)


@dataclass(frozen=True)
class Decile:
    """One naturalness bin of the front, and the design it contributes."""

    index: int
    count: int
    naturalness_low: float
    naturalness_high: float
    naturalness_median: float
    pick: int
    pick_by_distance: bool  # True when strands decided it, False when only the median could

    def to_dict(self) -> dict[str, object]:
        return {
            "index": self.index,
            "count": self.count,
            "naturalness_low": self.naturalness_low,
            "naturalness_high": self.naturalness_high,
            "naturalness_median": self.naturalness_median,
            "pick": self.pick,
            "pick_by_distance": self.pick_by_distance,
        }


def _dominates(a: tuple[float, float, float], b: tuple[float, float, float]) -> bool:
    return all(x >= y for x, y in zip(a, b)) and any(x > y for x, y in zip(a, b))


def pareto_front(records: list[LibraryRecord]) -> tuple[int, ...]:
    """Indices of the globally non-dominated designs, all three axes maximised.

    O(n^2). His pool is 2,173; a quadratic sweep of that is milliseconds, and a
    faster algorithm would be harder to check against his script.
    """

    axes = [record.axes for record in records]
    return tuple(
        index
        for index, point in enumerate(axes)
        if not any(other != index and _dominates(axes[other], point) for other in range(len(axes)))
    )


def deduplicate(records: list[LibraryRecord]) -> tuple[list[LibraryRecord], int]:
    """Drop repeated strands, keeping the first. Without strands, nothing is dropped.

    He deduplicates on `strand` because the per-file `sequence` field is only a
    row index: pooling on it collapses designs across strategies.
    """

    if not any(record.strand for record in records):
        return list(records), 0
    seen: set[str] = set()
    kept: list[LibraryRecord] = []
    for record in records:
        if record.strand and record.strand in seen:
            continue
        if record.strand:
            seen.add(record.strand)
        kept.append(record)
    return kept, len(records) - len(kept)


def _hamming(a: str, b: str) -> int:
    return sum(1 for x, y in zip(a, b) if x != y)


def deciles(front: tuple[int, ...], records: list[LibraryRecord]) -> tuple[Decile, ...]:
    """His decile shortlist: equal-count bins of the front, one pick each.

    The bins are of the Pareto set, not of the naturalness range, so a dense
    region gets no more picks than a sparse one.
    """

    ordered = sorted(front, key=lambda index: records[index].naturalness)
    size = len(ordered)
    if size == 0:
        return ()
    edges = [round(step * size / _BINS) for step in range(_BINS + 1)]
    chosen: list[str] = []
    out: list[Decile] = []
    for step in range(_BINS):
        group = ordered[edges[step] : edges[step + 1]]
        if not group:
            continue
        values = [records[index].naturalness for index in group]
        middle = median(values)
        span = (max(values) - min(values)) or 1e-9
        by_distance = any(records[index].strand for index in group) and bool(chosen)
        best_index, best_score = group[0], None
        for index in group:
            record = records[index]
            closest = min((_hamming(record.strand, other) for other in chosen), default=0) if by_distance else 0
            score = closest - _PENALTY * abs(record.naturalness - middle) / span
            if best_score is None or score > best_score:
                best_index, best_score = index, score
        if records[best_index].strand:
            chosen.append(records[best_index].strand)
        out.append(
            Decile(
                index=step + 1,
                count=len(group),
                naturalness_low=min(values),
                naturalness_high=max(values),
                naturalness_median=middle,
                pick=best_index,
                pick_by_distance=by_distance,
            )
        )
    return tuple(out)


@dataclass(frozen=True)
class LibraryAnalysis:
    """What the Results screen draws. Indices refer to the deduplicated records."""

    records: list[LibraryRecord]
    duplicates_dropped: int
    front: tuple[int, ...]
    bins: tuple[Decile, ...]
    strands_available: bool

    @property
    def composition(self) -> dict[str, dict[str, int]]:
        out: dict[str, dict[str, int]] = {}
        for record in self.records:
            name = record.strategy or "unlabelled"
            entry = out.setdefault(name, {"records": 0, "front": 0})
            entry["records"] += 1
        for index in self.front:
            out[self.records[index].strategy or "unlabelled"]["front"] += 1
        return out

    @property
    def ranges(self) -> dict[str, list[float]]:
        if not self.front:
            return {}
        axes = [self.records[index].axes for index in self.front]
        names = ("naturalness", "te_mean", "half_life_h")
        return {name: [min(a[i] for a in axes), max(a[i] for a in axes)] for i, name in enumerate(names)}

    def to_dict(self) -> dict[str, object]:
        return {
            "records": len(self.records),
            "duplicates_dropped": self.duplicates_dropped,
            "front": len(self.front),
            "strands_available": self.strands_available,
            "composition": self.composition,
            "ranges": self.ranges,
            "bins": [
                dict(
                    bin_.to_dict(),
                    design={
                        "naturalness": self.records[bin_.pick].naturalness,
                        "te_mean": self.records[bin_.pick].te_mean,
                        "half_life_h": self.records[bin_.pick].half_life_h,
                        "strategy": self.records[bin_.pick].strategy,
                        "label": self.records[bin_.pick].label,
                    },
                )
                for bin_ in self.bins
            ],
        }


def analyse_library(records: list[LibraryRecord]) -> LibraryAnalysis:
    """Pool -> dedupe -> global Pareto -> decile shortlist, in his order."""

    if not records:
        raise LibraryRefused("library_is_empty")
    kept, dropped = deduplicate(records)
    front = pareto_front(kept)
    return LibraryAnalysis(
        records=kept,
        duplicates_dropped=dropped,
        front=front,
        bins=deciles(front, kept),
        strands_available=any(record.strand for record in kept),
    )
