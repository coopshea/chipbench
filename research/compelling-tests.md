# Compelling chip tests for the home bench

Written 2026-12-13. Companion file: `test-specs.json` (machine-readable specs for the top three chips).

**Status of everything below: nothing has been printed, sealed, filled or measured.** Flows come from the existing model (`chipbench.py`, `solve_flow`), run unchanged. Print limits are the assumed `form_open` numbers in `process.yaml`.

## How to read the tags

| Tag | Meaning |
|---|---|
| **[S]** | Read in the source (page or PDF opened). Several were read through a fetch tool that summarises, so re-check an exact number before quoting it. |
| **[snip]** | Seen only in a search-result excerpt; the page itself was blocked or not opened. Treat as unverified. |
| **[C]** | My calculation. |
| **[I]** | My inference or design judgement. |
| **[M]** | From memory, not checked. All prices are [M]. |

## The pick

**Build the titration chip first (test 1).** One chip, two streams, one viewing pad. The controller changes the ratio of the two flows until a colour switches, and the ratio at the switch is the answer.

- Headline run: vitamin C in a juice, against iodine with starch (clear to blue-black).
- First-light run on the same chip, with no staining risk: acidity of vinegar or a soft drink against baking soda with an aquarium pH indicator (blue to yellow).
- Why it ranks first: the endpoint is a switch, so the thin optical path matters much less than for a faint colour; one flow ratio is the only knob; reagents cost about $15; and there is direct published precedent for feedback titration by flow ratio at a 1 mm path (Tanaka and Dasgupta), though with pumps and a photodiode, not with gravity and a camera.

## Three things that apply to every test

**1. Mixing by diffusion sets the channel width.** Two streams side by side across a width `w` become uniform on a time scale `tau = w^2 / (pi^2 D)`; about `3 tau` gives 95% [C]. The existing `predict()` uses the more cautious `w^2 / D`.

| Species (D, m2/s) | w = 0.25 mm | 0.3 mm | 0.5 mm | 1.0 mm |
|---|---|---|---|---|
| Small ions, iodine, ascorbic acid (1e-9) | 3 tau = 19 s | 27 s | 76 s | 304 s |
| Dyes (4e-10 to 6e-10) | 32 to 48 s | 46 to 68 s | 127 to 190 s | 507 to 760 s |
| An enzyme such as amylase (7e-11, Stokes-Einstein estimate) | 271 s | 391 s | 1,086 s | 4,342 s |
| Casein micelle in milk (2e-12 to 3e-12, estimate) | hours | hours | hours | hours |

Sources for D: ascorbic acid 1.06e-9 [snip, Aust. J. Chem. 1980]; a dye value of 3.4e-10 used in Werts 2012 [snip]; no measured value for a named food dye was found. The first pass's "60 s across 0.25 mm" for a dye matches `x^2 / 2D` with D = 5e-10 [C], so that inference holds; its consequence is that any test needing two streams to mix fully should use a 0.3 mm wide channel, not 0.5 mm.

**2. Gravity gives pressure, not flow, and these chips have little resistance.** A 0.5 x 0.5 mm channel 100 mm long passes 25 uL/min at 2 mm of head [C]. So slow flows need an added resistor. The 30G blunt needles already on the BOM serve as one:

| In-line needle, 12.7 mm long | Nominal bore | Resistance (water) | Flow at 100 mm head through the needle alone |
|---|---|---|---|
| 27G | 0.21 mm | 2.7e11 Pa.s/m3 | 221 uL/min |
| 30G | 0.159 mm | 8.1e11 | 73 uL/min |
| 32G | 0.108 mm | 3.8e12 | 15 uL/min |
| 300 mm of 1 mm tube, for comparison | 1.0 mm | 1.2e10 | (negligible) |

All [C] from `128 mu L / (pi d^4)`. Bores are nominal and vary by maker; resistance goes with bore to the fourth power, so every flow in this document is good to about a factor of 1.5 until weighed. Weigh at a high head (0.01 g scale, 5 minutes) and scale down linearly.

Two consequences:
- **Submerge the outlet tube end in the waste dish.** A hanging 2 mm drop holds back roughly 15 mm of head (`2 gamma / r`, [C]) and would make a 50 to 100 mm head pulse.
- **Interface position does not measure viscosity under gravity feed.** In a shallow channel the width ratio of two streams is about `(Q1 mu1)/(Q2 mu2)`. With gravity and inlet-dominated resistance, `Q` goes as `head / mu`, so viscosity cancels and the interface tracks the head ratio only [C]. A co-flow viscometer (Guillot 2006 [S]) needs pumps or a separate flow measurement.

**3. Nothing on the bench lets a computer change a flow yet** (the BOM says so). Until pumps arrive, "the AI adjusts" means the model reads the image and states the next reservoir height in mm, and a person moves the clamp. Each test below is written so that one height is the only thing that moves.

## Ranked list

| # | Test | One-sentence result | Chip | Camera reads | Knobs | Cost [M] | Days to first result [I] | Risk [I] |
|---|---|---|---|---|---|---|---|---|
| 1 | Vitamin C by flow-ratio titration | "The chip found how much vitamin C is in this juice by steering two streams until the blue vanished." | Titration | Blue-black on or off at a pad | 1 ratio | $15 | 2 to 3 | Medium (iodine uptake by silicone, juice pulp) |
| 2 | Gel thread at a requested diameter | "Ask for a 0.3 mm thread and it spins one you can pick up." | Gel thread | Width of a dyed stream, then the thread itself | 1 ratio | $20 | 2 to 4 | High (alginate viscosity unknown, ribbon instead of round, exit clogging) |
| 3 | Steered mineral wall | "It grows a stone wall inside a channel half a millimetre across and puts it where you say." | Co-flow | Position of a dark line | 1 ratio | $15 | 2 to 3 | Medium (may give loose particles, not a wall; single-use chips) |
| 4 | Acidity titration (vinegar, soft drinks) | "How much acid is in this drink, read from a flow ratio." | Titration (same as 1) | Blue or yellow at a pad | 1 ratio | $10 | 1 to 2 | Low to medium |
| 5 | Saliva amylase clock | "How fast your own spit digests starch." | Long narrow mixer (variant of 1) | Blue on or off | 1 total flow | $5 | 3 to 5 | High (enzyme mixes slowly; saliva is stringy) |
| 6 | Dye out of milk without a filter (H-filter) | "It pulls the small molecules out of milk with no membrane, as a dialyser does." | Serpentine H | Colour and cloudiness of two outlets | 1 total flow | $10 | 3 to 4 | Medium to high (density layering, very slow flow) |
| 7 | Self-calibrating nitrite test | "It builds its own calibration curve, then reads your aquarium water." | Three-inlet, stop-flow | Pink intensity | 1 ratio | $20 | 3 to 5 | Medium (minutes per point, weak colour) |
| 8 | Shear flashes from glowing algae | "The algae light up where the flow gets rough, and it finds the flow where they start." | Co-flow chip, one stream | Light in a dark room | 1 flow | $30 to 40 | 5 to 8 | High (camera sensitivity, night-phase timing, cell size) |

