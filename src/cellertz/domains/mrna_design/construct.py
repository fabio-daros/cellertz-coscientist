"""Assemble a strand from building blocks and refuse an invalid one.

This is the check the professor's Fluc campaign did not have. His one real
rerun was a construct bug: the stop codon was missing and the reference
sequences carried stops in frame, caught by a person reading output. Every
check here is deterministic and runs before anything is sampled.

The mask is DERIVED from the blocks and never hand-written, because a mask
typed beside the blocks is a second source of truth that can disagree with
them. codonscope spells it "0-59,1709-1978": half-open spans of the FIXED
regions, so the designed region is what is left.
"""

from __future__ import annotations

from dataclasses import dataclass

_BASES = frozenset("ACGT")
_STOPS = frozenset({"TAA", "TAG", "TGA"})

# The standard table. Written out rather than generated so a reader can audit it.
_CODONS = (
    "TTT F TTC F TTA L TTG L CTT L CTC L CTA L CTG L "
    "ATT I ATC I ATA I ATG M GTT V GTC V GTA V GTG V "
    "TCT S TCC S TCA S TCG S CCT P CCC P CCA P CCG P "
    "ACT T ACC T ACA T ACG T GCT A GCC A GCA A GCG A "
    "TAT Y TAC Y TAA * TAG * CAT H CAC H CAA Q CAG Q "
    "AAT N AAC N AAA K AAG K GAT D GAC D GAA E GAG E "
    "TGT C TGC C TGA * TGG W CGT R CGC R CGA R CGG R "
    "AGT S AGC S AGA R AGG R GGT G GGC G GGA G GGG G"
).split()
CODON_TABLE = dict(zip(_CODONS[::2], _CODONS[1::2]))


class ConstructRefused(Exception):
    """The blocks cannot form a strand at all. A failed check is not this."""


@dataclass(frozen=True)
class BuildingBlock:
    """One file's worth of sequence, and whether the mask fixes it.

    `masked` true means codonscope may not change it: a UTR, a stop codon,
    a restriction site that has to stay. False means it is designed over.
    """

    name: str
    sequence: str
    masked: bool

    def __post_init__(self) -> None:
        if not self.name:
            raise ConstructRefused("block_without_name")
        if not self.sequence:
            raise ConstructRefused(f"block_without_sequence:{self.name}")
        bad = sorted(set(self.sequence.upper()) - _BASES)
        if bad:
            raise ConstructRefused(f"block_not_dna:{self.name}:{''.join(bad)}")

    @property
    def length(self) -> int:
        return len(self.sequence)


@dataclass(frozen=True)
class Construct:
    """An ordered assembly. Identity is the strand; provenance is the blocks."""

    blocks: tuple[BuildingBlock, ...]

    def __post_init__(self) -> None:
        if not self.blocks:
            raise ConstructRefused("construct_without_blocks")
        names = [block.name for block in self.blocks]
        if len(set(names)) != len(names):
            raise ConstructRefused("duplicate_block_name")

    @property
    def strand(self) -> str:
        return "".join(block.sequence.upper() for block in self.blocks)

    @property
    def length(self) -> int:
        return sum(block.length for block in self.blocks)

    @property
    def spans(self) -> tuple[tuple[str, int, int, bool], ...]:
        """(name, start, end, masked) per block, half-open, in order."""

        out: list[tuple[str, int, int, bool]] = []
        at = 0
        for block in self.blocks:
            out.append((block.name, at, at + block.length, block.masked))
            at += block.length
        return tuple(out)

    @property
    def mask(self) -> str:
        """The fixed regions, as codonscope spells them. Adjacent blocks merge."""

        merged: list[list[int]] = []
        for _, start, end, masked in self.spans:
            if not masked:
                continue
            if merged and merged[-1][1] == start:
                merged[-1][1] = end
            else:
                merged.append([start, end])
        return ",".join(f"{start}-{end}" for start, end in merged)

    @property
    def designed_spans(self) -> tuple[tuple[int, int], ...]:
        """The regions codonscope may change, merged the same way."""

        merged: list[list[int]] = []
        for _, start, end, masked in self.spans:
            if masked:
                continue
            if merged and merged[-1][1] == start:
                merged[-1][1] = end
            else:
                merged.append([start, end])
        return tuple((start, end) for start, end in merged)


