"""
tools/prepare_bearing_data.py
-----------------------------
Builds data/bearing/cwru_windows.npz from the Case Western Reserve University (CWRU)
bearing vibration recordings. Run once; the resulting file is committed to the repo,
so the pipeline and the viva never need to download anything.

What it does
1. Downloads 28 recordings (48 kHz, drive-end accelerometer):
   - healthy bearings at motor loads 0, 1, 2, 3 hp  (Normal_0 .. Normal_3)
   - ball faults        B007 / B014 / B021 at loads 0..3
   - inner-race faults  IR007 / IR014 / IR021 at loads 0..3
2. Cuts each recording into windows of 4,096 samples (about 85 ms).
   Healthy recordings give 40 windows each (20 to build the baseline, 20 to test it);
   fault recordings give 15 windows each.
3. Saves the windows (float32) plus a small table saying which file, label and load
   each window came from.

Data traps handled here: some files hold TWO recordings. Normal_2.mat has X098 (load 1)
and X099 (load 2); IR014_1.mat has X217 and X175; IR021_3.mat has X215 and X217.
Picking the first key silently gives the wrong data, so the code always picks the
recording whose official CWRU number belongs to that file (see RECORDING_ID below).

Usage:  python tools/prepare_bearing_data.py
"""

import io
import sys
import urllib.request
from pathlib import Path

import numpy as np
import scipy.io as sio

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config import BEARING_FILE, BEARING_LOAD_RPM, BEARING_WINDOW  # noqa: E402

# Public GitHub mirror of the original CWRU .mat files.
MIRROR = "https://raw.githubusercontent.com/XiongMeijing/CWRU-1/master/Data"

# CWRU numbers every recording (X097, X098, ...). Official numbers for each file at
# loads 0, 1, 2, 3 hp. Several mirror files hold two recordings, so we always pick by number.
RECORDING_ID = {
    "Normal": ("X097", "X098", "X099", "X100"),
    "B007": ("X122", "X123", "X124", "X125"),
    "B014": ("X189", "X190", "X191", "X192"),
    "B021": ("X226", "X227", "X228", "X229"),
    "IR007": ("X109", "X110", "X111", "X112"),
    "IR014": ("X173", "X175", "X176", "X177"),
    "IR021": ("X213", "X214", "X215", "X217"),
}

HEALTHY_WINDOWS = 40   # 20 build the per-load baseline, 20 are held out to test it
FAULT_WINDOWS = 15     # the shortest recording (IR014 at 0 hp) holds 15 full windows


def fetch_mat(relative_path: str) -> dict:
    """Download one .mat file into memory and return its contents as a dict."""
    url = f"{MIRROR}/{relative_path}"
    with urllib.request.urlopen(url, timeout=120) as response:
        return sio.loadmat(io.BytesIO(response.read()))


def drive_end_signal(mat: dict, file_stem: str) -> np.ndarray:
    """Return the drive-end vibration signal for this file, choosing the right recording."""
    family, load = file_stem.rsplit("_", 1)          # "IR014_1" -> ("IR014", "1")
    wanted = RECORDING_ID[family][int(load)]
    keys = [k for k in mat if k.startswith(wanted) and k.endswith("_DE_time")]
    if len(keys) != 1:
        raise ValueError(f"{file_stem}: expected one drive-end recording, found {keys}")
    return mat[keys[0]].ravel()


def cut_windows(signal: np.ndarray, count: int) -> np.ndarray:
    """Cut the first `count` non-overlapping windows of BEARING_WINDOW samples."""
    usable = len(signal) // BEARING_WINDOW
    if usable < count:
        raise ValueError(f"signal has only {usable} windows, need {count}")
    return signal[: count * BEARING_WINDOW].reshape(count, BEARING_WINDOW)


def main() -> None:
    files = [(f"Normal/Normal_{load}.mat", "normal", load) for load in range(4)]
    for fault, label in (("B", "ball"), ("IR", "inner_race")):
        for size in ("007", "014", "021"):
            for load in range(4):
                files.append((f"48k_DE/{fault}{size}_{load}.mat", label, load))

    windows, rows = [], []
    for path, label, load in files:
        stem = Path(path).stem
        print(f"downloading {stem} ...")
        signal = drive_end_signal(fetch_mat(path), stem)
        count = HEALTHY_WINDOWS if label == "normal" else FAULT_WINDOWS
        for i, w in enumerate(cut_windows(signal, count)):
            windows.append(w.astype(np.float32))
            # role: healthy windows 0..19 build the baseline, the rest are for testing
            role = "baseline" if (label == "normal" and i < HEALTHY_WINDOWS // 2) else "test"
            rows.append((stem, label, load, BEARING_LOAD_RPM[load], i, role))

    BEARING_FILE.parent.mkdir(parents=True, exist_ok=True)
    meta = np.array(rows, dtype=object)
    np.savez_compressed(BEARING_FILE, X=np.stack(windows), meta=meta.astype(str))
    print(f"saved {len(windows)} windows to {BEARING_FILE}")


if __name__ == "__main__":
    main()
