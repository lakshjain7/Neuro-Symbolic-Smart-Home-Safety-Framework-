"""Graph transformer on ON/OFF states (real AMPds2). Same two-attention block as gtransformer, one channel:
hide the newest state of some devices and predict P(ON) from own history (temporal attention), the other devices'
newest states (spatial attention, optionally restricted to learned edges) and the hour of day."""
from __future__ import annotations
import math
import numpy as np
import torch
import torch.nn as nn
from .gtransformer import Block


class StateTransformer(nn.Module):
    def __init__(self, n_nodes, window, edge_block=None, d=32, heads=4, layers=2, spatial=True):
        super().__init__()
        self.N, self.W = n_nodes, window
        self.register_buffer("edge_block", None if edge_block is None else torch.as_tensor(edge_block, dtype=torch.bool))
        self.inp = nn.Linear(4, d)
        self.node = nn.Embedding(n_nodes, d); self.pos = nn.Embedding(window, d)
        self.blocks = nn.ModuleList([Block(d, heads, spatial) for _ in range(layers)])
        self.out = nn.Linear(d, 1)

    def forward(self, vals, mask, hour):                    # vals, mask [B,W,N]; hour [B,W]; returns logit [B,N] at the last step
        B, W, N = vals.shape
        ang = hour / 24.0 * 2 * math.pi
        hf = torch.stack([torch.sin(ang), torch.cos(ang)], -1)[:, :, None, :].expand(B, W, N, 2)
        x = torch.cat([(vals * (1 - mask))[..., None], mask[..., None], hf], -1)
        x = self.inp(x) + self.node.weight[None, None] + self.pos.weight[None, :, None]
        for b in self.blocks:
            x = b(x, self.edge_block)
        return self.out(x[:, -1])[..., 0]


def windows(X, hour, idx, W):
    ar = idx[:, None] + np.arange(-W + 1, 1)[None]
    return X[ar], hour[ar]


def make_mask(B, W, N, rng, p=0.25):
    hide = rng.random((B, N)) < p
    hide[~hide.any(1), rng.integers(0, N)] = True
    mk = np.zeros((B, W, N), np.float32); mk[:, -1] = hide
    return mk, hide


def train(X, hour, lo, hi, edge_block, window=12, epochs=3, batch=256, lr=2e-3, seed=0, spatial=True, d=32, per_epoch=40000):
    torch.manual_seed(seed); rng = np.random.default_rng(seed)
    m = StateTransformer(X.shape[1], window, edge_block, d=d, spatial=spatial)
    opt = torch.optim.AdamW(m.parameters(), lr=lr); idx_all = np.arange(lo + window, hi)
    bce = nn.BCEWithLogitsLoss(reduction="none")
    for ep in range(epochs):
        sub = rng.choice(idx_all, min(per_epoch, len(idx_all)), replace=False); tot = nb = 0
        for k in range(0, len(sub), batch):
            idx = sub[k:k + batch]; w, h = windows(X, hour, idx, window)
            mk, hide = make_mask(len(idx), window, X.shape[1], rng)
            logit = m(torch.as_tensor(w), torch.as_tensor(mk), torch.as_tensor(h, dtype=torch.float32))
            hm = torch.as_tensor(hide, dtype=torch.float32)
            loss = (bce(logit, torch.as_tensor(w[:, -1])) * hm).sum() / hm.sum()
            opt.zero_grad(); loss.backward(); nn.utils.clip_grad_norm_(m.parameters(), 1.0); opt.step(); tot += float(loss.detach()); nb += 1
        print(f"  epoch {ep + 1}/{epochs} masked-state NLL {tot / nb:.4f}", flush=True)
    return m


@torch.no_grad()
def predict(m, X, hour, idx, hide, window=12, batch=1024):
    """P(ON) at the newest step for the devices flagged in hide [len(idx), N]."""
    m.eval(); out = np.zeros(hide.shape, np.float32)
    for k in range(0, len(idx), batch):
        ii = idx[k:k + batch]; w, h = windows(X, hour, ii, window)
        mk = np.zeros(w.shape, np.float32); mk[:, -1] = hide[k:k + len(ii)]
        out[k:k + len(ii)] = torch.sigmoid(m(torch.as_tensor(w), torch.as_tensor(mk), torch.as_tensor(h, dtype=torch.float32))).numpy()
    return out