Tests 1 and 4 share a chip and 3 and 8 share a chip, so the top three chips in `test-specs.json` cover five of the eight tests.

---

## 1. Vitamin C in juice by flow-ratio titration

**Pitch.** Two streams meet: diluted juice with a little starch, and dilute iodine. Vitamin C destroys iodine one for one. If juice is in excess the mixture stays clear; if iodine is in excess the starch turns it blue-black. The controller moves one reservoir until the blue just disappears. The flow ratio at that point, compared with the ratio for a vitamin C tablet of known strength, gives the juice's vitamin C.

**What the sources say**

- Reaction is 1:1, ascorbic acid + I2 gives dehydroascorbic acid + 2 I-, and iodine is "immediately reduced" while ascorbic acid remains. Standard bench titrant: 0.005 mol/L iodine (2 g KI + 1.3 g I2 per litre); starch indicator 0.5%. Coloured juices give green, brown-grey or purple endpoints instead of blue. Iodine solutions are unstable. [S, University of Canterbury handout](https://betterstartapproach.com/content/dam/uoc-main-site/documents/pdfs/d-other/vitaminc_iodine.pdf.coredownload.pdf)
- Starch-iodine colour forms in under 1 ms, peak 580 to 615 nm depending on the starch, and "reliable extinction coefficients ... are not known". [S, Molecules 2022](https://www.mdpi.com/1420-3049/27/24/8974/html)
- Orange juice about 500 mg/L (2.8 mmol/L), lemon juice about 380 mg/L. [snip, secondary sites citing USDA; conversion C]
- **Correction to the first pass.** The cited paper-device link (dspace.kmitl.ac.th/handle/123456789/12023) returns 404. Search results identify it as Kaewchuay and Jantra, Microchemical Journal 164 (2021) 106054: ten wells preloaded with ten iodine concentrations, endpoint read by eye, range 2.5 to 1,000 mg/L, semi-quantitative in ten steps [snip]. It is a paper device with fixed steps, not a flow titration, and its reagent concentrations could not be read.
- Flow-ratio titration with feedback exists for acid-base: titrant flow is ramped until a photodiode behind a 1 mm tube crosses a setpoint, then reversed; averaging the two turning points cancels the lag; 0.2 to 0.6% RSD at 3 to 10 s per titration, with pumps. [S, Tanaka review 2015](https://aitech.ac.jp/~jafia/japanese/jfia/contents/32_2/HP/JFIA32(2)(2015)PP.101.pdf); [snip, Anal. Chem. 2000, 72, 4713]
- No continuous flow-ratio iodine titration of vitamin C on a chip was found. Nearest: a microreactor reading the "reaction length" of iodine plus ascorbic acid [snip, arXiv 0805.0880].
- **Materials.** Iodine "can be sorbed into and permeated through" silicone [S, Membranes 2025](https://www.mdpi.com/2077-0375/15/1/27). Formlabs lists Clear V5 weight gain after 24 h in water 0.9%, 5% acetic acid 0.9%, bleach 0.7%; iodine is not in the table [S, Formlabs solvent compatibility](https://formlabs.com/support/solvent-compatibility/). No source was found on iodine staining of cured Clear resin or of acrylic film adhesive. This needs a soak test.

**Chip** (full centre-lines in `test-specs.json`, `titration_chip`)

| Part | Width x depth | Length | Note |
|---|---|---|---|
| Two inlet resistors (meanders) | 0.3 x 0.3 mm | 89 mm each | Ports at (6, 5.5) and (6, 19.5) |
| Mixer (meander, 1 mm lands) | 0.3 x 0.6 mm | 300 mm, 54 uL | Streams sit side by side across the 0.3 mm |
| Viewing pad | 2.0 x 2.0 mm | 4 mm, 16 uL | 2 mm optical path |
| Exit | 0.5 x 0.6 mm | 4 mm | Port at (70, 12.5) |

External: a 30G needle in line with each inlet. Without the needles the model has the common mixer dominating, and a 10 mm head difference on 60 mm changes the ratio from 1.0 to 0.6 [C]; with them the ratio responds gradually.

**Flow and timing on this bench** [C, from `solve_flow`; titrant head fixed at 100 mm]

| Sample head (mm) | Sample : titrant (uL/min) | Ratio | Speed in mixer | Re | Time in mixer | Pad flush |
|---|---|---|---|---|---|---|
| 40 | 7.5 : 37.8 | 0.20 | 4.2 mm/s | 1.7 | 71 s | 21 s |
| 60 | 15.8 : 36.0 | 0.44 | 4.8 | 1.9 | 63 s | 19 s |
| 80 | 24.1 : 34.2 | 0.70 | 5.4 | 2.2 | 56 s | 16 s |
| 100 | 32.4 : 32.4 | 1.00 | 6.0 | 2.4 | 50 s | 15 s |
| 120 | 40.7 : 30.6 | 1.33 | 6.6 | 2.6 | 45 s | 13 s |
| 150 | 53.1 : 27.9 | 1.91 | 7.5 | 3.0 | 40 s | 12 s |
| 200 | 73.8 : 23.3 | 3.16 | 9.0 | 3.6 | 33 s | 10 s |
| 300 | 115.3 : 14.3 | 8.07 | 12.0 | 4.8 | 25 s | 7 s |

- Needed mixing time across 0.3 mm: 27 s (D = 1e-9) to 46 s (6e-10) for 95% [C]. Rows from 40 to 150 mm meet that; above 200 mm the mixer is too short on this estimate.
- Peclet number 2,000 to 6,000; Reynolds 2 to 5, so bends add no mixing [C].
- One step (change head, wait for mixer plus pad) takes roughly 1 to 1.5 minutes. A bisection of six steps is about 8 minutes per sample [C].
- The model predicts backflow into the weaker inlet beyond about a 5:1 head ratio. Stay within 40 to 300 mm.
- Viscosity matters: a sample at 1.5 mPa.s at equal 100 mm heads gives 21 : 32 uL/min instead of 32 : 32 [C]. Hence the 1:5 dilution and the tablet standard run the same way.

**Reagents and dilutions**

| Stream | Recipe | Concentration |
|---|---|---|
| Titrant | Lugol's iodine 2% (about 79 mmol/L I2 [C from composition, snip]) diluted 1:160 in water. Povidone-iodine 10% (1% available iodine [S, DailyMed label](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=1b1e224c-8c00-46ea-9bdd-020a9b45321d), about 39 mmol/L [C]) diluted 1:80 is the pharmacy fallback, but it contains a surfactant and a polymer that binds iodine. | 0.5 mmol/L I2 |
| Starch | 0.25 g cornstarch boiled in 100 mL water, cooled | 0.25% |
| Sample | Juice strained through a coffee filter, 1 part + 4 parts starch solution | Orange juice: about 0.57 mmol/L |
| Standard | 250 mg vitamin C tablet in 500 mL water (500 mg/L), then 1 part + 4 parts starch solution | 0.57 mmol/L |

Endpoint ratio = iodine concentration / vitamin C concentration in the diluted sample. For orange juice that is about 0.9, mid-table. The 0.2 to 3 ratio window covers juices from about 150 to 2,200 mg/L at this dilution [C].

**What the camera measures.** Mean red-channel level in the pad against a water-filled reference frame (starch-iodine absorbs red and orange). Expected absorbance, with an assumed 3e4 L/mol/cm because no reliable value exists:

| Iodine excess after mixing | 0.6 mm path | 2 mm pad |
|---|---|---|
| 25 umol/L (10% past the endpoint) | 0.045 | 0.15 |
| 250 umol/L (no vitamin C at all) | 0.45 | 1.5 |

A plausible floor for an 8-bit camera with lighting drift is 0.005 to 0.01 [I; no source gave a figure]. On those numbers the 2 mm pad resolves the endpoint to a few percent and the 0.6 mm channel to about 10%. Without starch the signal is too weak: triiodide alone at 25 umol/L gives 0.005 at 2 mm (epsilon about 1,000 at 460 nm [snip]).

**What the AI adjusts.** Sample reservoir height. Suggested loop, after Tanaka: step up until blue appears, step down until it clears, halve the step, report the mean of the two turning ratios. It also reads the actual ratio from the stream widths at the junction (the iodine side is pale brown; add a food dye that iodine does not attack to the titrant if the contrast is too low).

**Protocol**

1. Soak test first: leave a printed scrap, a piece of film and 20 mm of tube in 0.5 mmol/L iodine for an hour. Photograph before and after.
2. Prime the chip with water from the outlet backwards to clear bubbles.
3. Run the standard: titrant at 100 mm, sample at 40 mm, then up in steps, waiting 90 s each, until the pad stays clear. Record heads and the stream-width ratio at the junction.
4. Repeat with the juice. Result = 500 mg/L x (standard endpoint ratio / juice endpoint ratio).
5. Check against a bench titration of the same juice in a cup with a dropper (Canterbury method).
6. Flush with the vitamin C standard to bleach any blue left on the walls, then water.

**Failure modes**

- Silicone tube takes up iodine, so the titrant arrives weaker than mixed. Keep the iodine line under 50 mm, or mount the iodine syringe directly on the needle; run standard and sample back to back.
- Starch-iodine sticks to resin or film and the pad stays blue after the stream clears. Approach the endpoint from the clear side; bleach between runs.
- Pulp blocks a 0.3 mm channel or the 30G needle. Filter; use pulp-free juice.
- Coloured juice hides the blue. The 1:5 dilution and reading the red channel help; apple or white grape juice with added vitamin C is the easy first sample.
- Channels print 0.05 mm off: resistance changes up to twofold. Harmless if every result is a ratio to the standard.
- Vitamin C in an open syringe oxidises over hours. Make samples fresh.

**Fallback reagent.** DCPIP (blue, goes colourless with vitamin C; the official juice method per [snip]; about 0.5 absorbance at 0.5 mm for 0.5 mmol/L [C from a secondary epsilon]). It needs no starch and should not stain, but it is a science-supply item, not a pharmacy one.

**Shopping** (search terms; prices [M])

| Search term | About |
|---|---|
| `Lugol's iodine solution 2%` | $10 |
| `vitamin C tablets 250 mg plain` (no rose hips, no coating) | $8 |
| `corn starch` | $2 |
| `32 gauge blunt dispensing needle luer lock 1/2 inch` (spare restrictor sizes; 30G is on hand) | $8 |
| `DCPIP solution vitamin C test` (fallback) | $12 |

---

## 2. Gel thread spun to a requested diameter

**Pitch.** A dyed seaweed-gel solution is squeezed into a thin stream by water on both sides, leaves the chip through a tube into a calcium bath, and sets into a thread. More water, thinner thread. The controller is given a diameter, sets the two heights, measures the thread, and corrects.

**What the sources say, and corrections to the first pass**

- The Lab on a Chip 2026 paper is Zhu et al., "Clog-free all-aqueous microfluidic fabrication of hydrogel microfibers governed by a universal scaling law". [S, PMC copy](https://pmc.ncbi.nlm.nih.gov/articles/PMC12690450/) (the RSC link returns 403).
  - Device: pulled glass capillaries (100 um tip, 580 um collection tube) in a 1.05 mm square capillary, with syringe pumps. Not printed.
  - Liquids: 2.5% alginate + 15% dextran (44.5 mPa.s) inside; 17% PEG 8000 in the middle; PEG + 50 mmol/L CaCl2 outside.
  - Flows: inner 0.1 to 0.7 mL/h, middle 3.3, outer 2.5 mL/h. Fibres 70 to 140 um; one 35 m fibre in 30 minutes.
  - Law: `D_fibre / D_tube = 0.65 (Q_inner / (Q_middle + Q_outer))^0.5`.
  - **Correction:** the streams do not "meet only at the exit". Clogging is avoided by a calcium-free PEG layer between alginate and calcium; calcium needs about 40 s to cross it, so the gel forms downstream. The method depends on a PEG/dextran two-phase system that is not on this bench.
- A PDMS chip with calcium on the chip (1% alginate at 5 mL/h, 20 g/L CaCl2 at 50 mL/h, water sheath) reports "severe clogging in the channel" at low sheath flow. [S, Micromachines 2017](https://pmc.ncbi.nlm.nih.gov/articles/PMC6190460/)
- Extruding from a plain needle into 1% CaCl2 gives 0.1 to 1 mm fibres, set mostly by needle size and barely by flow. [S, PMC9965352](https://pmc.ncbi.nlm.nih.gov/articles/PMC9965352/)
- Viscosity: only 2% and above were found measured. 2% of a high-viscosity grade is 2.65 Pa.s; 4% of low-viscosity grades is 0.28 to 0.41 Pa.s [S, Polymers 2022](https://pmc.ncbi.nlm.nih.gov/articles/PMC8778016/). A patent figure of 430 to 530 mPa.s at 1% [snip]. **The first pass's alginate-versus-gravity estimate cannot be confirmed without measuring this lot**; grade changes viscosity 10 to 100 times.

**Design chosen for this bench** [I]. No calcium on the chip. Water sheath on both sides of the alginate, out through the outlet tube, tube end under the surface of a calcium bath. This is the first pass's idea, kept because the alternatives need pumps or PEG; it has no direct precedent in what was read.

**Chip** (`gel_thread_chip`)

| Part | Width x depth | Length | Port |
|---|---|---|---|
| Core (alginate) | 0.6 x 0.5 mm | 22 mm | (8, 12.5) |
| Two sheath arms | 0.5 x 0.5 mm | 18 mm each | (20, 4.5), (20, 20.5) |
| Outlet channel | 1.0 x 0.5 mm | 36 mm | (66, 12.5) |

External: 27G needle in line with each sheath inlet (without it the sheath runs at millilitres per minute); 100 mm outlet tube into a petri dish of 2% calcium chloride.

**Flow and timing** [C; the alginate is treated as Newtonian at an assumed viscosity]

| Assumed alginate viscosity | Core head / sheath head (mm) | Core (uL/min) | Sheath (uL/min) | Core width in chip (mm) | Thread, Zhu law on the 1 mm tube (mm) |
|---|---|---|---|---|---|
| 50 mPa.s | 200 / 60 | 117 | 233 | 0.22 to 0.34 | 0.46 |
| 50 | 600 / 200 | 351 | 780 | 0.21 to 0.31 | 0.44 |
| 200 | 200 / 60 | 30 | 239 | 0.07 to 0.11 | 0.23 |
| 200 | 400 / 60 | 60 | 237 | 0.13 to 0.20 | 0.33 |
| 200 | 600 / 60 | 90 | 235 | 0.18 to 0.28 | 0.40 |
| 200 | 400 / 30 | 60 | 117 | 0.23 to 0.34 | 0.47 |
| 200 | 400 / 120 | 59 | 477 | 0.07 to 0.11 | 0.23 |
| 500 | 400 / 60 | 24 | 239 | 0.06 to 0.09 | 0.21 |
| 500 | 400 / 120 | 24 | 480 | 0.03 to 0.05 | 0.14 |

- Core width range is the model's plug-flow and centre-line bracket for equal viscosities; a thick core between thin sheaths will sit outside it.
- The thread column applies Zhu's law to a 1 mm silicone tube with a water sheath. That is an extrapolation from a 0.58 mm glass capillary with different liquids. Treat it as a starting guess the loop then corrects.
- Outlet speed 5 to 38 mm/s, Reynolds 3 to 25, a few seconds from junction to bath [C].
- Thread length: 60 uL/min of core at 0.3 mm diameter is about 14 mm of thread per second [C].

**Protocol**

1. Mix 1 g sodium alginate into 100 mL water with a few drops of food dye; leave overnight to hydrate and lose bubbles.
2. Measure the lot: time 0.2 g through the core line alone at 400 mm head. Pick the matching rows above.
3. Prime the chip with water through the sheath inlets, outlet tube end in a dish of plain water.
4. Start the alginate. Watch the dyed core in the outlet channel. Change heads until the core is steady and off both side walls.
5. Move the tube end into the calcium dish. Collect 30 s of thread, lift it out, measure it on the stage micrometer.
6. Controller sets new heights for the requested diameter; repeat.
7. Before stopping, move the tube back to plain water and flush with sheath water for a minute.

**Camera.** In the chip: width of the dyed band across the 1.0 mm outlet channel. In the dish: thread diameter. Both are edge measurements; path length is irrelevant.

**AI adjusts.** Sheath height (coarse) and core height (fine).

**Failure modes**

- Calcium creeps up the outlet tube when flow stops and plugs it. Never stop flow with the tube in the bath; keep spare tube ends.
- The focused stream is squeezed from the sides only, so it touches the floor and the film. Expect a ribbon, not a round thread, unless the thick core is lubricated all round by the water (possible with a large viscosity contrast, not shown in any source read).
- Thread diameter turns out to depend mostly on the tube bore, as in the plain-needle study. Then the result is a null for "flow ratio sets diameter", worth knowing early.
- Alginate too thick for 600 mm of head. Shorten the core tube to 100 mm, or drop to 0.5%.
- Die swell and stretching in the bath change the diameter after the chip.

**Shopping** (both possibly on hand)

| Search term | About |
|---|---|
| `sodium alginate food grade` | $12 |
| `calcium chloride food grade` (also sold as Pickle Crisp) | $8 |
| `27 gauge blunt dispensing needle luer lock 1/2 inch` | $7 |

---

## 3. Steered mineral wall

**Pitch.** Two clear salt solutions flow side by side. Where they touch, a solid forms: a wall a few hundredths of a millimetre thick running down the middle of a channel one millimetre wide. Change the flow ratio and the next wall forms somewhere else. Same chemistry as "chemical gardens" and as the mineral chimneys studied at sea-floor vents.

**What the sources say**

- Precipitate membranes at the interface of co-flowing NaOH and metal chloride streams in Y-channels grow in one direction and thicken roughly as the square root of time. [snip, Steinbock and Batista groups; not opened]
- In a 0.5 mm Hele-Shaw gap, cobalt chloride (0.1 to 1.4 mol/L) injected into sodium silicate (0.25 to 6.25 mol/L) at 0.11 mL/s gives lobes, hairs, worms, filaments and spirals, chosen by concentration, within 15 s. [S, Haudin et al. 2014](https://ar5iv.labs.arxiv.org/html/1411.5099)
- Calcium versions exist: sodium carbonate or silicate (0.5 to 1 mol/L) into calcium chloride (1 to 2 mol/L), patterns depending on flow and concentration. [snip, PCCP 2019](https://pubs.rsc.org/en/content/articlehtml/2019/cp/c8cp07693f)
- No paper was found for calcium against carbonate or silicate in straight co-flow. Whether it gives a continuous wall or a stream of particles is not known.

**Chip** (`coflow_wall_chip`)

| Part | Width x depth | Length | Port |
|---|---|---|---|
| Two inlets | 0.5 x 0.3 mm | 15 mm each | (8, 6.5), (8, 18.5) |
| Main channel | 1.0 x 0.3 mm | 47 mm | outlet (67, 12.5) |

External: 30G needle in line with each inlet.

**Flow and timing** [C; B head fixed at 100 mm]

| A head (mm) | A : B (uL/min) | Interface from the A wall | Speed | Re | Time in channel | Diffusion blur at the outlet | Wall shear |
|---|---|---|---|---|---|---|---|
| 60 | 39 : 68 | 0.37 mm | 5.9 mm/s | 2.7 | 8.0 s | 0.13 mm | 0.12 Pa |
| 80 | 53 : 67 | 0.44 | 6.7 | 3.1 | 7.1 s | 0.12 | 0.13 |
| 100 | 67 : 67 | 0.50 | 7.4 | 3.4 | 6.4 s | 0.11 | 0.15 |
| 150 | 101 : 66 | 0.61 | 9.3 | 4.3 | 5.1 s | 0.10 | 0.19 |
| 200 | 135 : 65 | 0.68 | 11.1 | 5.1 | 4.3 s | 0.09 | 0.22 |
| 300 | 204 : 63 | 0.77 | 14.8 | 6.8 | 3.2 s | 0.08 | 0.30 |

Interface position assumes equal viscosities and a channel much wider than deep; at 3.3:1 expect a few percent departure. Wall shear is `6 mu Q / (w h^2)`, the wide-channel formula, which reads about 20% low at this aspect ratio [C]. That is the formula the first pass used; it is the standard parallel-plate result and is adequate here.

**Two runs on this chip**

- **First light, no chemistry:** blue-dyed water against clear water. The camera reads where the colour step sits; the controller is asked to put it at 0.3, 0.5, 0.7 mm. This is the laminar-interface task that Dressler et al. did with a trained controller (see prior art), so it is a fair like-for-like benchmark and it exercises the whole loop in seconds per step.
- **Wall:** A = calcium chloride 0.5 mol/L (55 g/L), B = washing soda 0.5 mol/L (53 g/L anhydrous) or water glass diluted 1:4. Start both flows with plain water, establish the interface, then switch both syringes to the salts.

**Camera.** Brightfield: the solid scatters light and shows as a dark line on a bright channel. Measure its position across the channel and its thickness along the channel, frame by frame.

**AI adjusts.** A head. Targets: place the wall at a requested position; then a second wall at a second position.

**Failure modes**

- Loose particles instead of a wall (carbonate may do this; silicate is the alternative).
- Once a wall exists it separates the streams and the liquid interface no longer moves freely. Then "steering" means where the next section forms, not moving the existing one. This is not predicted.
- Solid blocks the channel or the outlet. Treat chips as single-use; the Formlabs paper puts resin at about $2 a chip [S].
- Water glass is strongly alkaline (eye protection). Do not use the cobalt chloride of the published work: it is a skin sensitiser and suspected carcinogen.

**Shopping**

| Search term | About |
|---|---|
| `calcium chloride food grade` | $8 (shared with test 2) |
| `washing soda sodium carbonate` | $6 |
| `sodium silicate solution water glass` | $12 |

---

## 4. Acidity by flow-ratio titration (first light for the titration chip)

**Pitch.** Same chip and loop as test 1. Diluted vinegar, lemon juice or a clear soft drink against baking soda with an aquarium pH indicator in it. The stream is blue while soda is in excess and yellow once acid is.

**Sources.** Tanaka's feedback flow ratiometry was demonstrated on exactly this: 0.1 mol/L HCl against NaOH containing bromothymol blue, read at 616 nm through 1 mm [S, link in test 1]. A teaching chip ran 1 mol/L acetic acid against KOH at 33 uL/min total [snip, Greener et al., Lab Chip 2012](https://pubs.rsc.org/En/content/articlelanding/2012/lc/c2lc20951a).

**Recipe** [I, C]

| Stream | Recipe |
|---|---|
| Titrant | Baking soda 1.68 g/L (20 mmol/L) + aquarium pH test drops (bromothymol blue [M]) until clearly blue in a 2 mm layer |
| Sample | White vinegar 5% (0.83 mol/L) diluted 1:40, about 21 mmol/L. Lemon juice 1:40; clear soda undiluted and degassed. |

Keep both under about 25 mmol/L so the carbon dioxide released (about 10 mmol/L after mixing) stays dissolved; water holds roughly 33 mmol/L at one atmosphere [M]. Stronger solutions would make bubbles in the mixer.

**Signal.** The indicator concentration is free to choose, so the path length is not a limit: 0.5 mmol/L at an epsilon of about 3.7e4 [M] is 0.9 absorbance at 0.5 mm [C]. Read the red channel (blue form absorbs near 616 nm) or the hue.

**Flow, timing, chip, loop:** identical to test 1.

**Failure modes.** Bubbles from carbon dioxide; indicator too dilute straight from the kit; cola colour hides the indicator (use clear drinks).

**Shopping.** `API freshwater pH test kit` ($8), `baking soda`, `white vinegar`.

**Weaker variant: water hardness.** The API GH reagent is 1 to 5% tetrasodium EDTA with the indicator already in it, pH about 11, and causes serious eye damage [S, API SDS](https://cdn.shopify.com/s/files/1/0259/5028/9980/files/API-34-Hardness-SDS.pdf). Tap water needs roughly 1 part reagent to 10 parts sample, which dilutes the dye about twentyfold below what the kit tube shows [C]. Workable for artificially hard water (Epsom salt), marginal for tap water.

---

## 5. Saliva amylase clock

**Pitch.** Spit contains an enzyme that digests starch; people differ severalfold in how much. Starch plus iodine is blue; once the starch is digested the blue goes. The chip mixes diluted saliva with starch, and the controller finds the flow at which the blue has just gone by the time the liquid reaches the pad. That travel time is the person's number.

**Sources.** Classroom protocols dilute saliva so the blue disappears in 3 to 15 minutes; a flow-injection method used 100 ppm starch and 20 ppm iodine [snip]. No microfluidic version was found.

**The obstacle** [C]. The enzyme is a large molecule (D about 7e-11 m2/s by Stokes-Einstein). Crossing 0.3 mm takes about 390 s for 95%; the titration chip's 50 s is far short. Options:

- A dedicated mixer 0.25 mm wide, 0.6 mm deep, 600 mm long (90 uL): 270 s needed, reached at about 20 uL/min total with 32G restrictors at roughly 60 mm head.
- Or the split-and-recombine mixer already drafted in `designs/mixer_sar.py`, which is untested.

**Loop.** All three reservoirs (saliva, starch, iodine added just before the pad) move together on one bar, so ratios stay fixed and only the travel time changes. One knob.

**Failure modes.** Mixing incomplete, so the blue never clears; saliva strings block 0.25 mm channels (dilute 1:20, filter); amylase keeps working in the waiting syringe only if premixed, so it must not be.

**Shopping.** Nothing beyond test 1.

---

## 6. Dye out of milk with no filter (H-filter)

**Pitch.** Milk with a dye in it flows beside clean water. Dye molecules are small and wander across; fat and protein particles are large and stay. The clean stream leaves coloured but not cloudy. It is how a dialyser separates small from large.

**Sources, and corrections**

- The Yager tutorial page has no experimental numbers. It shows simulations only: 40 um inlets, 125 um/s, biotin D = 340 um2/s against albumin 65 um2/s. [S, tutorial](https://faculty.washington.edu/yagerp/microfluidicstutorial/hfilter/hfilterhome.htm)
- The original device, per the patent: channels about 10 um deep, driven by under 3 cm of water, fluorescein crossing in about 0.2 s while 0.5 um beads did not cross; result reported qualitatively, no extraction percentage. [S, US 5932100](https://patents.google.com/patent/US5932100)
- **Correction:** the first pass cited the tutorial for a dye-from-milk demonstration. Neither source shows milk, and neither gives a contact time for a 0.25 mm gap; the "60 s" is our own `x^2 / 2D` [C], which stands.
- **Density layering is documented.** Side-by-side streams of different density turn until the heavier lies underneath, in channels of 0.25 to 1 mm, independent of inertia. [S, Yoon et al., Lab Chip 2005](https://kenis-group.chbe.illinois.edu/Publications/2005/yoon_2005_interfaceliquidsdifferentdensities.pdf) Applying their correlation to milk against water (about 30 kg/m3 heavier) in a 0.5 mm channel gives 15% of the width turned over at 1 mm/s and about half at 0.1 mm/s [C, extrapolated below their speed range].

**Numbers for this bench** [C]

| Quantity | Value |
|---|---|
| Contact channel | 0.5 x 0.5 mm, 300 mm meander, 75 uL, splitting to two equal outlets |
| Dye across the full width, 95% | about 190 s at D = 4e-10 |
| Total flow for that | about 24 uL/min (12 per inlet) |
| How to get it | 32G needle on each inlet at about 80 mm head |
| Most the clean stream can gain | half the dye (equal flows, full equilibrium) |

**Fix for layering** [I]. Add 8 g sugar per 100 mL to the water so its density matches milk (about 1.03 g/mL), or stand the slide on its long edge so the heavier stream is already underneath and view from the side.

**Camera.** In each outlet: colour (dye) and darkness (milk scatters light, so it looks dark in transmitted light). The score is dye gained against cloudiness gained.

**AI adjusts.** Both heads together (contact time), then the ratio (how much of the width the milk takes).

**Failure modes.** Layering; flows this slow are at the limit of what can be weighed; unequal outlet tubes change the split; the film sags over nothing here, but 32G needles block on milk fat (use skim).

**Shopping.** `32 gauge blunt dispensing needle luer lock 1/2 inch` ($8), skim milk, sugar.

---

## 7. Self-calibrating nitrite test

**Pitch.** Three inlets: a nitrite standard, clean water, reagent. The controller sweeps the standard-to-water ratio to draw its own calibration curve, then the water inlet is swapped for aquarium or pond water and read off the curve.

**Sources**

- **Colour development time, the point the first pass left open.** With a premixed single reagent, 90% of the colour takes 112 to 260 s and completion up to 20 min, at about 70% of the full yield. Adding sulfanilamide first and the coupling agent second reaches 90% in under 20 s, epsilon about 53,000 L/mol/cm at 543 nm. [S, Pai et al., ACS ES&T Water 2021](https://labs.rcec.sinica.edu.tw/mbl/source/publications/SCPai_2021_ACSESWater.pdf)
- The API kit is one bottle, 5 drops per 5 mL, "wait 5 minutes", range 0 to 5 ppm nitrite [S, API instructions](https://image.chewy.com/is/content/catalog/94475_UseAndCareInstructions._V1503495331_.pdf). One bottle implies premixed, so the slow case [I].
- Research nitrite chips use 300 um channels with 25 mm optical cells for sub-micromolar levels [snip, Sieben et al. 2010]. Aquarium levels are 100 to 1,000 times higher.
- Standard: curing salt (Prague Powder #1) is 6.25% sodium nitrite [S, Wikipedia](https://en.wikipedia.org/wiki/Curing_salt); 1.00 g/L gives about 42 mg/L nitrite [C]. It is dyed pink, so blank against it.

**Signal** [C]

| Nitrite | 0.5 mm path | 2 mm pad |
|---|---|---|
| 1 ppm (22 umol/L), premixed kit | 0.04 | 0.16 |
| 5 ppm | 0.2 | 0.8 |

Readable at a 2 mm pad in the green channel; marginal in a 0.5 mm channel below 1 ppm.

**Consequence for the design.** Channel residence is tens of seconds and the kit needs minutes, so each point is stop-flow: fill the pad, close the outlet stopcock, wait 5 minutes, read. Five calibration points take about half an hour. The first pass's judgement that a tree-shaped gradient generator is too slow at 0.5 mm stands on the diffusion table above.

**Chlorine by DPD is a worse fit.** It reacts at once and must be read within a minute [S, Hach method 8021](https://cdn.shopify.com/s/files/1/0529/9529/3345/files/DOC316.53.01023.pdf), but tap-water levels (0.2 to 2 mg/L) give 0.002 to 0.03 absorbance at 0.5 mm and at most 0.12 at 2 mm [C]. Plastic also consumes chlorine (Hach: "do not use plastic containers").

**Failure modes.** Three gravity inlets interact; slow; faint; the lay result is weak next to tests 1 to 3.

**Shopping.** `API nitrite test kit` ($9), `Prague powder #1 curing salt` ($8).

---

## 8. Cell shear: glowing algae (and what else can honestly be seen)

**Pitch.** Certain sea algae flash blue when water shears them. Run them through the co-flow chip in a dark room and raise the flow until they light up.

**Sources**

- Flash thresholds in laminar pipe flow are 0.02 to 0.3 N/m2 across four species; about 0.3 for *Lingulodinium polyedrum*; flashes saturate above about 1 N/m2; light output runs down under sustained shear. [snip, Latz and Rohr abstracts](https://www-archiv.fdm.uni-hamburg.de/b-online/library/bioluminescence/Abstracts.html)
- The co-flow chip (test 3) with one liquid gives 0.07 to 0.30 Pa between 50 and 200 mm of head [C]. That range overlaps the published thresholds.

**Catches.** Brightfield cannot show this; it needs darkness and a sensitive or long-exposure camera, and the USB microscope's sensitivity is unknown. *Pyrocystis fusiformis*, the species sold to hobbyists, is up to about 1 mm long [M] against a 0.3 mm deep channel, flashes only in its night phase, and costs $25 to 40 with several days' shipping [M].

**What brightfield can and cannot show for other cells**

| Organism | Can be seen | Cannot be seen here |
|---|---|---|
| *Euglena* (40 to 50 um) | Swimming, turning away from side light within seconds in a 170 um deep chamber at 4.4 um resolution [S, LudusScope](https://riedel-kruse.arizona.edu/sites/default/files/2021-08/Kim%20RiedelKruse%20LudusScope%202016.PDF) | A shear response. The control knob is light, not flow, so it does not use the flow loop. |
| Vinegar eels (about 1 mm long, swim about 0.4 mm/s) [snip, arXiv 2101.06809](https://arxiv.org/abs/2101.06809) | Whether they hold position against a flow; 0.4 mm/s in a 1 x 0.5 mm channel is 12 uL/min [C] | Any published behaviour in channels; none was found. |
| Baker's yeast (5 um) | Cells, budding, clumping | A shear effect. No source was found showing a visible response at shear reachable here; the first pass's "expect a null" stands. |
| Pollen (20 to 100 um) | Grains; tubes growing over hours (Impatiens reported as fast [snip]) | Inertial sorting, which needs about 1 mL/min and pumps. |
| Mammalian or endothelial cells, blood | Nothing | No culture hood, no blood. Physiological shear (0.1 to 2 Pa [M]) is reachable, but there is nothing to shear. |

**Shopping.** `bioluminescent dinoflagellates Pyrocystis fusiformis culture` ($30); `Euglena gracilis live culture` ($12); `vinegar eels live culture` ($10).

---

## Not feasible here, and why

| Idea | Why not on this bench, this week |
|---|---|
| Viscous fingering control | The cited arXiv 1901.00288 is Morrow, Moroney and McCue, a purely numerical study of preset injection schedules [S, arXiv](https://arxiv.org/pdf/1901.00288v1); the first pass read it as a control experiment. Published experiments use plates 12 to 35 cm across with motorised stages or gas valves, all on preset or passive schemes ([S, Zheng, Kim, Stone 2015](https://www.osti.gov/servlets/purl/1390174); [S, Pihler-Puzovic 2012](https://pierreillien.github.io/files/Illien_1.pdf); [S, Bongrand and Tsai 2018](https://ar5iv.labs.arxiv.org/html/1806.00494)). A 20 mm printed cell with a 0.4 mm gap holds about 126 uL and a run lasts about 6 s [C]; gravity gives constant pressure, under which the front speeds up, the opposite of the stabilising schedule [I]; and the film lid is compliant. No camera-feedback control of fingering was found in the search, so it may be open ground once pumps arrive, but that is "not found", not "shown absent". |
| Co-flow viscometer | Under gravity feed viscosity cancels out of the interface position (section 2 above). Needs pumps. |
| Sweat chloride | Published patches use silver chloranilate or mercury-based chemistry [S, Koh et al. 2016](https://rogersgroup.northwestern.edu/files/2016/stmepiufl.pdf); [snip, IEEE Spectrum]. Chloride strips are about $90 for 40 [snip]. Silver nitrate stains and is not a store item. |
| Sweat rate by fill length | Physically possible (a 0.3 x 0.3 mm channel advances 11 mm per uL [C]; skin gives 1 to 12 uL/h through a 10 mm2 inlet [S, Koh]). But it needs a skin-safe seal and fully cured resin against skin, 20 to 60 minutes of exercise, and gives a controller nothing to adjust. |
| Sweat or saliva pH | Feasible as a strong-indicator colour read, but it is a single reading with no flow knob. |
| Phosphate, iron, ammonia, nitrate, protein (aquarium and soil kits) | Roughly 0.01 absorbance at 0.5 mm at kit-level concentrations [C, with epsilon values from memory]; several need 3 to 10 minutes. Soil N-P-K kit chemistries could not be confirmed. |
| Glucose by Benedict's, caffeine, lead kits | Needs heat; no visible chemistry; not researched further. |
| Roots or seedlings along a gradient | Published root chips use 100 um deep channels and Arabidopsis over several days [snip, Grossmann 2011](https://doi.org/10.1105/tpc.111.092577). Cress or radish would need 1 mm channels and still several days. |
| Hydroponic dosing | The useful reading is conductivity, which needs electrodes. |
| Liesegang rings | Hours to days in gel. |
| Spiral inertial sorting, capillary circuits, lateral displacement arrays, double emulsions, endothelial shear | As judged in the first pass; nothing read changes those. |

---

## Prior art for the pitch

**Summary.** No source that could be opened shows a general-purpose language model closing a live image-to-flow loop on a channel (continuous-flow) chip. Every ingredient has prior art, and one 2026 paper does it for a different kind of chip.

| System | What controls | What it senses | Live loop? | Language model? | Single-phase channel flow? |
|---|---|---|---|---|---|
| Siemenn et al. 2022 [S, arXiv 2105.13553](https://arxiv.org/abs/2105.13553) | Gaussian-process Bayesian optimisation; classical image code scores droplets | Camera | Batch: 60 samples, about 139 s each, 2.3 h. Whether software or a person set the pressures is not stated. | No | No (droplets; optimises circularity and yield, not size) |
| Artificial Chemist, Epps et al. 2020 [S](https://par.nsf.gov/servlets/purl/10165734) | Neural-network ensemble + Bayesian optimisation choosing recipes | In-line absorption and emission spectra | Yes, per experiment | No | No (segmented flow in tubing) |
| AlphaFlow, Volk et al. 2023 [S](https://par.nsf.gov/servlets/purl/10420940) | Reinforcement learning over 20-step reagent sequences | In-line spectra | Yes, per injection | No | No (one oscillating droplet) |
| COMET, Chan et al. 2025 [S, doi 10.1038/s41565-025-01975-4] | Transformer predicting nanoparticle efficacy | Plate assays | No, offline | No | No chip (liquid handler) |
| MIT lipid nanoparticle loop, Devos et al., ACS Nano 2026 [S, press release only](https://www.eurekalert.org/news-releases/1145750) | Not stated there (a snippet says Bayesian optimisation) | Light scattering for size | Yes | No | Flow mixing; mixer type not verified |
| DropMicroFluidAgents [S, arXiv 2501.14772](https://arxiv.org/abs/2501.14772) | Small open language models answering questions, writing prediction code and CAD scripts | Nothing | No hardware at all | Yes | Not applicable |
| uDropAI, Guo et al. 2024 [S](https://pmc.ncbi.nlm.nih.gov/articles/PMC11427450/) | Segmentation network + state machine | Camera | Yes | No (named as future work) | No (electrode-driven droplets) |
| Li et al., IEEE RA-L 2026 [S, abstract only, doi 10.1109/LRA.2026.3674635] | Language model plans droplet paths; camera feedback corrects routing | Camera | Yes | Yes (which one, and whether it sees images itself, not verified) | No (electrode-driven droplets) |
| Dressler et al. 2018 [S, ACS Omega 3, 10084, PMC6644574] | Deep Q-network and episodic control, trained on the device | Microscope camera, 84 x 84 frames, 1.5 to 2.5 Hz | Yes | No | **Yes**: positions the interface of two co-flowing streams; also droplet size |
| Kuczenski et al. 2007 [snip, Lab Chip 7, 647] | Feedback on inlet pressure | Not verified | Yes | No | Yes (interface position) |
| Joshi et al. 2026, poster [S](https://www.nanoge.org/proceedings/MATSUSFall26/6a64ad370436ab11b69152e8) | Pretrained vision-language model | USB camera on a pipette dial | Yes | Yes | No flow |
| AgentChemist, Wei et al. [S, arXiv 2603.23886] | Vision-language supervisor, robot arm | Cameras + pH probe | Yes | Yes | No (titration in a beaker, endpoint by probe) |

**A claim the sources support.** "To our knowledge, the first demonstration of a general-purpose multimodal language model, with no task-specific training, acting as the live controller of a continuous-flow channel chip: it reads the microscope images itself and sets the flows, on 3D-printed, gravity-fed hardware."

**Claims the sources contradict**

- "First closed-loop microfluidics" (Kuczenski 2007; Dressler 2018; Siemenn 2022).
- "First AI control of a chip from camera images" (Dressler 2018; uDropAI 2024).
- "First vision feedback on a laminar interface" (Dressler 2018 did exactly this with a learned controller).
- "First language model in microfluidics" (DropMicroFluidAgents).
- "First language model in a microfluidic control loop with a camera" (Li et al. 2026, for electrode-driven droplets). The claim must say channel or continuous flow.
- "First vision-language model closing a loop on cheap lab hardware" or "watching a titration" (Joshi 2026; AgentChemist 2026).

**The objection to expect.** Dressler's authors say a PID controller could do their tasks. The same is true of the interface task in test 3 and probably of the titration search. The defensible ground is generality and zero training: one model, given only a sentence, running a titration, a thread spinner and an interface task on three different chips. To claim control quality, run a PID or bisection script on the same chip and report both.

---

## Could not verify

- Full text of the vitamin C paper device (link dead), of Li et al. 2026, of Brody and Yager 1997, and of several publisher-blocked papers marked [snip].
- Any extinction coefficient for starch-iodine (a source states none is reliable), and any measured camera absorbance floor.
- Whether iodine stains cured Clear V5 or the film adhesive.
- Viscosity of food-grade sodium alginate at 1%.
- Diffusion coefficients of named food dyes.
- Whether calcium with carbonate or silicate forms a continuous wall in straight co-flow.
- Open-channel print limits on the Form 4 (the Formlabs paper covers enclosed channels only: reliable at 0.7 mm, 0.5 mm with care, about half of test prints succeeding [S](https://formlabs.com/white-papers/desktop-millifluidics-with-sla-3d-printing/)).
- Needle bores, and therefore every flow rate here to better than about a factor of 1.5.
- All prices.
