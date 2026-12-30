"""
fix_channels.py - make a PhysioNet-style 64-channel EDF readable by Squiggly.

Squiggly error this fixes:
    "No EEG channels with 10-20/10-10 labels found in the file"

Why it happens: files from the PhysioNet EEG Motor Movement/Imagery dataset
(64 channels, 160 Hz) name their channels with trailing dots, e.g. "Fp1.", "C3..",
"Cz..". Squiggly doesn't recognise those names.

What this script does:
  1. Strips the dots and fixes capitalisation (Fp1., FCZ. -> Fp1, FCz ...)
  2. Keeps only the 19 standard 10-20 channels Squiggly expects
  3. Saves a new EDF next to the original, ending in "_19ch.edf"

Usage (one file or many):
    pip install mne edfio
    python fix_channels.py S001R01.edf
    python fix_channels.py *.edf
"""
import sys
from pathlib import Path

import mne

# The 19 channels of the 10-20 system (10-10 names: T7/T8/P7/P8 = old T3/T4/T5/T6)
TEN_TWENTY = ["Fp1", "Fp2", "F7", "F3", "Fz", "F4", "F8",
              "T7", "C3", "Cz", "C4", "T8",
              "P7", "P3", "Pz", "P4", "P8", "O1", "O2"]
OLD_NAMES = {"T3": "T7", "T4": "T8", "T5": "P7", "T6": "P8"}

# Correct spelling of the labels we keep, looked up case-insensitively
STANDARD = {name.upper(): name for name in TEN_TWENTY + list(OLD_NAMES)}


def clean_name(raw_name: str) -> str:
    name = raw_name.strip().rstrip(".").strip()
    name = STANDARD.get(name.upper(), name)
    return OLD_NAMES.get(name, name)


def fix_file(path: Path) -> Path:
    raw = mne.io.read_raw_edf(path, preload=True, verbose="error")
    raw.rename_channels({ch: clean_name(ch) for ch in raw.ch_names})

    missing = [ch for ch in TEN_TWENTY if ch not in raw.ch_names]
    if missing:
        raise SystemExit(f"{path.name}: can't find {missing}. Channels are: {raw.ch_names}")

    raw.pick(TEN_TWENTY)
    out = path.with_name(path.stem + "_19ch.edf")
    mne.export.export_raw(out, raw, fmt="edf", overwrite=True, verbose="error")
    print(f"OK  {path.name} -> {out.name}  ({len(raw.ch_names)} ch, "
          f"{raw.info['sfreq']:.0f} Hz, {raw.times[-1]:.0f} s)")
    return out


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    for arg in sys.argv[1:]:
        fix_file(Path(arg))
