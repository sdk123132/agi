"""Independent orchestration path for C5b B2 (does not import experiment driver)."""
from __future__ import annotations

from .c5b_b2_design import (
    ARMS,
    C5B_B2_WORLD_ORDER,
    VISIBILITIES,
    assemble_payload,
    make_design_world,
    mae,
    run_arm,
)
from .packet import descendant_packet


def _collect(name: str) -> dict:
    world = make_design_world(name)
    packet = descendant_packet()
    out = {}
    for visibility in VISIBILITIES:
        for arm in ARMS:
            result = run_arm(arm, visibility, packet, world)
            item = result.to_dict()
            item["world"] = name
            item["mae"] = mae(result.predictor, world.heldout_points)
            out[f"{arm}_{visibility}"] = item
    return out


def replicate() -> dict:
    return assemble_payload({name: _collect(name) for name in C5B_B2_WORLD_ORDER})