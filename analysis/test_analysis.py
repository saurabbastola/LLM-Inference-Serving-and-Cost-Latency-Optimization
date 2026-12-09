import numpy as np
from scipy.stats import lognorm

from cache_sensitivity import sweep
from latency_distributions import lognormal_p99
from pareto_scaling import pareto_mask, parse_report


def test_lognormal_p99_recovers_true_quantile():
    dist = lognorm(s=0.4, scale=1000)
    assert abs(lognormal_p99(dist.ppf(0.5), dist.ppf(0.95)) - dist.ppf(0.99)) < 1e-6


def test_pareto_mask():
    cost = np.array([1, 2, 3, 2])
    lat = np.array([3, 2, 1, 3])
    assert pareto_mask(cost, lat).tolist() == [True, True, True, False]


def test_sweep_counts():
    sim = np.array([0.99, 0.95, 0.90, 0.80])
    y = np.array([1, 0, 1, 0])
    r = sweep(sim, y, np.array([0.92])).iloc[0]
    assert r["hit_rate"] == 0.5 and r["false_hit_rate"] == 0.5 and r["recall"] == 0.5 and r["fpr"] == 0.5


def test_report_parses_all_eight_configs():
    df = parse_report()
    assert len(df) == 8 and set(df["precision"]) == {"baseline", "int8"}
