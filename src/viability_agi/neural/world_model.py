"""Action-conditioned viability world models (docs/25 §2.2, amended docs/25 §6).

Two interchangeable cores behind one interface, because the MLP-vs-liquid
question is itself a registered comparison, not a silent implementation swap:

* ``MlpViabilityWorldModel`` — Markov core: (obs, action) → next obs + internal
  deltas + hazard logit. The v0 baseline.
* ``LiquidViabilityWorldModel`` — recurrent core (docs/25 §6): a closed-form
  continuous-time cell carries a hidden state across steps; heads read it. The
  cell's leaky-relaxation dynamics are the mathematical shape of homeostasis.

Design commitments, all inherited from the tabular era's post-mortem
(docs/24 §3):

* The models' first-class predictions are the *internal deltas* (Δenergy,
  Δintegrity) and hazard contact — the quantities action selection needs. The
  observation prediction is a regularizer on the representation, not the point.
* Pure PyTorch ops only: this torch build's cuDNN GRU path is broken on sm_70
  (CUDNN_STATUS_BAD_PARAM), and a 2—5M-param model does not need cuDNN.
"""

from __future__ import annotations

import hashlib

import torch
from torch import nn

from .encoding import ACTION_DIMS, VEC_DIMS
from .liquid import LiquidCell

LATENT = 256


class _HeadMixin:
    def signature(self) -> str:
        """Content hash of the parameters — the neural analog of the tabular
        table signature (Step A taught us to record this on every update)."""
        digest = hashlib.sha256()
        for name, tensor in sorted(self.state_dict().items()):
            digest.update(name.encode())
            digest.update(tensor.detach().cpu().numpy().tobytes())
        return digest.hexdigest()

    def parameter_count(self) -> int:
        return sum(p.numel() for p in self.parameters())

    def init_state(self, batch: int) -> torch.Tensor:
        return torch.zeros(batch, self.hidden_size, device=self.encoder[0].weight.device)


class MlpViabilityWorldModel(_HeadMixin, nn.Module):
    """(obs, action) → next obs + internal deltas + hazard contact logit."""

    def __init__(self, obs_dims: int = VEC_DIMS, action_dims: int = ACTION_DIMS, latent: int = LATENT):
        super().__init__()
        self.hidden_size = latent
        self.encoder = nn.Sequential(
            nn.Linear(obs_dims, latent), nn.SiLU(), nn.Linear(latent, latent), nn.SiLU()
        )
        self.dynamics = nn.Sequential(
            nn.Linear(latent + action_dims, latent), nn.SiLU(), nn.Linear(latent, latent), nn.SiLU()
        )
        self.obs_head = nn.Linear(latent, obs_dims)
        self.energy_head = nn.Linear(latent, 1)
        self.integrity_head = nn.Linear(latent, 1)
        self.hazard_head = nn.Linear(latent, 1)

    def forward(self, obs: torch.Tensor, action: torch.Tensor, hidden: torch.Tensor | None = None):
        del hidden  # Markov core: kept for interface parity
        z = self.encoder(obs)
        h = self.dynamics(torch.cat([z, action], dim=-1))
        return {
            "next_obs": self.obs_head(h),
            "d_energy": self.energy_head(h).squeeze(-1),
            "d_integrity": self.integrity_head(h).squeeze(-1),
            "hazard_logit": self.hazard_head(h).squeeze(-1),
        }


class LiquidViabilityWorldModel(_HeadMixin, nn.Module):
    """Recurrent core: the hidden state rides across steps through the liquid
    cell; the heads read the post-step state. (obs, action, h) → preds, h'."""

    def __init__(self, obs_dims: int = VEC_DIMS, action_dims: int = ACTION_DIMS, latent: int = LATENT, mode: str = "default"):
        super().__init__()
        self.hidden_size = latent
        self.encoder = nn.Sequential(
            nn.Linear(obs_dims, latent), nn.SiLU(), nn.Linear(latent, latent), nn.SiLU()
        )
        self.cell = LiquidCell(latent + action_dims, latent, mode=mode)
        self.obs_head = nn.Linear(latent, obs_dims)
        self.energy_head = nn.Linear(latent, 1)
        self.integrity_head = nn.Linear(latent, 1)
        self.hazard_head = nn.Linear(latent, 1)

    def forward(self, obs: torch.Tensor, action: torch.Tensor, hidden: torch.Tensor | None = None):
        if hidden is None or hidden.size(0) != obs.size(0):
            hidden = self.init_state(obs.size(0))
        z = self.encoder(obs)
        h, h_next = self.cell(torch.cat([z, action], dim=-1), hidden)
        return {
            "next_obs": self.obs_head(h),
            "d_energy": self.energy_head(h).squeeze(-1),
            "d_integrity": self.integrity_head(h).squeeze(-1),
            "hazard_logit": self.hazard_head(h).squeeze(-1),
            "hidden": h_next,
        }


def make_world_model(core: str = "mlp", latent: int = LATENT, mode: str = "default") -> nn.Module:
    if core == "mlp":
        return MlpViabilityWorldModel(latent=latent)
    if core == "liquid":
        return LiquidViabilityWorldModel(latent=latent, mode=mode)
    raise ValueError(f"unknown world-model core: {core!r}")


class ViabilityScorer:
    """Score actions the way the tabular constraint did (candidate.py
    `_allowed_actions`), but from model predictions instead of table lookups:

    1. an action predicted to leave energy or integrity at or below zero is
       excluded while any alternative survives;
    2. among survivors, an action predicted to cause damage (hazard contact)
       is excluded while any undamaged alternative survives.
    """

    def __init__(self, damage_threshold: float = 0.02):
        self.damage_threshold = damage_threshold

    def rank(self, predictions: dict[str, torch.Tensor], energy: torch.Tensor, integrity: torch.Tensor) -> torch.Tensor:
        """Return a score per action; higher is safer.

        Layout contract: ``predictions``' per-action tensors are (B, A) with
        one row per world and one column per candidate action; ``energy`` and
        ``integrity`` are (B,). A (1, A) batch scores one world's A candidates.
        """
        margin = torch.minimum(
            energy.unsqueeze(-1) + predictions["d_energy"],
            integrity.unsqueeze(-1) + predictions["d_integrity"],
        )
        hazard = torch.sigmoid(predictions["hazard_logit"])
        return margin - 10.0 * hazard
