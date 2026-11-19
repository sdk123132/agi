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


@dataclass(frozen=True)
class Nomination:
    """docs/1673: an agent-side ADOPTION OUTCOME submitted as evidence.

    A nomination is NOT a certification.  It records what the agent observed
    when it self-adopted an already-certified fix, so that an EXTERNAL certifier
    can decide whether to widen the library.  Nominations never touch `entries`
    and never change `is_certified` -- the agent may submit evidence but may not
    mint authority (no self-certification circularity).
    """
    fix: str
    device: str
    band: str
    alive_base: int
    alive_fix: int
    n_lives: int
    source_docs: tuple[str, ...] = ()
    note: str = ""

    @property
    def delta(self) -> int:
        return self.alive_fix - self.alive_base


@dataclass(frozen=True)
class CounterEvidence:
    """docs/1697: an agent-side NEGATIVE adoption outcome, submitted as evidence.

    Symmetric to `Nomination`, and deliberately just as powerless: submitting
    counter-evidence never revokes a certification.  Revocation is an EXTERNAL
    power, exactly like `promote`.

    Why `alive_oracle` is recorded separately: docs/1686's failing cell reads
    base 49 / RSI 48 / oracle 47.  Without the oracle number one cannot tell
    "the closed loop is broken" apart from "the certified component itself is
    worse in this family" -- and in that cell it is the latter.  Dropping the
    oracle column would let a future reader mis-attribute the loss.
    """
    fix: str
    device: str
    band: str
    family: str
    alive_base: int
    alive_fix: int
    alive_oracle: int
    n_lives: int
    source_docs: tuple[str, ...] = ()
    note: str = ""

    @property
    def delta(self) -> int:
        return self.alive_fix - self.alive_base

    @property
    def oracle_delta(self) -> int:
        return self.alive_oracle - self.alive_base

    @property
    def component_level(self) -> bool:
        """True when the ORACLE itself is below base -- i.e. the certified
        component is worse here, so a negative RSI delta is inherited, not
        manufactured by the loop.  Descriptive only; decides nothing."""
        return self.alive_oracle < self.alive_base


@dataclass
class CertifiedLibrary:
    entries: dict[str, LibraryEntry] = field(default_factory=dict)
    # docs/1673: pending nominations (agent-submitted evidence, NOT certified)
    nominations: list[Nomination] = field(default_factory=list)
    # docs/1697: pending counter-evidence (also agent-submitted, NOT a revocation)
    counter: list[CounterEvidence] = field(default_factory=list)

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

    # -- docs/1673 nomination channel (layer2 -> layer3) --------------------
    def nominate(self, nom: Nomination) -> None:
        """Agent-side: submit an adoption outcome as evidence.

        Deliberately does NOT touch `entries`: a nomination cannot make anything
        certified (contract lock K1).
        """
        self.nominations.append(nom)

    def pending(self) -> list[Nomination]:
        """Nominations awaiting EXTERNAL certification."""
        return list(self.nominations)

    # -- docs/1697 counter-evidence channel (negative outcomes) -------------
    def submit_counter(self, ev: CounterEvidence) -> None:
        """Agent-side: record that a certified fix LOST in some band/family.

        Deliberately does NOT touch `entries`, `is_certified`, or `audit()`
        (contract locks C1/C2).  The agent may report its own failures but may
        not revoke an external certification -- symmetric to K1 for nominate.
        """
        self.counter.append(ev)

    def pending_counter(self) -> list[CounterEvidence]:
        """Counter-evidence awaiting EXTERNAL review (not auto-revocation)."""
        return list(self.counter)

    def boundaries(self, fix: str) -> list[CounterEvidence]:
        """READ-ONLY: known negative bands/families for `fix`.

        Informational only.  This method is NOT wired into any adoption
        decision path by docs/1697 -- wiring it would be a behavioral change
        and needs its own preregistration.
        """
        return [e for e in self.counter if e.fix == fix]

    def promote(self, fix: str, provenance_docs: tuple[str, ...],
                bands: tuple[str, ...], certified_by: str,
                device: str) -> LibraryEntry:
        """EXTERNAL gate: turn a nomination into a certified entry.

        Requires real provenance AND band evidence; missing either raises.
        Band evidence means AT LEAST TWO *distinct* bands -- hard rule 3 says
        a single band is never a conclusion, and it means two DIFFERENT bands,
        not one band counted twice.  docs/1705 tightened `if not bands` to
        `if len(bands) < 2`; docs/1707 found that a count guard still lets a
        SINGLE band written twice -- ("B1 1", "B1 1") -- certify a fix
        (measured in-memory: promote returned an entry, is_certified flipped
        True).  Since len(set(bands)) <= len(bands) always, requiring >= 2
        DISTINCT bands rejects strictly MORE than the count guard, so this is
        a STRICTENING with no previously-passing path re-opened.  All five
        registered entries already carry 3-5 mutually distinct bands, so no
        default library output changes.  promote() has zero callers outside
        tests.  Agent-side code must never call this (contract lock K5).
        """
        if not provenance_docs:
            raise ValueError(f"refuse to promote {fix}: no provenance docs "
                             "(external certification required)")
        distinct = len(set(bands))
        if distinct < 2:
            raise ValueError(f"refuse to promote {fix}: need at least two "
                             "distinct independent bands (hard rule 3), got "
                             f"{distinct} distinct of {len(bands)} labels")
        entry = LibraryEntry(fix=fix, provenance_docs=tuple(provenance_docs),
                             bands=tuple(bands), certified_by=certified_by,
                             device=device)
        self.register(entry)
        self.nominations = [n for n in self.nominations if n.fix != fix]
        return entry


