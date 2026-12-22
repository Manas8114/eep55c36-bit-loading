import itertools
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(ROOT))

from run_all import GAP, BMAX, gain_from_estimate, make_gain_profiles
from src.baseline import allocate_scan
from src.modified import allocate_heap, allocate_list_scan
from src.threshold import allocate_threshold


def test_scan_heap_list_and_bruteforce_small_instance():
    rng = np.random.default_rng(42)
    for _ in range(12):
        g = np.exp(rng.uniform(-2, 2, 4))
        budget = float(rng.uniform(0, 40))
        scan = allocate_scan(g, budget, GAP, bmax=3)
        heap = allocate_heap(g, budget, GAP, bmax=3)
        listing = allocate_list_scan(g, budget, GAP, bmax=3)
        assert np.array_equal(scan.bits, heap.bits)
        assert np.array_equal(scan.bits, listing.bits)
        assert scan.energy_used <= budget + 1e-10
        feasible = []
        for bits in itertools.product(range(4), repeat=4):
            e = sum((GAP / g[i]) * (2 ** bits[i] - 1) for i in range(4))
            if e <= budget + 1e-10:
                feasible.append(sum(bits))
        assert int(scan.bits.sum()) == max(feasible)


def test_tiny_and_large_budget_boundaries_and_ties():
    g = np.array([1.0, 1.0, 1.0, 2.0])
    for budget in (0.0, 1e-12, 1.0, 1e12):
        a = allocate_scan(g, budget, 1.0, 4)
        b = allocate_heap(g, budget, 1.0, 4)
        assert np.array_equal(a.bits, b.bits)
        assert a.energy_used <= budget + 1e-9
    assert np.array_equal(allocate_scan(np.ones(8), 3.0, 1.0, 4).bits,
                          allocate_heap(np.ones(8), 3.0, 1.0, 4).bits)


def test_invalid_inputs_are_rejected():
    for gain in (np.array([0.0, 1.0]), np.array([np.nan, 1.0]), np.array([-1.0])):
        try:
            allocate_heap(gain, 1.0)
        except ValueError:
            pass
        else:
            raise AssertionError("invalid gain accepted")


def test_gain_debias_is_finite_and_positive():
    result = gain_from_estimate(np.array([1 + 1j, .1 + .2j]), np.array([.1] * 5), 5)
    assert result.shape == (2,)
    assert np.isfinite(result).all()
    assert np.all(result > 0)


def test_predictor_has_no_future_frame_leakage():
    rng = np.random.default_rng(7)
    h = (rng.normal(size=(80, 1024)) + 1j * rng.normal(size=(80, 1024))).astype(np.complex64)
    snr = np.full((80, 32), 10.0)
    rec1 = {"channel_ant0": h.copy(), "snr": snr}
    rec2 = {"channel_ant0": h.copy(), "snr": snr}
    rec2["channel_ant0"][50:] *= 100.0
    config = {"warmup_frames": 20, "history_windows": [5, 20, 50], "ewma_alphas": [.1, .3]}
    p1 = make_gain_profiles(rec1, config, shift_threshold=None)[0]
    p2 = make_gain_profiles(rec2, config, shift_threshold=None)[0]
    for name in p1:
        assert np.allclose(p1[name][49], p2[name][49], equal_nan=True)
        assert np.allclose(p1[name][50], p2[name][50], equal_nan=True)


def test_real_record_crc_and_tensor_schema_smoke():
    from itertools import islice
    from dataset_loader import iter_frames
    path = REPO / "data" / "dichasus" / "dichasus-0c53.tfrecords"
    records = list(islice(iter_frames(path, "dichasus-0c53"), 2))
    assert len(records) == 2
    assert records[0]["csi_ri"].shape == (32, 1024, 2)
    assert records[0]["channel"].shape == (32, 1024)
    assert records[0]["snr"].shape == (32,)


def test_campaign_assumption_is_single_campaign():
    import json
    cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    assert "single_campaign" in cfg["campaign_id"]
    assert len(cfg["recording_roles"]["test"]) == 7
