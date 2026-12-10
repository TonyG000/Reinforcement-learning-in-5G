#!/usr/bin/env python3
"""bc_model.py — tiny MLP for the behavior-cloned UPF policy, shared by the trainer
(train_bc.py) and the policy server. Maps the 7-dim UPF observation to a single
action a0 in [0,1] (non-GBR MBR knob). Saved/loaded as a plain torch state_dict so
it does not depend on stable-baselines3 internals."""
from __future__ import annotations
import numpy as np
import torch
import torch.nn as nn

OBS_DIM = 8


class BCPolicy(nn.Module):
    def __init__(self, obs_dim: int = OBS_DIM, hidden: int = 128):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(obs_dim, hidden), nn.ReLU(),
            nn.Linear(hidden, hidden), nn.ReLU(),
            nn.Linear(hidden, 1), nn.Sigmoid(),     # action a0 in [0,1]
        )

    def forward(self, x):
        return self.net(x)

    @torch.no_grad()
    def predict(self, obs, deterministic: bool = True):
        """SB3-compatible signature so the policy server can call it the same way."""
        x = torch.as_tensor(np.asarray(obs, dtype=np.float32)).reshape(1, -1)
        a0 = float(self.net(x).item())
        return np.array([a0], dtype=np.float32), None


def load_bc(path: str) -> "BCPolicy":
    m = BCPolicy()
    m.load_state_dict(torch.load(path, map_location="cpu"))
    m.eval()
    return m
