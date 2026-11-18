"""docs/1669 (D-2026-11-18-01 ②c) -- provenance-carrying certified library.

The RSI adoption gates consult a certified-fix set.  This module upgrades the
bare set into a SELF-DESCRIBING registry: every entry ships its certification
provenance (evidence docs, band ranges, certifying line, device scope), and
the gate verifies provenance completeness before adopting.  Certification
itself stays EXTERNAL (multi-band preregistered evidence); the agent can only
AUDIT the paperwork, never mint it -- no self-certification circularity.

A nomination journal (agent-side adoption outcomes) is the declared next step
and is deliberately NOT implemented here.

Zero behavioral delta: is_certified(name) is True exactly for the names the
bare sets already contained (contract-locked).
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class LibraryEntry:
    fix: str
    provenance_docs: tuple[str, ...]
    bands: tuple[str, ...]
    certified_by: str
    device: str


@dataclass
class CertifiedLibrary:
    entries: dict[str, LibraryEntry] = field(default_factory=dict)

    def register(self, entry: LibraryEntry) -> None:
        if not entry.provenance_docs:
            raise ValueError(f"refuse to register {entry.fix} without "
                             "provenance (no self-certification)")
        self.entries[entry.fix] = entry

    def is_certified(self, fix: str) -> bool:
        e = self.entries.get(fix)
        return e is not None and len(e.provenance_docs) > 0

    def audit(self) -> list[str]:
        """Return the names of entries with incomplete paperwork (must be
        empty on a healthy library)."""
        return [f for f, e in self.entries.items()
                if not e.provenance_docs or not e.bands]


def default_mech_library() -> CertifiedLibrary:
    """The MechAgent-device library as of docs/1657/1659 (v1/v2/v3 line)."""
    lib = CertifiedLibrary()
    lib.register(LibraryEntry(
        fix="coverage_explore",
        provenance_docs=("docs/1636", "docs/1637", "docs/1638", "docs/1639"),
        bands=("U 7100000", "V 7150000", "W 7100000b", "X 7150000b"),
        certified_by="D-2026-11-17-04①",
        device="MechAgent/make_world",
    ))
    lib.register(LibraryEntry(
        fix="advance_sim",
        provenance_docs=("docs/1615", "docs/1616"),
        bands=("docs/1615 lookahead arms", "J2 7800000", "K2 7850000"),
        certified_by="docs/1615/1616 six locks + D-2026-11-17-05",
        device="MechAgent/make_world",
    ))
    return lib


def default_curiosity_library() -> CertifiedLibrary:
    """The CuriosityAgent-device library as of docs/1665."""
    lib = CertifiedLibrary()
    lib.register(LibraryEntry(
        fix="harvest_first",
        provenance_docs=("docs/1022", "docs/1023"),
        bands=("five v0.15 bands 3.8500/3.8625/3.9375/3.9792/3.9333",),
        certified_by="docs/1211/1212 (D-2026-11-12-04 closure)",
        device="CuriosityAgent/perturbed_world",
    ))
    return lib
