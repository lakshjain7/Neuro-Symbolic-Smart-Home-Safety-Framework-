"""Neuro-symbolic spatio-temporal graph transformer for masked-reading anomaly scoring.

Tokens: one per (time step, device) holding three readings (p, v, i), plus the hour of day.
Each layer has two attention blocks:
  temporal  every device attends over its own last W steps              (what is this device's habit?)
  spatial   at every step devices attend to each other, but only along ALLOWED EDGES of a graph
            = same-circuit pairs (symbolic: they share one supply) + edges learned by the relation learner
Training: at the last step hide some devices' readings (all three, or one) and predict them as a Gaussian
(mean, log-variance). Score = negative log-likelihood of what was really measured, i.e. surprise = -ln P.
  all three hidden  -> "is this device's behaviour plausible now?"  (habit, hour, neighbours)
  one hidden        -> "do the readings agree?"  (p vs v*i, v vs neighbours' v)
"""
from __future__ import annotations

import math
from typing import Optional

import numpy as np
import torch
import torch.nn as nn

CH = 3


class Block(nn.Module):
    def __init__(self, d, heads, spatial: bool, use_temporal: bool = True):
        super().__init__()
        self.t = nn.MultiheadAttention(d, heads, batch_first=True)
        self.s = nn.MultiheadAttention(d, heads, batch_first=True) if spatial else None
        self.n1, self.n2, self.n3 = nn.LayerNorm(d), nn.LayerNorm(d), nn.LayerNorm(d)
        self.ff = nn.Sequential(nn.Linear(d, 2 * d), nn.GELU(), nn.Linear(2 * d, d))

    def forward(self, x, edge_block):                      # x [B,W,N,d]; edge_block [N,N] bool, True = blocked
        B, W, N, d = x.shape
        a = self.n1(x).permute(0, 2, 1, 3).reshape(B * N, W, d)
        x = x + self.t(a, a, a, need_weights=False)[0].reshape(B, N, W, d).permute(0, 2, 1, 3)
        if self.s is not None:
            a = self.n2(x).reshape(B * W, N, d)
            x = x + self.s(a, a, a, attn_mask=edge_block, need_weights=False)[0].reshape(B, W, N, d)
        return x + self.ff(self.n3(x))


class GraphTransformer(nn.Module):
    def __init__(self, n_nodes: int, window: int, edge_block: np.ndarray, d: int = 48, heads: int = 4, layers: int = 2,
                 spatial: bool = True, use_hour: bool = True):
        super().__init__()
        self.N, self.W, self.use_hour = n_nodes, window, use_hour
        self.register_buffer("edge_block", torch.as_tensor(edge_block, dtype=torch.bool))
        self.inp = nn.Linear(CH * 2 + 2, d)
        self.node = nn.Embedding(n_nodes, d); self.pos = nn.Embedding(window, d)
        self.blocks = nn.ModuleList([Block(d, heads, spatial) for _ in range(layers)])
        self.out = nn.Linear(d, CH * 2)

    def forward(self, vals, mask, hour):
        """vals [B,W,N,3] floats, mask [B,W,N,3] 1 = hidden, hour [B,W] in hours. Returns mean, logvar at the last step [B,N,3]."""
        B, W, N, _ = vals.shape
        ang = hour / 24.0 * 2 * math.pi
        hf = torch.stack([torch.sin(ang), torch.cos(ang)], -1)
        if not self.use_hour:
            hf = hf * 0
        x = torch.cat([vals * (1 - mask), mask, hf[:, :, None, :].expand(B, W, N, 2)], -1)
        x = self.inp(x) + self.node.weight[None, None] + self.pos.weight[None, :, None]
        for b in self.blocks:
            x = b(x, self.edge_block)
        o = self.out(x[:, -1])
        return o[..., :CH], o[..., CH:].clamp(-8, 4)


def nll(mean, logvar, target):
    return 0.5 * (logvar + (target - mean) ** 2 / torch.exp(logvar)) + 0.5 * math.log(2 * math.pi)


def features(P, V, I, stats=None):
    """Scale readings per device so a device that is ON reads p~1, i~1, and v~0."""
    if stats is None:
        stats = (np.percentile(P, 99.5, 0) + 1e-3, np.percentile(I, 99.5, 0) + 1e-3)
    p = P / stats[0]; i = I / stats[1]; v = (V - 232.0) / 2.0
    return np.stack([p, v, i], -1).astype(np.float32), stats


def make_windows(F, hour, idx, W):
    ar = idx[:, None] + np.arange(-W + 1, 1)[None]
    return F[ar], hour[ar]


def train(F, hour, edge_block, steps_lo, steps_hi, window=10, epochs=6, seed=0, batch=256, lr=2e-3, **kw):
    torch.manual_seed(seed); rng = np.random.default_rng(seed)
    m = GraphTransformer(F.shape[1], window, edge_block, **kw)
    opt = torch.optim.AdamW(m.parameters(), lr=lr)
    idx_all = np.arange(steps_lo + window, steps_hi)
    for ep in range(epochs):
        rng.shuffle(idx_all); tot = 0.0; nb = 0
        for k in range(0, len(idx_all), batch):
            idx = idx_all[k:k + batch]
            w, h = make_windows(F, hour, idx, window)
            vals = torch.as_tensor(w); hh = torch.as_tensor(h, dtype=torch.float32)
            B, N = len(idx), F.shape[1]
            hide = rng.random((B, N)) < 0.2                       # which devices are hidden at the last step
            single = rng.random((B, N)) < 0.5                     # hidden entirely, or only one channel
            ch = rng.integers(0, CH, (B, N))
            mk = np.zeros((B, window, N, CH), np.float32)
            allm = hide & ~single
            mk[:, -1] = allm[..., None] * 1.0
            one = hide & single
            for c in range(CH):
                mk[:, -1, :, c] = np.maximum(mk[:, -1, :, c], (one & (ch == c)).astype(np.float32))
            mk = torch.as_tensor(mk)
            if not mk[:, -1].any():
                continue
            mean, lv = m(vals, mk, hh)
            loss = (nll(mean, lv, vals[:, -1]) * mk[:, -1]).sum() / mk[:, -1].sum()
            opt.zero_grad(); loss.backward(); nn.utils.clip_grad_norm_(m.parameters(), 1.0); opt.step()
            tot += float(loss); nb += 1
        print(f"  epoch {ep + 1}/{epochs} masked-reading NLL {tot / max(nb, 1):.3f}", flush=True)
    return m


@torch.no_grad()
def score(m, F, hour, idx, window=10, batch=2048):
    """Surprise per (step, device, pass). Passes: 0 = all three hidden, 1..3 = one channel hidden. Returns [len(idx), N, 4]."""
    m.eval(); N = F.shape[1]; out = np.zeros((len(idx), N, 4), np.float32)
    for k in range(0, len(idx), batch // 8):
        ii = idx[k:k + batch // 8]
        w, h = make_windows(F, hour, ii, window)
        vals = torch.as_tensor(w); hh = torch.as_tensor(h, dtype=torch.float32); B = len(ii)
        for n in range(N):
            for p in range(4):
                mk = torch.zeros(B, window, N, CH)
                if p == 0:
                    mk[:, -1, n, :] = 1
                else:
                    mk[:, -1, n, p - 1] = 1
                mean, lv = m(vals, mk, hh)
                e = nll(mean[:, n], lv[:, n], vals[:, -1, n])
                out[k:k + B, n, p] = (e.sum(-1) if p == 0 else e[:, p - 1]).numpy()
    return out