def translate(sequence: str) -> str:
    """In-frame translation. Raises if the length is not a multiple of three."""

    text = sequence.upper()
    if len(text) % 3:
        raise ConstructRefused(f"not_in_frame:{len(text)}")
    return "".join(CODON_TABLE[text[i : i + 3]] for i in range(0, len(text), 3))


@dataclass(frozen=True)
class ConstructCheck:
    name: str
    ok: bool
    detail: str

    def to_dict(self) -> dict[str, object]:
        return {"name": self.name, "ok": self.ok, "detail": self.detail}


@dataclass(frozen=True)
class ConstructReport:
    """Every check, passed or failed. A campaign may not run on a failure."""

    construct: Construct
    protein: str | None
    checks: tuple[ConstructCheck, ...]

    @property
    def valid(self) -> bool:
        return all(check.ok for check in self.checks)

    @property
    def failed(self) -> tuple[str, ...]:
        return tuple(check.name for check in self.checks if not check.ok)

    def to_dict(self) -> dict[str, object]:
        return {
            "valid": self.valid,
            "failed": list(self.failed),
            "length": self.construct.length,
            "mask": self.construct.mask,
            "designed_spans": [list(span) for span in self.construct.designed_spans],
            "blocks": [
                {"name": name, "start": start, "end": end, "masked": masked}
                for name, start, end, masked in self.construct.spans
            ],
            "checks": [check.to_dict() for check in self.checks],
        }


def validate_construct(construct: Construct, protein: str | None = None) -> ConstructReport:
    """Check an assembly against the protein it is supposed to encode.

    `protein` None reports the translate-back check as not declared rather
    than passing it: an undeclared protein is never a pass.
    """

    checks: list[ConstructCheck] = []
    designed = construct.designed_spans

    checks.append(
        ConstructCheck(
            "one_designed_region",
            len(designed) == 1,
            # shortcut: codonscope's -a accepts several free spans, but one
            # reading frame cannot be derived from several. Upgrade when a
            # campaign actually needs two.
            f"{len(designed)} designed region(s); exactly one is supported",
        )
    )
    if len(designed) != 1:
        return ConstructReport(construct, protein, tuple(checks))

    start, end = designed[0]
    coding = construct.strand[start:end]
    in_frame = len(coding) % 3 == 0
    checks.append(
        ConstructCheck("in_frame", in_frame, f"{len(coding)} nt designed, {len(coding) % 3} over a codon")
    )
    if not in_frame:
        return ConstructReport(construct, protein, tuple(checks))

    residues = translate(coding)
    checks.append(
        ConstructCheck(
            "no_internal_stop",
            "*" not in residues,
            f"{residues.count('*')} stop codon(s) inside the designed region",
        )
    )
    checks.append(
        ConstructCheck(
            "starts_with_methionine",
            residues.startswith("M"),
            f"first residue is {residues[0] if residues else 'none'}",
        )
    )

    tail = construct.strand[end : end + 3]
    checks.append(
        ConstructCheck(
            "stop_codon_follows",
            tail in _STOPS,
            f"the codon after the designed region is {tail or 'missing'}",
        )
    )

    if protein is None:
        checks.append(
            ConstructCheck("translates_back", False, "no protein was declared to compare against")
        )
    else:
        declared = protein.upper().rstrip("*")
        checks.append(
            ConstructCheck(
                "translates_back",
                residues == declared,
                f"{len(residues)} aa translated against {len(declared)} aa declared"
                if residues != declared
                else f"{len(residues)} aa, identical",
            )
        )

    return ConstructReport(construct, protein, tuple(checks))
