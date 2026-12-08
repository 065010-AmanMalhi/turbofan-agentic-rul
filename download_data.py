"""
download_data.py
-----------------
Fetches the NASA CMAPSS Turbofan Engine Degradation dataset into
data/raw/, so run_pipeline.py and the test suite have something to read.
This file was missing from the repo (the README referenced data/raw/*.txt
but nothing populated it) - this restores that missing step.

Run this on YOUR machine, not inside a locked-down sandbox: it needs real
internet access and, for the Kaggle route, your own Kaggle API token.

NOTE: FD001 and FD002 are already committed in data/raw/, so normally you do not need
this script at all. Use it only to fetch FD003/FD004 or to re-download.

Three ways to get the data - pick whichever works for you:

  0. GitHub mirror (default, no account needed):
       python download_data.py --source mirror

  1. Kaggle (recommended - one line, no manual download):
       pip install kagglehub
       python download_data.py --source kaggle

     Needs a Kaggle account + API token (Kaggle -> Account -> "Create New
     Token" downloads kaggle.json). kagglehub will prompt you to place it
     at ~/.kaggle/kaggle.json the first time you run this.

  2. NASA's own public mirror (no account needed at all):
       python download_data.py --source nasa
"""

# argparse builds the --source kaggle / --source nasa command-line flag
import argparse
# pathlib for clean, OS-independent file paths
from pathlib import Path
# shutil to copy files out of kagglehub's cache into our own data/raw/
import shutil
# zipfile to unpack the NASA mirror's .zip archive
import zipfile
# urllib is the standard-library way to fetch a URL with no extra dependency
import urllib.request

# Every other script in this repo (run_pipeline.py, the tests) expects to
# find train_FD00x.txt / test_FD00x.txt / RUL_FD00x.txt directly here.
RAW_DIR = Path(__file__).parent / "data" / "raw"

# Public, no-login-required mirror of the original NASA C-MAPSS data.
NASA_ZIP_URL = "https://data.nasa.gov/docs/legacy/CMAPSSData.zip"

# Public GitHub mirror of the same 12 text files.
MIRROR_URL = "https://raw.githubusercontent.com/schwxd/LSTM-Keras-CMAPSS/master/C-MAPSS-Data"
CMAPSS_FILES = [f"{kind}_FD00{i}.txt" for i in range(1, 5) for kind in ("train", "test", "RUL")]

# Kaggle's hosted copy of the same dataset.
KAGGLE_DATASET_SLUG = "behrad3d/nasa-cmaps"


def download_from_nasa() -> None:
    """Download and unzip NASA's own public CMAPSS archive."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    zip_path = RAW_DIR / "CMAPSSData.zip"

    print(f"Downloading {NASA_ZIP_URL} ...")
    # Stream the URL straight to disk rather than holding it in memory
    urllib.request.urlretrieve(NASA_ZIP_URL, zip_path)

    print("Unzipping ...")
    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(RAW_DIR)

    # The zip itself isn't needed once its contents are on disk
    zip_path.unlink()
    print(f"Done. Files are in {RAW_DIR}")


def download_from_mirror() -> None:
    """Download the 12 C-MAPSS text files one by one from the GitHub mirror."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    for name in CMAPSS_FILES:
        print(f"Downloading {name} ...")
        urllib.request.urlretrieve(f"{MIRROR_URL}/{name}", RAW_DIR / name)
    print(f"Done. Files are in {RAW_DIR}")


def download_from_kaggle() -> None:
    """Download the Kaggle-hosted copy of the same dataset via kagglehub."""
    # Imported lazily so this script doesn't hard-require kagglehub unless
    # you actually pick the Kaggle route
    import kagglehub

    print(f"Downloading Kaggle dataset '{KAGGLE_DATASET_SLUG}' ...")
    # kagglehub handles auth (prompts for kaggle.json) and caching, and
    # returns the local folder it downloaded everything into
    cache_path = Path(kagglehub.dataset_download(KAGGLE_DATASET_SLUG))

    # Kaggle's copy nests the .txt files inside a CMaps/ subfolder;
    # find that subfolder wherever kagglehub cached it
    cmaps_dir = next(cache_path.rglob("CMaps"), cache_path)

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    # Copy every train/test/RUL text file into our own data/raw/, so the
    # rest of the repo never has to know about kagglehub's cache layout
    for f in cmaps_dir.glob("*.txt"):
        shutil.copy(f, RAW_DIR / f.name)

    print(f"Done. Files are in {RAW_DIR}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Fetch the CMAPSS dataset into data/raw/")
    parser.add_argument(
        "--source",
        choices=["mirror", "kaggle", "nasa"],
        default="mirror",
        help="Where to download the data from (default: mirror)",
    )
    args = parser.parse_args()

    if args.source == "mirror":
        download_from_mirror()
    elif args.source == "kaggle":
        download_from_kaggle()
    else:
        download_from_nasa()
