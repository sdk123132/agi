from viability_agi.episodic_types import (
    BodyKey,
    EpisodeKey,
    EpisodicConfig,
    OutcomeType,
    RelationType,
    SourceRef,
)


def body() -> BodyKey:
    return BodyKey(
        stride_class=0,
        move_cost_band=1,
        passive_cost_band=1,
        interaction_radius_band=1,
    )


def key() -> EpisodeKey:
    return EpisodeKey(
        relation=RelationType.FORAGE,
        distance_band=1,
        sector_delta=0,
        body=body(),
        outcome=OutcomeType.ATE,
    )


def key_payload() -> dict[str, object]:
    return key().to_dict()


def source() -> SourceRef:
    return SourceRef(
        arm_id="a",
        life_id="life-1",
        segment_index=0,
        step=1,
        step_in_life=1,
        world_seed=7,
        source_log_id="episode-a",
        source_event_id=2,
        source_record_hash="a" * 64,
    )


def config() -> EpisodicConfig:
    return EpisodicConfig(
        distance_band_edges=(0.0, 2.0, 5.0),
        ttl_steps={
            RelationType.MOVE: 20,
            RelationType.FORAGE: 50,
            RelationType.DAMAGE: 100,
        },
        importance_decay_per_step=0.95,
        access_decay_per_step=0.9,
        access_credit_cap=3.0,
        dormant_below=0.2,
        top_k=3,
    )


def observation(
    *,
    position=(2.0, 2.0),
    resources=(),
    hazards=(),
    step=0,
    energy=70.0,
    integrity=100.0,
    alive=True,
):
    from viability_agi.environment import Observation

    return Observation(
        position=position,
        energy=energy,
        integrity=integrity,
        step=step,
        alive=alive,
        visible_resources=tuple(resources),
        visible_hazards=tuple(hazards),
    )
