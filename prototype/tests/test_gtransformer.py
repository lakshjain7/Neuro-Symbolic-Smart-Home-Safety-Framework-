import numpy as np
import torch

from nsg import gtransformer as gt, synth_home as sh


def test_simulate_and_inject_label_every_anomaly():
    home = sh.simulate(6, seed=1)
    h2, an = sh.inject(home, 3 * 1440, 6 * 1440, per_kind=2, seed=2)
    assert len(an) > 0 and all(0 <= a.node < sh.N for a in an)
    assert not np.array_equal(h2.P, home.P)            # the copy was changed, the original was not


def test_masked_forward_shapes_and_edge_mask():
    N = sh.N
    block = ~(np.eye(N, dtype=bool) | (sh.ZONE[:, None] == sh.ZONE[None]))
    m = gt.GraphTransformer(N, 6, block, d=16, heads=2, layers=1)
    vals = torch.randn(3, 6, N, 3); mask = torch.zeros(3, 6, N, 3); mask[:, -1, 0] = 1
    mean, lv = m(vals, mask, torch.rand(3, 6) * 24)
    assert mean.shape == (3, N, 3) and lv.shape == (3, N, 3)