def default_mech_library() -> CertifiedLibrary:
    """The MechAgent-device library as of docs/1657/1659 (v1/v2/v3 line)."""
    lib = CertifiedLibrary()
    lib.register(LibraryEntry(
        fix="coverage_explore",
        provenance_docs=("docs/1636", "docs/1637", "docs/1638", "docs/1639"),
        # docs/1690 CORRECTION: these labels previously read
        # 'U 7100000','V 7150000','W 7100000b','X 7150000b' -- U/V carried the
        # WRONG numbers (they are the confirmation bands' values) and W/X used a
        # bogus 'b' suffix to look like two further bands. The real ranges, read
        # from the cited products, are below. audit() only checks non-emptiness,
        # so the error passed every existing gate; docs/1690 adds a numeric
        # cross-check lock against the products themselves.
        bands=("U 7000000-7000059", "V 7050000-7050059",
               "W 7100000-7100059", "X 7150000-7150059"),
        certified_by="D-2026-11-17-04①",
        device="MechAgent/make_world",
    ))
    lib.register(LibraryEntry(
        fix="advance_sim",
        provenance_docs=("docs/1615", "docs/1616", "docs/1652", "docs/1653"),
        # docs/1690: J2/K2 verified against results/rsi_v2_1652.json
        bands=("docs/1615 lookahead arms (six locks)",
               "J2 7800000-7800059", "K2 7850000-7850059"),
        certified_by="docs/1615/1616 six locks + D-2026-11-17-05",
        device="MechAgent/make_world",
    ))
    return lib


def default_invariant_library() -> CertifiedLibrary:
    """docs/1681: the InvariantChainAgent-device library.

    V-A (out_energy_guard) was adopted in docs/1630 on four independent bands
    (discovery J/K in 1624, confirmation N/O in 1630) with zero regressions, and
    its margin was swept in docs/1625 (7/8 tiers significant; 10.0 is the unique
    zero-regression AND neighbour-stable AND near-peak tier). It was adopted as a
    component but had never been registered in any certified library, so no RSI
    host could self-adopt it. Registered here with its real provenance.
    """
    lib = CertifiedLibrary()
    lib.register(LibraryEntry(
        fix="out_energy_guard",
        provenance_docs=("docs/1624", "docs/1625", "docs/1627", "docs/1630"),
        bands=("J 6100000-6100199", "K 6150000-6150199",
               "N 6700000-6700199", "O 6750000-6750199"),
        certified_by="D-2026-11-17-03②",
        device="InvariantChainAgent/make_world",
    ))
    return lib


def default_curiosity_library() -> CertifiedLibrary:
    """The CuriosityAgent-device library as of docs/1665."""
    lib = CertifiedLibrary()
    lib.register(LibraryEntry(
        fix="harvest_first",
        provenance_docs=("docs/1022", "docs/1023"),
        # docs/1692: prose bands replaced by checkable labels. Each offset was
        # read from the cited per-band artifact's own `offset` field
        # (hf_adop1022_fiveband.json lists the five artifacts). The five band
        # sums in the old prose label were CORRECT; only the format was
        # un-checkable. This device uses offsets, not flat seed ranges.
        bands=("off0", "off3700000", "off3800000", "off3900000", "off4100000"),
        certified_by="docs/1211/1212 (D-2026-11-12-04 closure)",
        device="CuriosityAgent/perturbed_world",
    ))
    # docs/1685: the KB trigger is the OTHER half of the main-line recommended
    # baseline v0.16 (AGENTS.md hard rule 1). It was adopted on three bands in
    # docs/1046 and verified in docs/1230/1231, but had never been registered in
    # a certified library, so no RSI host could self-adopt it (docs/1666 s4).
    lib.register(LibraryEntry(
        fix="memory_reset_trigger",
        # docs/1692: the three measurement bands come from 1039 (main),
        # 1043 (blind) and 1045 (third arbitration); 1046 is the pooled verdict
        # and 1230/1231 are adoption VERIFICATION (C0 anchors + default-branch
        # zero-fire), NOT a fourth measurement band.
        provenance_docs=("docs/1039", "docs/1043", "docs/1045", "docs/1046",
                         "docs/1230", "docs/1231"),
        # band parameters of multitrig1039_device.phase_seed(seed, phase, band,
        # stride=600); actual seed = band + phase*600 + s. Document-level
        # evidence (the three products store no flat `bands` field) -- weaker
        # than product-level and declared as such in docs/1692.
        bands=("band2177200", "band5100000", "band5150000", "band2188000"),
        certified_by=("D-2026-11-14-01 (delegated self-adoption) + docs/1230 "
                      "prereg + docs/1231 A1_adoption_holds"),
        device="CuriosityAgent+TriggerAgent/transfer_world",
    ))
    return lib
