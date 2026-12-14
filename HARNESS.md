# chipbench

Test how well an agent can take a microfluidic chip from a request to a made, measured part.

    uv run chipbench.py check designs/ref_tjunction.py   # checks, flow prediction, STL + STEP in out/
    uv run measure.py selftest                           # measurement code against known synthetic images

- `chipbench.py`: chip described as channels and ports; process checks; flow solve; export.
- `process.yaml`: limits for `form_enclosed`, `form_open`, `cnc_open`. Marked assumed until the coupon is measured.
- `measure.py`: um-per-pixel from a stage micrometer; droplet diameter and CV; band width.
- `designs/`: `ref_tjunction.py` (pipeline test), `coupon_form.py` (print-limit coupon).
- `tasks/droplet.md`: the three test levels (replicate, research, de novo).

Not in here yet: CNC toolpaths (STEP goes to Fusion CAM), film sealing, the fluids.
