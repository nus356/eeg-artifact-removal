"""
check_noise.py - look for noise that Squiggly's cleaning may have missed.

Runs four independent checks on an EEG file and, if you also give it the cleaned
file downloaded from Squiggly, says how much of each problem is left after cleaning.

  1. Line noise      - 60 Hz power compared with nearby frequencies, per channel
  2. Muscle noise    - 30-45 Hz power per channel (high = likely muscle/EMG)
  3. Bad channels    - channels that correlate poorly with all the others
  4. Common spikes   - sharp jumps that hit most channels at the same moment
                       (movement / electrode / reference artifacts)

Usage:
    python check_noise.py S016R06_19ch.edf                      # before only
    python check_noise.py S016R06_19ch.edf cleaned.edf          # before + after

Writes figures and findings.md into a "results" folder.
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import mne
import numpy as np
from scipy.signal import welch

OUT = Path("results")
LINE_HZ = 60          # North American mains; PhysioNet EEGMMIDB was recorded in the US
LINE_FLAG = 10        # 60 Hz this many times above neighbours = clear line noise
HF_FLAG = 2.0         # channel 30-45 Hz power this many times the median channel
CORR_FLAG = 0.60      # mean correlation with other channels below this = suspect


def load(path):
    raw = mne.io.read_raw_edf(path, preload=True, verbose="error")
    raw.pick("eeg")
    return raw, raw.get_data() * 1e6, raw.info["sfreq"]


def spectrum(x, fs):
    f, p = welch(x, fs, nperseg=int(2 * fs))
    return f, p


def band(f, p, lo, hi):
    return p[:, (f >= lo) & (f < hi)].mean(1)


def line_ratio(f, p):
    if f[-1] < LINE_HZ:
        return np.full(p.shape[0], np.nan)
    at = p[:, np.argmin(abs(f - LINE_HZ))]
    return at / band(f, p, LINE_HZ - 5, LINE_HZ - 1)


def common_spikes(x, fs):
    """Times (s) where >=75% of channels jump sharply in the same 50 ms."""
    y = mne.filter.filter_data(x, fs, 1, 40, verbose="error")
    d = np.abs(np.diff(y, axis=1))
    thr = 5 * np.median(d, axis=1, keepdims=True)
    hit = (d > thr).mean(0) >= 0.75
    win = int(0.05 * fs)
    hit = np.convolve(hit, np.ones(win), "same") > 0
    starts = np.flatnonzero(np.diff(hit.astype(int)) == 1)
    return starts / fs


def analyse(path):
    raw, x, fs = load(path)
    f, p = spectrum(x, fs)
    y = mne.filter.filter_data(x, fs, 1, 40, verbose="error")
    c = np.corrcoef(y)
    return dict(
        raw=raw, ch=raw.ch_names, fs=fs, f=f, p=p,
        line=line_ratio(f, p),
        hf=band(f, p, 30, 45),
        alpha=band(f, p, 8, 13),
        corr=(c.sum(1) - 1) / (len(c) - 1),
        spikes=common_spikes(x, fs),
        dur=raw.times[-1],
    )


def bar(ax, ch, vals, flag, title, ylabel, after=None):
    xs = np.arange(len(ch))
    w = 0.4 if after is not None else 0.8
    ax.bar(xs - (w / 2 if after is not None else 0), vals, w, label="before", color="#c0504d")
    if after is not None:
        ax.bar(xs + w / 2, after, w, label="after Squiggly", color="#2b6cb0")
        ax.legend()
    ax.axhline(flag, ls="--", color="k", lw=1)
    ax.set_xticks(xs, ch, rotation=90)
    ax.set_title(title)
    ax.set_ylabel(ylabel)


def main(before_path, after_path=None):
    OUT.mkdir(exist_ok=True)
    b = analyse(before_path)
    a = analyse(after_path) if after_path else None
    ch = b["ch"]

    # align channels if the cleaned file has a different order
    def get(key):
        if a is None:
            return None
        idx = [a["ch"].index(c) for c in ch if c in a["ch"]]
        return a[key][idx]

    fig, axs = plt.subplots(2, 2, figsize=(13, 8))
    bar(axs[0, 0], ch, b["line"], LINE_FLAG, "1. Line noise (60 Hz vs 55-59 Hz)", "ratio", get("line"))
    axs[0, 0].set_yscale("log")
    hf_med = np.median(b["hf"])
    bar(axs[0, 1], ch, b["hf"] / hf_med, HF_FLAG, "2. Muscle noise (30-45 Hz, x median channel)",
        "x median", None if a is None else get("hf") / hf_med)
    bar(axs[1, 0], ch, b["corr"], CORR_FLAG, "3. Mean correlation with other channels", "r", get("corr"))
    ax = axs[1, 1]
    ax.eventplot([b["spikes"]] + ([a["spikes"]] if a else []), colors=["#c0504d", "#2b6cb0"][: 1 + bool(a)])
    ax.set_yticks(range(1 + bool(a)), ["before"] + (["after"] if a else []))
    ax.set_xlim(0, b["dur"])
    ax.set_xlabel("time (s)")
    ax.set_title("4. Spikes hitting >=75% of channels at once")
    fig.tight_layout()
    fig.savefig(OUT / "noise_checks.png", dpi=120)

    # spectra of flagged channels
    flagged = sorted(set(
        [c for c, v in zip(ch, b["line"]) if v > LINE_FLAG] +
        [c for c, v in zip(ch, b["hf"] / hf_med) if v > HF_FLAG] +
        [c for c, v in zip(ch, b["corr"]) if v < CORR_FLAG]), key=ch.index)
    if flagged:
        fig, axs = plt.subplots(1, len(flagged), figsize=(3.2 * len(flagged), 3), squeeze=False)
        for ax, c in zip(axs[0], flagged):
            i = ch.index(c)
            ax.semilogy(b["f"], b["p"][i], color="#c0504d", label="before")
            if a and c in a["ch"]:
                ax.semilogy(a["f"], a["p"][a["ch"].index(c)], color="#2b6cb0", label="after")
            ax.set_title(c)
            ax.set_xlabel("Hz")
        axs[0][0].set_ylabel("power (µV²/Hz)")
        axs[0][0].legend()
        fig.tight_layout()
        fig.savefig(OUT / "flagged_spectra.png", dpi=120)

    # write findings
    L = [f"# Noise check: {Path(before_path).name}", ""]
    if a:
        L += [f"Compared with the Squiggly-cleaned file `{Path(after_path).name}`.", ""]
    L += [f"Recording: {len(ch)} channels, {b['fs']:.0f} Hz, {b['dur']:.0f} s", ""]

    def line(name, test, fmt, key, scale=1):
        hits = [(c, v) for c, v in zip(ch, b[key] / scale) if test(v)]
        if not hits:
            return [f"- **{name}:** none found"]
        out = [f"- **{name}:** " + ", ".join(f"{c} ({fmt.format(v)})" for c, v in hits)]
        if a:
            av = dict(zip(a["ch"], a[key] / scale))
            out.append("  - after cleaning: " + ", ".join(
                f"{c} ({fmt.format(av[c])}{' still flagged' if test(av[c]) else ' fixed'})"
                for c, _ in hits if c in av))
        return out

    L += ["## Findings", ""]
    L += line("Line noise (60 Hz ratio > %d)" % LINE_FLAG, lambda v: v > LINE_FLAG, "{:.0f}x", "line")
    L += line("Muscle noise (30-45 Hz > %.0fx median)" % HF_FLAG, lambda v: v > HF_FLAG, "{:.1f}x", "hf", hf_med)
    L += line("Poorly correlated channels (r < %.2f)" % CORR_FLAG, lambda v: v < CORR_FLAG, "r={:.2f}", "corr")
    L += [f"- **Common spikes:** {len(b['spikes'])} found" +
          (f"; {len(a['spikes'])} left after cleaning" if a else "")]
    if a:
        common = [c for c in ch if c in a["ch"]]
        keep = np.array([a["alpha"][a["ch"].index(c)] / b["alpha"][ch.index(c)] for c in common])
        L += [f"- **Alpha (8-13 Hz) power kept after cleaning:** median {np.median(keep) * 100:.0f}% "
              f"(lowest: {common[int(keep.argmin())]} {keep.min() * 100:.0f}%). "
              "A big drop can mean brain signal was removed too (over-cleaning)."]
    L += ["", "Figures: `noise_checks.png`" + (", `flagged_spectra.png`" if flagged else ""), ""]
    (OUT / "findings.md").write_text("\n".join(L))
    print("\n".join(L))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    main(*sys.argv[1:3])
