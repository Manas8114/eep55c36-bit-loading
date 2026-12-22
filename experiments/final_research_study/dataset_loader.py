"""Lazy, source-preserving DICHASUS 0c5x TFRecord loader and validator."""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
PARSER_DIR = REPO / "experiments" / "real_calibration_0c5b"
if str(PARSER_DIR) not in sys.path:
    sys.path.insert(0, str(PARSER_DIR))
from tfrecord_reader import iter_records, parse_tensor

REQUIRED = ("csi", "snr", "cfo", "pos-gnss", "stddev-gnss", "time")


def spec_catalog(spec_path: Path) -> list[dict]:
    import json
    spec = json.loads(Path(spec_path).read_text(encoding="utf-8"))
    return [
        {
            "recording_id": Path(item["filename"]).stem,
            "source_description": item["description"],
            "spec_filename": item["filename"],
        }
        for item in spec["tfrecords"]
    ]


def iter_frames(path: Path, recording_id: str):
    """Yield parsed full CSI and metadata without concatenating file boundaries."""
    for frame_index, raw in enumerate(iter_records(path)):
        missing = [key for key in REQUIRED if key not in raw or raw[key] is None]
        if missing:
            raise ValueError(f"{recording_id} frame {frame_index}: missing fields {missing}")
        csi = parse_tensor(raw["csi"])
        if csi.shape != (32, 1024, 2):
            raise ValueError(f"{recording_id} frame {frame_index}: unexpected CSI shape {csi.shape}")
        if not np.isfinite(csi).all():
            raise ValueError(f"{recording_id} frame {frame_index}: non-finite CSI")
        snr = np.asarray(parse_tensor(raw["snr"]), dtype=np.float64)
        cfo = np.asarray(parse_tensor(raw["cfo"]), dtype=np.float64)
        pos = np.asarray(parse_tensor(raw["pos-gnss"]), dtype=np.float64)
        stddev = np.asarray(parse_tensor(raw["stddev-gnss"]), dtype=np.float64)
        time_s = float(np.asarray(raw["time"], dtype=np.float64).reshape(-1)[0])
        if snr.shape != (32,) or cfo.shape != (32,) or pos.shape != (3,) or stddev.shape != (3,):
            raise ValueError(f"{recording_id} frame {frame_index}: malformed metadata shapes")
        # Explicit complex representation; keep the original real/imag tensor available.
        channel = csi[..., 0].astype(np.float32) + 1j * csi[..., 1].astype(np.float32)
        yield {
            "recording_id": recording_id,
            "record_index": frame_index,
            "time_s": time_s,
            "csi_ri": csi,
            "channel": channel,
            "snr": snr,
            "cfo": cfo,
            "pos_gnss": pos,
            "stddev_gnss": stddev,
        }


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def decode_recording(path: Path, recording_id: str) -> dict:
    """Decode one recording into a per-file object; never join time across files."""
    frames = []
    all_ant_power = []
    for frame in iter_frames(path, recording_id):
        all_ant_power.append(float(np.mean(np.abs(frame["channel"]) ** 2)))
        frame["channel"] = frame["channel"][0].copy()
        frame.pop("csi_ri")
        frames.append(frame)
    if not frames:
        raise ValueError(f"{recording_id} contains no valid frames")
    times = np.asarray([f["time_s"] for f in frames], dtype=np.float64)
    order = np.argsort(times, kind="stable")
    channel = np.stack([frames[i]["channel"] for i in order]).astype(np.complex64)
    ordered = [frames[int(i)] for i in order]
    snr = np.stack([f["snr"] for f in ordered])
    cfo = np.stack([f["cfo"] for f in ordered])
    pos = np.stack([f["pos_gnss"] for f in ordered])
    stddev = np.stack([f["stddev_gnss"] for f in ordered])
    sorted_time = times[order]
    noise_proxy = np.mean(np.abs(channel) ** 2, axis=1) / np.maximum(10.0 ** (snr[:, 0] / 10.0), 1e-12)
    return {
        "recording_id": recording_id,
        "path": str(path),
        "source_bytes": path.stat().st_size,
        "sha256": sha256_file(path),
        "record_count": len(frames),
        "time_s": sorted_time,
        "time_monotonic_raw": bool(np.all(np.diff(times) > 0)),
        "time_monotonic_sorted": bool(np.all(np.diff(sorted_time) >= 0)),
        "channel_ant0": channel,
        "snr": snr,
        "cfo": cfo,
        "pos_gnss": pos,
        "stddev_gnss": stddev,
        "mean_channel_power_all_ant": float(np.mean(all_ant_power)),
        "mean_channel_power_ant0": float(np.mean(np.abs(channel) ** 2)),
        "snr_ant0_db_median": float(np.median(snr[:, 0])),
        "cfo_ant0_median": float(np.median(cfo[:, 0])),
        "noise_proxy_ant0_median": float(np.median(noise_proxy)),
        "gnss_stddev_mean_m": float(np.mean(stddev)),
        "gnss_position_min": np.min(pos, axis=0).tolist(),
        "gnss_position_max": np.max(pos, axis=0).tolist(),
        "source_record_indices_sorted": np.asarray(order, dtype=np.int64),
    }

