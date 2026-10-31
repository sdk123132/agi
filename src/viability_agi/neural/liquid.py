"""Liquid (closed-form continuous-time) dynamics core for the neural individual.

User-directed addition (2026-10-30): the liquid time-constant family fits this
project on three levels —

1. *Mechanism*: the LTC neuron ODE is a leaky relaxation toward an equilibrium
   with an input-adaptive time constant — that is the mathematical shape of
   homeostasis itself, which is exactly what our world model must predict.
2. *Provenance*: the wiring inspiration (C. elegans) and the headline result
   (19-neuron "auditable autonomy", Lechner et al., Nature MI 2020) share this
   project's auditable-individual ethos.
3. *Engineering*: the closed-form cell is pure PyTorch — no cuDNN RNN path,
   which is broken on this build's sm_70 target.

Implementation faithful to ``ncps.torch.CfCCell`` (Apache-2.0, © 2022 Mathias
Lechner & Ramin Hasani), modes ``default`` and ``pure``, simplified: no
backbone MLP, no sparsity mask, no wiring. Reference: Closed-form
continuous-time neural networks, arXiv:2106.13898 (Hasani, Lechner et al.).
"""

from __future__ import annotations

import torch
from torch import nn


class LiquidCell(nn.Module):
    """One step of the closed-form continuous-time cell.

    ``default`` — gated interpolation between two tanh branches with an
    input-dependent, timespan-scaled mixing coefficient:
        t = σ(time_a·Δt + time_b);  h' = ff1·(1−t) + t·ff2
    ``pure`` — the closed-form solution of the LTC neuron ODE with per-neuron
    equilibrium A and time constant w_τ:
        h' = −A·exp(−Δt·(|w_τ| + |ff1|))·ff1 + A
    """

    def __init__(self, input_size: int, hidden_size: int, mode: str = "default"):
        super().__init__()
        if mode not in ("default", "pure", "no_gate"):
            raise ValueError(f"unknown liquid mode: {mode!r}")
        self.input_size = input_size
        self.hidden_size = hidden_size
        self.mode = mode
        self.ff1 = nn.Linear(input_size + hidden_size, hidden_size)
        if mode == "pure":
            self.w_tau = nn.Parameter(torch.zeros(1, hidden_size))
            self.A = nn.Parameter(torch.ones(1, hidden_size))
        else:
            self.ff2 = nn.Linear(input_size + hidden_size, hidden_size)
            self.time_a = nn.Linear(input_size + hidden_size, hidden_size)
            self.time_b = nn.Linear(input_size + hidden_size, hidden_size)
        self.tanh = nn.Tanh()
        self.sigmoid = nn.Sigmoid()
        for w in self.parameters():
            if w.dim() == 2 and w.requires_grad:
                nn.init.xavier_uniform_(w)

    def forward(self, x: torch.Tensor, hx: torch.Tensor, timespan: float | torch.Tensor = 1.0):
        """x: (B, input_size); hx: (B, hidden). Returns (h', h')."""
        joined = torch.cat([x, hx], dim=-1)
        ff1 = self.ff1(joined)
        if self.mode == "pure":
            if not torch.is_tensor(timespan):
                timespan = torch.tensor(float(timespan), device=x.device)
            new_hidden = (
                -self.A
                * torch.exp(-timespan * (torch.abs(self.w_tau) + torch.abs(ff1)))
                * ff1
                + self.A
            )
        else:
            ff2 = self.ff2(joined)
            ff1 = self.tanh(ff1)
            ff2 = self.tanh(ff2)
            t_a = self.time_a(joined)
            t_b = self.time_b(joined)
            t_interp = self.sigmoid(t_a * timespan + t_b)
            if self.mode == "no_gate":
                new_hidden = ff1 + t_interp * ff2
            else:
                new_hidden = ff1 * (1.0 - t_interp) + t_interp * ff2
        return new_hidden, new_hidden
