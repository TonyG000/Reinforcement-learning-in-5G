# Pre-registration for the testbed comparison (overnight 6; written Tue 20 Oct 2026 13:50 Africa/Cairo, before any testbed run)

Objective: score6 = -gaming late-or-lost % - 100 x [voice late-or-lost % > 1 %], per 10-s window live and per run in tables; best-effort delivery is logged, not scored; budgets 20 ms for voice and gaming. Regimes by voice+gaming load: light < 0.65, near capacity 0.65 to 1.0, overload > 1.0.

Arms (all frozen before the runs; nothing is tuned after seeing testbed results):
1. best single safe setup (fixed; the setup with the best mean score6 on the training mixes without a voice violation on any training seed; results/v6/step0.json);
2. dead band: strict priority with drop late below lo, guaranteed-rate WFQ with drop late above hi, hold in between (results/v6/deadband.json);
3. UPF agent: the direct-method policy retrained on rescored heuristic logs (results/v6/route4/dm_v6.pkl), argmax inside the family F (results/v6/family_v6.json), one decision every 10 s, installed after the same proposal twice in a row;
4. emulated PCF agent: the same model, argmax inside the 8 PCF-reach generous drop-late setups, one decision every 60 s (ASSUMED decision interval), installed at once.

Story: 5 segments of 4 min (20 min), results/v6/story_A.json (order seed 20261020) and story_B.json (seed 20261021), all four arms on the same recorded packets, random run order.

Criterion: the UPF agent wins if its mean score6 over the 10-s windows of the story beats BOTH the best single safe setup and the dead band, with a paired block-bootstrap 95 % confidence interval (blocks of 3 consecutive windows, 2000 resamples) that excludes zero for each comparison, AND it has no more windows with voice late-or-lost > 1 % than the dead band. Ties are reported as ties. The PCF-versus-UPF comparison is descriptive (same model, smaller action set, slower decisions). No oracle gaps are computed on the testbed and no extrapolation beyond the 20-minute runs is made.

Reported per arm: share of 10-s windows with voice late-or-lost > 1 %, mean gaming late-or-lost %, mean score6, voice and gaming delivery ratio and late fraction over the run, best-effort delivered (informational), switches per hour; overall and per condition (light, near capacity, overload).
