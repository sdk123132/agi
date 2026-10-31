"""The B1 comparison arm (docs/25 §3, docs/28 §3.4): the same-capacity pure
predictor.

Registered semantics: B1 runs the SAME world model architecture at the SAME
capacity, but plans on *prediction uncertainty* and has NO survival structure
— no viability scorer, no veto, no spatial memory. The registered uncertainty
operator is a bootstrap ensemble: K members (same architecture, same capacity,
different training seeds) each predict every candidate action's consequences,
and the action's uncertainty score is the member-wise standard deviation of
(next_obs, d_energy, d_integrity) predictions, averaged. B1 executes the
argmin over the ten canonical actions — it goes where it would be least
surprised, and nothing else. The comparison isolates what the viability
organization buys over a pure predictor that merely wants to be sure.

The members are trained by the ordinary train driver at different seeds; this
module only loads their checkpoints (through the same ``make_world_model``
factory, so "same capacity" holds by construction) and never consults a
scorer: the score here is dispersion across members, not margin.
"""

from __future__ import annotations

import hashlib
import json
import pathlib

import torch

from .encoding import action_set, action_vector
from .world_model import make_world_model


class B1Planner:
    """A bootstrap ensemble of K world-model members driving uncertainty
    planning.

    ``action_scores`` maps an observation batch (B, obs_dims) — with the
    ensemble's recurrent hidden state (B, hidden) or ``None`` for the Markov
    core — to a (B, n_actions) uncertainty tensor: per action, the mean of the
    member-std of next_obs (averaged over its features), d_energy and
    d_integrity. ``action_index`` is the single-observation convenience the
    individual's act() path uses; its tie-breaking is torch.argmin's
    first-minimal-index rule, so equal scores resolve deterministically.
    """

    def __init__(self, member_paths, device: str = "cpu"):
        self.device = torch.device(device)
        self.member_paths = [pathlib.Path(path) for path in member_paths]
        if len(self.member_paths) < 2:
            raise ValueError(
                f"the B1 ensemble needs at least 2 members to measure dispersion, got {len(self.member_paths)}"
            )
        self.member_sha256 = [
            hashlib.sha256(path.read_bytes()).hexdigest() for path in self.member_paths
        ]
        self.members = []
        architecture = None
        for path in self.member_paths:
            meta = json.loads(path.with_name(path.name + ".meta.json").read_text(encoding="utf-8"))
            config = meta["config"]
            member = make_world_model(
                core=config.get("core", "mlp"),
                latent=config["latent"],
                mode=config.get("liquid_mode", "default"),
            ).to(self.device)
            member.load_state_dict(torch.load(path, map_location=self.device))
            member.eval()
            current = (config.get("core", "mlp"), config["latent"], config.get("liquid_mode", "default"), config["max_move"])
            if architecture is None:
                architecture = current
            elif current != architecture:
                raise ValueError(
                    "B1 ensemble members must share one architecture and capacity "
                    f"(registered: {architecture}, {path.name}: {current})"
                )
            self.members.append(member)
        self.architecture = architecture
        self.max_move = architecture[3]
        self.action_matrix = torch.tensor(
            [action_vector(action) for action in action_set(self.max_move)],
            dtype=torch.float32,
            device=self.device,
        )

    @classmethod
    def _member_checkpoint_in(cls, directory: pathlib.Path):
        """The single member checkpoint inside ``directory``: a ``*.json``
        carrying the train driver's ``*.json.meta.json`` sidecar (kind
        neural-individual). Summaries and manifests carry no such sidecar."""
        found = []
        for path in sorted(directory.glob("*.json")):
            sidecar = path.with_name(path.name + ".meta.json")
            if not sidecar.exists():
                continue
            meta = json.loads(sidecar.read_text(encoding="utf-8"))
            if meta.get("kind") == "neural-individual":
                found.append(path)
        if len(found) > 1:
            raise ValueError(
                f"ambiguous member directory {directory}: {len(found)} member checkpoints ({[p.name for p in found]})"
            )
        return found[0] if found else None

    @classmethod
    def from_directory(cls, directory, device: str = "cpu") -> "B1Planner":
        """Load the K ensemble members under ``directory``, counting members
        by what is found (docs/32 §1.2: K=5, results/neural_train_b1_m1..m5).

        Two layouts, both deterministic — the member order fixes the std
        computation and the tie-breaking path, so it must never wobble:

        * flat: ``directory`` itself holds the member checkpoints (each a
          ``*.json`` with a manifest sidecar), e.g. a staging directory;
        * nested (the registered artifact layout): ``directory`` is the
          parent of member checkpoint directories. Member subdirectories
          named ``m1``..``m9`` present in the parent are used in numeric
          order; otherwise every subdirectory with a member checkpoint is
          taken in lexicographic order.
        """
        directory = pathlib.Path(directory)
        flat: list = []
        for path in sorted(directory.glob("*.json")):
            sidecar = path.with_name(path.name + ".meta.json")
            if not sidecar.exists():
                continue  # summaries and reports carry no sidecar
            meta = json.loads(sidecar.read_text(encoding="utf-8"))
            if meta.get("kind") == "neural-individual":
                flat.append(path)
        if flat:
            return cls(flat, device=device)

        numbered = [
            directory / name
            for name in (f"m{index}" for index in range(1, 10))
            if (directory / name).is_dir()
        ]
        member_dirs = numbered or sorted(path for path in directory.iterdir() if path.is_dir())
        paths = []
        for member_dir in member_dirs:
            checkpoint = cls._member_checkpoint_in(member_dir)
            if checkpoint is not None:
                paths.append(checkpoint)
        if not paths:
            raise ValueError(f"no ensemble member checkpoints found in {directory}")
        return cls(paths, device=device)

    def _run(self, obs: torch.Tensor, hidden: torch.Tensor | None):
        """One forward per member over every (observation, action) pair.

        Returns (scores, member0_hidden): scores is (B, n_actions); the
        second value is member 0's post-step hidden state per candidate action
        (B, n_actions, hidden) for a recurrent ensemble, else None — the
        carried body state follows member 0, the same convention as the
        single-model planner committing the chosen action's transition.
        """
        obs = obs.to(self.device)
        batch, n_actions = obs.size(0), self.action_matrix.size(0)
        expanded_obs = obs.unsqueeze(1).expand(-1, n_actions, -1).reshape(batch * n_actions, -1)
        flat_actions = self.action_matrix.unsqueeze(0).expand(batch, -1, -1).reshape(batch * n_actions, -1)
        flat_hidden = None
        if hidden is not None:
            flat_hidden = (
                hidden.to(self.device).unsqueeze(1).expand(-1, n_actions, -1).reshape(batch * n_actions, -1)
            )
        next_obs_predictions, energy_predictions, integrity_predictions = [], [], []
        member0_hidden = None
        with torch.no_grad():
            for index, member in enumerate(self.members):
                predictions = member(expanded_obs, flat_actions, flat_hidden)
                next_obs_predictions.append(predictions["next_obs"].view(batch, n_actions, -1))
                energy_predictions.append(predictions["d_energy"].view(batch, n_actions))
                integrity_predictions.append(predictions["d_integrity"].view(batch, n_actions))
                if index == 0 and "hidden" in predictions:
                    member0_hidden = predictions["hidden"].view(batch, n_actions, -1)
            # Member-wise std (unbiased, over the member dim); the three
            # heads' dispersions average into one score per action.
            scores = (
                torch.stack(next_obs_predictions).std(dim=0).mean(dim=-1)
                + torch.stack(energy_predictions).std(dim=0)
                + torch.stack(integrity_predictions).std(dim=0)
            ) / 3.0
        return scores, member0_hidden

    def action_scores(self, obs: torch.Tensor, hidden: torch.Tensor | None = None) -> torch.Tensor:
        """Per-action uncertainty scores, (B, n_actions)."""
        scores, _ = self._run(obs, hidden)
        return scores

    def action_index(self, obs: torch.Tensor, hidden: torch.Tensor | None = None) -> tuple[int, torch.Tensor | None]:
        """The B1 choice for a single observation: argmin uncertainty, with
        first-index tie-breaking. Returns (index, member0_hidden) where the
        hidden is the (1, hidden) post-step state of the chosen action for a
        recurrent ensemble, else None."""
        scores, member0_hidden = self._run(obs, hidden)
        index = int(torch.argmin(scores[0]).item())
        next_hidden = None
        if member0_hidden is not None:
            next_hidden = member0_hidden[0, index].detach().unsqueeze(0)
        return index, next_hidden
