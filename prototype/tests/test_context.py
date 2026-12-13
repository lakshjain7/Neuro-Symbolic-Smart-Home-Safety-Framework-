import numpy as np
import pandas as pd

from nsg import context as cx


def test_kernel_is_circular_and_symmetric():
    K = cx.circular_kernel(48, 1.0)
    assert np.allclose(K, K.T)
    assert K[0, 47] > K[0, 24]          # 00:15 is next to 23:45, far from noon
    assert np.allclose(np.diag(K), 1.0)


def test_unseen_combination_has_finite_surprise():
    m = cx.ContextModel(3).fit([12.0] * 50, np.zeros((50, 3), int))
    s = m.surprise([12.0], np.array([[1, 1, 1]]))
    assert np.isfinite(s).all() and s[0] > m.surprise([12.0], np.zeros((1, 3), int))[0]


def test_night_combination_more_surprising_than_day():
    hour, st = cx.simulate_household(30, seed=1)
    m = cx.ContextModel(3, bandwidth_h=1.0).fit(hour, st)
    combo = np.array([[1, 1, 0]])        # light + fan
    assert m.surprise([3.0], combo)[0] > m.surprise([14.0], combo)[0] + 1.0


def test_global_model_ignores_hour():
    hour, st = cx.simulate_household(10, seed=2)
    g = cx.GlobalModel(3).fit(hour, st)
    c = np.array([[1, 1, 0]])
    assert np.isclose(g.surprise([3.0], c)[0], g.surprise([14.0], c)[0])


def test_flag_requires_min_run():
    hour, st = cx.simulate_household(10, seed=3)
    m = cx.ContextModel(3).fit(hour, st)
    m.threshold_ = 5.0
    h = np.array([3.0] * 6)
    one = np.zeros((6, 3), int)
    one[2] = [1, 1, 0]
    assert not m.flag(h, one, min_run=3).any()


def test_device_class():
    assert cx.device_class(5.0, 0.55) == cx.CLASS_SMPS
    assert cx.device_class(226.0, 0.76) == cx.CLASS_MOTOR
    assert cx.device_class(1500.0, 1.0) == cx.CLASS_RESISTIVE
    assert cx.device_class(85.0, 0.98) == cx.CLASS_RESISTIVE   # AMPds2 B2E fell in the old 50-100 W gap
