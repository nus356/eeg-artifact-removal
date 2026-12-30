# EEG Artifact Removal: what does Squiggly miss?

**Divergence Neuro – Project 1**
Niala Samlalsingh & Nusaibah Munir

## Goal
Raw EEG is full of artifacts (eye blinks, muscle, movement, electrical line noise).
Squiggly cleans EEG automatically. This project checks the recording **before and after**
Squiggly's cleaning with independent tests, to find noise that Squiggly's pipeline
does not detect or does not remove.

## Data
- PhysioNet EEG Motor Movement/Imagery dataset, subject 16, run 6 (`S016R06.edf`)
  - 64 channels, 160 Hz, 2:03 min, motor imagery task (T0 = rest, T1/T2 = imagined movement)
- Squiggly could not read the original file ("No EEG channels with 10-20/10-10 labels found")
  because the channel names have trailing dots (`Fp1.`, `C3..`). `fix_channels.py` renames
  them and keeps the 19 standard 10-20 channels → `S016R06_19ch.edf`

## Method
1. `python fix_channels.py S016R06.edf` → `S016R06_19ch.edf`
2. Upload to [Squiggly](https://squiggly.alexni.ai/) and run the automatic pipeline
3. `python check_noise.py S016R06_19ch.edf` runs four independent checks:
   1. **Line noise**: 60 Hz power compared with 55–59 Hz, per channel
   2. **Muscle noise**: 30–45 Hz power per channel, compared with the median channel
   3. **Bad channels**: mean correlation with all other channels
   4. **Common spikes**: sharp jumps that hit ≥75% of channels at the same time
4. After cleaning: download the cleaned EDF from Squiggly and run
   `python check_noise.py S016R06_19ch.edf <cleaned>.edf` to see what is left

## What Squiggly reported
| | |
|---|---|
| Pipeline | GEDAI (balanced) denoising, 19 channels |
| Data rejected | 73.8% (45 of 61 two-second epochs); 16 clean epochs kept |
| Bad channels | 0 |
| ICA components removed | 0 |
| Detected events | eye blinks (Fp1/Fp2), muscle, movement, amplitude > 160 µV |

## Results (before cleaning)

![Squiggly viewer, original, 0–10 s](results/squiggly_original_0-10s.png)

![Noise checks](results/noise_checks.png)

![Spectra of flagged channels](results/flagged_spectra.png)

### Noise that Squiggly did not flag
- **60 Hz line noise on the back of the head:** P3 (53×), Pz (40×), P4 (69×), P8 (72×) and
  O2 (13×) have a strong 60 Hz peak. Squiggly's detected events list has **no line-noise
  entry** for this recording. The analysis band (up to 45 Hz) hides it, but it points to poor
  electrode contact on these channels.
- **Constant muscle noise on Fp2 and T8:** 30–45 Hz power is 4.4× (Fp2) and 3.1× (T8) the
  typical channel for the whole recording. T8 also correlates least with the other channels
  (r = 0.55). Squiggly marked **0 bad channels**, and T8 has some of the highest High Beta and
  Low Gamma values in the band power table. That is likely muscle, not brain activity.
- **Spikes on all channels at once** at about 25 s and 118 s, typical of movement or a
  reference-electrode problem.

### Other problems with the result
- **Too much data rejected:** only 16 epochs (32 s) survived, so microstates could not be
  computed (they need 60 s), and the remaining numbers rest on very little data.
- **Wrong condition:** this is a motor imagery task, but Squiggly treats the whole file as
  eyes-open rest. The "risk pattern" flags (ADHD-like, hyper-arousal) assume a resting
  recording, so they don't apply here.

## Results (after cleaning)
_To do: download "Cleaned Raw File (EDF)" from Squiggly and run `check_noise.py` on both files._

## Limitations
- No ground truth: without labelled artifacts we can't measure accuracy exactly
- The thresholds in `check_noise.py` (10× line noise, 2× muscle power, r < 0.60) are
  rules of thumb, not validated cut-offs
- One recording from one subject

## How to run
```
pip3 install -r requirements.txt
python3 fix_channels.py S016R06.edf
python3 check_noise.py S016R06_19ch.edf [cleaned.edf]
```

## Disclaimer
For education and research only, not for medical use.

## References
- Squiggly: https://squiggly.alexni.ai/
- Learning modules: https://learn.alexni.ai/
- Goldberger et al. (2000). PhysioBank, PhysioToolkit, and PhysioNet. *Circulation* 101(23):e215–e220.
- Schalk et al. (2004). BCI2000: a general-purpose brain-computer interface system. *IEEE Trans Biomed Eng* 51(6):1034–1043.
