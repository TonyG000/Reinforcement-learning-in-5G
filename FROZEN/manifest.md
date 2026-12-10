# FROZEN manifest (tag frozen-v4), written Tue 20 Oct 2026 00:45 Africa/Cairo, before any test result was read

## Generators and seeds
- UNIFORM training pool: {'sampler': 'overnight.grid.train_mixes(n=192, seed=2026)', 'seeds': [11, 12, 13, 14, 15], 'note': 'first 144 keys = run 2 train144 (tables reused)'}
- curriculum: {"round1": {"seed": 4411, "n_cand": 1000}, "round2": {"seed": 4412, "n_cand": 1000}}; 50 mixes; training seeds 11-15
- T-A: {"seed": 4401, "tries": 322, "counts": {"light": 69, "near capacity": 41, "overload": 40}, "heavy": 44}; T-B: {"seed": 4402, "tries": 116}; T-W: {"seed": 4420, "n_cand": 1814, "tries": 2000000, "top": 70, "random": 30}
- test seeds A = 1..5, B = 6..10; halving: seed 1 on all 528 + shared queue, keep top 60 + best per structure + mandatory set; V1 seeds 16..25
- dedup: no other mix within 0.025 intensity and 1.5 pp on both shares (DECISIONS4 9); regimes by achieved voice+gaming load (0.65, 0.95)
- noisy states: windows 3..30 s of every seed (results/v4/states.json, sha c871f3c790ed)

## Rule R* and surrogate
- {  "rstar": "R2 (strict priority + class policer)",  "r4_a": 0.91,  "r4_b": 0.0,  "training_score": {   "strict priority": -26.029460886641285,   "shared queue": -109.62136958677685,   "R0 (run 1 rule)": -18.01375570247934,   "R1 (theta 0.91)": -17.644346671765252,   "R2 (strict priority + class policer)": -13.571648985814837,   "R3 (theta 0.95, class policer)": -24.41569848994707,   "R4 (a 0.91, b 0.0)": -16.91737229159996  },  "n_mixes": 242 }
- surrogate: {  "rstar": "R2 (strict priority + class policer)",  "n_mixes": 242,  "spearman_heldout": 0.8889202375270562,  "gap_mean": 9.538367332922276,  "gap_p90": 13.41522,  "gap_max": 25.240019999999998,  "mixes_with_gap_ge_1": 228 }

## Family F (route 1)
- {  "F": [   "1pc|-|SP|FIFO|late|class",   "4pc.JSQB-flow|OHOL|WFQ-pdb|FIFO|late|none",   "4pc.RR-flow|RR|SP|FIFO|late|none",   "1pc|-|SP|FIFO|tail|none",   "1pc|-|WFQ-prio|FIFO|late|none",   "1pf|RR|WFQ-pdb|FIFO|tail|none",   "1pc|-|WFQ-gbr|FIFO|late|none",   "1pf|RR|WFQ-prio|FIFO|tail|none",   "1pf|RR|WFQ-gbr|FIFO|tail|none",   "1pc|-|WFQ-pdb|FIFO|late|flow",   "1pc|-|WFQ-pdb|FIFO|late|class",   "1pc|-|WFQ-gbr|FIFO|late|flow"  ],  "rstar": "R2 (strict priority + class policer)",  "rstar_picks": [   "1pc|-|SP|FIFO|late|class"  ],  "oracle_set_share": {   "1pc|-|SP|FIFO|late|class": 0.04132231404958678,   "4pc.JSQB-flow|OHOL|WFQ-pdb|FIFO|late|none": 0.7479338842975206,   "4pc.RR-flow|RR|SP|FIFO|late|none": 0.6900826446280992,   "1pc|-|SP|FIFO|tail|none": 0.6446280991735537,   "1pc|-|WFQ-prio|FIFO|late|none": 0.5991735537190083,   "1pf|RR|WFQ-pdb|FIFO|tail|none": 0.5371900826446281,   "1pc

## Models (FROZEN/models/<pool>/, sha256 prefix)
- uniform/hgb_cls_s0.pkl: 738075583ddf
- uniform/hgb_reg_s0.pkl: a7db791a6c15
- uniform/knn_s0.pkl: 67ac95dd055f
- uniform/mlp_reg_s0.pkl: e6bc57c373f8
- uniform/ppo_s0.zip: 731ef2a88aa8
- uniform/rf_cls_s0.pkl: ef6f64145318
- uniform/train_log_s0.json: 740f44b4c469
- uniform training log: {  "n_mixes": 192,  "n_states": 26880,  "seconds_sklearn": 246.67934322357178,  "weights": {   "min": 1.0,   "max": 1.0,   "mean": 1.0  },  "ppo": {   "bc_accuracy": 0.8718006014823914,   "bc_loss": 0.43494534492492676,   "ppo_updates": 150,   "ppo_seconds": 43.0243136882782  } }
- curr/hgb_cls_s0.pkl: 5f23313f9cd7
- curr/hgb_reg_s0.pkl: 789f07ae0782
- curr/knn_s0.pkl: 5bc10a74688b
- curr/mlp_reg_s0.pkl: e9a3267039e4
- curr/ppo_s0.zip: 9ee82676bef5
- curr/rf_cls_s0.pkl: da0484827ab7
- curr/train_log_s0.json: 7c89b5a2ac5f
- curr training log: {  "n_mixes": 242,  "n_states": 33880,  "seconds_sklearn": 568.3584005832672,  "weights": {   "min": 0.05,   "max": 5.05,   "mean": 4.738499256198346  },  "ppo": {   "bc_accuracy": 0.832851231098175,   "bc_loss": 0.3848794996738434,   "ppo_updates": 150,   "ppo_seconds": 453.17281556129456  } }

## Hyper-parameters
- kNN K = 3 on the nominal state; random forest 300 trees; boosted classifier 200 iterations; boosted regressor 528 x 60 iterations on 6000 states (multi-output); MLP regressor 128x128, 300 iterations; PPO: behaviour cloning 2000 epochs (cosine schedule) then MaskablePPO 150 updates x 256 steps, lr 1e-4, entropy 0.001, clip 0.1, gamma 0, net 128x128, logit mask = corrected v2 masks; curriculum pool weights = clip(R* gap, 0, 5) + 0.05
- hybrid (route 1): contextual Thompson sampling, Bayesian ridge per arm (prior strength and margin from results/v4/online/hybrid_tuned.json, tuned on grid schedules 900-903 at G1(1.0), DEVIATIONS 1), noise 3.0, bootstrapping p_switch 0.9, fallback 3/6; LinUCB alpha 0.5, lambda 5; PPO over F warm start (BC 1500 epochs), lr 1e-4, entropy 0.001, clip 0.1
- route 3a: hysteresis (d, m) tuned on training schedules; PPO gamma 0.95, 200 episodes per (kappa, p), net 64x64; route 4: HGB learners, propensity clip 20

## Criteria
- as in FROZEN/prereg.md (unchanged)
