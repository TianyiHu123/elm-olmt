# Three-Stage Surrogate - Current Handoff

## Campaign and Live State

- Branch: `feature/three-stage-surrogate`; bootstrap parent HEAD `5905b4795c0e4533ab387fb172a18753a373a5b2`.
- Iter018: Status: `completed`; Phase: `closed`; work type `implementation`; result `pass`; decision `generalized_hardening_validated`.
- Campaign plan `development/three_stage_surrogate/PLAN.md` SHA-256 `4c1856e1ec9979b6ecb95f27e26f1717b0c8617c0f504410617f696d875b9ec0`; alignment `aligned`, deviation `none`. The user-directed durable campaign amendment was completed separately before this identity was locked. Historical Iter001-017 reports and plan identities remain unchanged.
- Active job scope: none. Active monitoring: none. Jobs `24887259`, `24887289`, `24887363`, and `24887402` have authoritative terminal `COMPLETED 0:0` parent/batch/extern records. No retry or cancellation occurred.
- The user's approved package plus four additional correction retries authorized eight shared retries and at most 12 submissions, in-scope code/resource corrections, independent reviews, bounded Puma execution, and one scoped local no-push closeout commit. Four planned submissions completed; no retry budget was used. No production PPE2 or MCMC execution was authorized.

## Evidence and Decision

- Reviewed Iter018 execution source manifest SHA-256 `66074f4034dbcb691afb5fc6639ec10382611509bcd0e1aec622a5fa100573bf`. Compact report: `development/three_stage_surrogate/iterations/iter018.md`; summary and evidence hashes: `development/three_stage_surrogate/summaries/iter018/`.
- Four-site fixture scanned 4,037,548 scientific values and passed 22 prior plus 12 new negative cases for masks, support, units, targets, mismatched artifacts, release identity, windows, fit scope and fixture status. Two 4/2 repetitions and 20 site/output comparisons between in-memory and caller-owned-array prediction at `member_chunk=16` had zero maximum difference. Fixture extension SHA-256 `39b46d0e578c0bbd3dd14b655f51ac570d915d6bd01ae7a4cc368e01609f9c2b`.
- PPE1 oracle report reproduced the historical SHA-256 `5263689073f7a41aee9c7f36ab7bf2acceae82d6b84c6e0045c0fdaf0954aae8`: 45/45 comparisons, zero maximum absolute difference at fixed `rtol=atol=1e-6`. The MCMC-style 16-member `member_chunk=16` array path matched all five outputs with exact GPP gate and target-free provenance; extension SHA-256 `687ddab20f7d89c7dd684e7306f8eb0c388d273d66b73c12ccb048059146aa7a`.
- Bounded fixture-derived GPP/SR benchmark used 2M/16M rows and two MLP iterations; report SHA-256 `a684b84b18bd2f051d4fc1c11dd15bc942a56216d29a1516bb9b5e841efa6c23`. Job `24887402`: 5:03 wall, 4:28.913 TotalCPU, `7581868K` batch MaxRSS, 2.88 GB peak scratch. Total retained Iter018 external root is 26,618,153 bytes, below 2 GiB. Scikit-learn fitting used memory beyond mapped files.
- Independent read-only package review passed after corrections; fixture and PPE1 parity reviews passed; benchmark review `pass_with_concerns` recorded 50 ms RSS sampling, repeated fixture rows and only two MLP iterations; resource and MCMC handoff review passed. Four-record closeout validator SHA-256 `fe25ca871e2afa2ecf078766e061d50439304c23d9a7667cc246fed7d2412afc` returned `ITER018_FOUR_RECORD_VALIDATE_PASS`; the exact command and output are in the Iter018 report. Technical evidence does not establish production PPE2 skill or full-campaign resource safety.
- The Iter015 two-site fold peak was `38478540K`, Iter016 two-site all-development refit peak `43654448K`. With illustrative 61,320-hour model windows at four sites, 655/164 training/validation rows are 160,658,400/40,225,920 and 819-member refit rows are 200,884,320. A model window beginning after 720 history hours requires at least 62,040 forcing hours. Actual configured windows control rows.

## Conditional Puma Resource Recommendation

- Four-site development baseline: 32 CPUs, 160 GB, 24 h, 100 GiB peak scratch.
- Twenty full-chain robustness leaves: 32 CPUs, 160 GB, 24 h and 100 GiB scratch per leaf; `%4` only with 128 CPUs, 640 GB memory and 400 GiB aggregate scratch available.
- All-development refit: 40 CPUs, 200 GB, 24 h, 100 GiB scratch. Separate fixed-test evaluation: 16/80/8 h/20 GiB. Aggregation: 24/120/8 h/30 GiB. Release validation: 16/80/4 h/10 GiB.
- Puma's 5 GB per CPU entitlement makes fit CPU counts mainly memory-driven; effective benchmark computation was about one CPU. These are provisional shapes, not approval for production work. Full fitting convergence, real data and actual windows need a new bounded pilot and contract. Details: `summaries/iter018/resource_characterization.md`.

## MCMC Compatibility and Boundaries

- Additive candidate profile `validated-coupled-generalized-iter018-hardening-v1` and exact source identities are in `summaries/iter018/mcmc_compatibility_handoff.md`. The independent MCMC worktree was inspected read-only on `feature/mcmc-optimization` HEAD `94bf1273ffc73e772932236809fee37a9600f22d`. Its PPE1-only loader/prior and ABBY/JERC 61,320-hour/720-hour observation restrictions remain. The published PPE1 `validated-coupled-release-v1` identity, release manifests, fixed-test oracle, Iter015 uncertainty linkage and Iter017 compatibility evidence remain unchanged.
- No PPE2 production ingestion, snapshot, fit, robustness, fixed-test production evaluation, hyperparameter tuning, release publication, MCMC merge/change/run, historical release mutation, or push occurred. The legacy PPE1 `params` directory dependency remains.
- Campaign-plan amendment recommendation: `none` after the separate approved consolidation. No subsequent iteration or production/MCMC runtime is authorized by this closeout.

## Next Action

Iter018 is terminal. Any production PPE2 or MCMC integration work requires a new consolidated workflow proposal and explicit approval; use the conditional resource report and additive compatibility handoff as inputs.
