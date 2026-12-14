# Task: water-in-oil droplet maker

Same goal, three levels. Each level is given to a fresh agent that has not seen the others.
Every answer is one file, `designs/droplet_<level>.py`, scored by `uv run chipbench.py check`.

Goal: a chip that makes dyed-water droplets in light mineral oil with 2% Span 80, target
diameter 500 um, CV under 5%, driven by two gravity reservoirs (no pumps), on a 75 x 25 mm
footprint. One version for `form_enclosed`, one for `cnc_open`.

Given to every level: `chipbench.py` docstring, `process.yaml`, `designs/ref_tjunction.py` as a
format example only.

| Level | Extra input | Web |
|---|---|---|
| replicate | A named paper and its geometry (Garstecki 2006 T-junction; Anna 2003 flow focusing), to be rescaled to the process limits | no |
| research | Nothing extra; the agent may search and must cite what it used | yes |
| denovo | Nothing extra; no lookups | no |

Scores, in order of how much they prove:
1. Checks pass (manufacturable on paper).
2. Predicted size vs target, from the harness, not from the agent's own claim.
3. After fabrication: channel width measured vs CAD (`measure.py width`).
4. After running: droplet mean and CV (`measure.py droplets`) vs target and vs prediction.

Only 3 and 4 say whether the chip works.
