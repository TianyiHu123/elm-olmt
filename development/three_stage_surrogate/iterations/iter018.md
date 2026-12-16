# iter018 - Generalized surrogate hardening and resource characterization

## Status

- Iteration ID: `iter018`; work type: `implementation`.
- Run slug: `three_stage_surrogate_iter018_hardening_resources`.
- Status: `completed`; Phase: `closed`.
- Site profile: `development/hpc/puma.md`; host: `junonia.hpc.arizona.edu`.
- Started: `2026-11-30T23:15:31-07:00`; closed: `2026-12-01T00:14:23-07:00`.

## Campaign Plan Alignment

- Campaign plan: `development/three_stage_surrogate/PLAN.md`.
- Locked SHA-256: `4c1856e1ec9979b6ecb95f27e26f1717b0c8617c0f504410617f696d875b9ec0`.
- Phase: technical hardening after generalization, before PPE2 production preparation.
- Alignment: `aligned`; deviation: `none`. Earlier iterations retain their locked identities.

## Approved Proposal and Runtime Contract

- Exact user response: `Approved the complete package with additional 4 retry budgets for the corrections without changing the scope of this iteration, including code debug, slurm resources allocation adjustment and any related fixations for failed job.`
- Recorded at `2026-11-30T23:15:31-07:00` Puma local time. This approves the complete planning-only proposal in `handoff/CURRENT.md` at the locked plan hash, with the additive correction authority below. No production work is authorized.
- Goal: enforce scientific input and artifact/configuration integrity, restore bounded memory use, preserve PPE1 and MCMC-facing prediction behavior, and measure bounded resource use. Five finite work units: implementation/review, preflight, four-site fixture, PPE1 parity, synthetic benchmark and closeout. Four sequential planned submissions. Stop on failed immutable gate, uncorrectable or outside-scope failure, cap threat, or unaccounted job.
- Inputs: Iter017 source/fixture/oracle and MCMC handoff, Iter015/016 implementation and accounting, PPE1 snapshot/split/release/uncertainty identities recorded in `CURRENT.md`, read-only MCMC branch, Puma profile. Revalidate source and artifact hashes before runtime. PPE1 `params` dependency remains.
- Scope: binding of actual train and excluded validation members, configured windows, release name, all-development fit scope, fixture status and repetition; full chunked scientific validation before snapshot publication; generalized memmap/incremental scaler and bounded prediction; shared `predict` and `predict_to_arrays`; preserved rolling history, features, MLP configuration, GPP gate, and historical PPE1 behavior.
- Exclusions: production PPE2 ingestion/snapshot, production fit or robustness, fixed-test production evaluation, hyperparameter tuning, stable release publication, MCMC merge/code/run, historical record or release mutation, push.
- Gates: all required fixture and PPE1 predictions agree at predeclared `rtol=atol=1e-6`; exact identity, units, coordinates, provenance and binary GPP gate; `member_chunk=16` compatibility; complete scan and rejection of masked/fill/nonfinite science, unsupported parameters, cross-repetition and wrong-scope artifacts; measured benchmark within caps. No performance threshold. All pass and independent reviews pass -> `generalized_hardening_validated`; otherwise classify and stop or use approved bounded correction authority.
- Puma: `chopinsong/standard`, CPU-only `OLMT_puma`, one node/task; base jobs preflight 4 CPU/20 GB/30 min, fixture 8/40/2 h, parity 8/40/2 h, benchmark 16/80/4 h. Resource corrections for a failed in-scope job may increase no higher than 32 CPUs/160 GB/8 h per attempt, while preserving the benchmark data/row and storage caps. All changes require a documented failure diagnosis, static review, and independent read-only re-review before rerun.
- Output root: `/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/three_stage_surrogate/iter018_hardening_resources`; exact layout `runs/{preflight,fixture,parity,benchmark}/attempt_N`, `evidence/`, `handoff/`, `manifests/`. Transient cap 24 GiB; retained successful cap 2 GiB; benchmark scratch cap 16 GiB. Preserve failed attempts; remove only verified reproducible successful scratch. `/xdisk` temporary and unbacked.
- Benchmark: fixture-derived synthetic 2 million and at most 16 million hourly rows per stage, at most two MLP iterations per size, no production target or release. Record phase-specific MaxRSS, TotalCPU, elapsed, peak scratch and row scaling. Stop before any size or resource limit is threatened.
- Additive retry interpretation: original four shared retries plus four additional = eight shared retries and at most 12 submissions total. Every resubmission consumes one retry and the total cap. The added four cover in-scope code debug, resource adjustment and related failed-job fixes; preserve evidence, update exact submitted copies/hashes and obtain independent read-only re-review. No change to scientific configuration, tolerances, job purpose, data population or iteration exclusions is authorized.
- Review and lifecycle: primary is sole writer/operator. Different reviewer is read-only for package, result and closeout gates. Canonical and submitted scripts/configs/manifests must match. Submit sequentially; monitor job-scoped at 300 seconds; reconcile parent/batch/extern and any array elements with `sacct`; preserve failures/retries/IDs/hashes. Complete report, summary, registry, handoff and four-record validator. At most one scoped local no-push closeout commit is authorized, containing the separately amended plan and Iter018 changes.
- Outside-sandbox scheduler authority: `sbatch` for locked submission and approved retries; job-scoped `squeue`, `scontrol show job`, `sacct`, `seff`, `job-history`, `job-limits`; `scancel` only recorded Iter018 IDs if duplicate, outside contract, invalidated by proven common defect, or threatening safety/storage. Slow or pending alone is insufficient.
- Initialization: approved `slurm/iter018/` and `summaries/iter018/` scaffolds plus exact external root/layout created. Preflight attempt 1 submitted as job `24887259` at `2026-11-30T23:37:51-07:00`.

## Declared Inputs and Evidence

| Input | SHA-256 or identity | Role |
| --- | --- | --- |
| Iter017 execution manifest | `926b06a5619ad876c005180e835c80d3d366ab53f23e7e3b920c733e206a9121` | source baseline |
| PPE1 snapshot | `39b05495a57bfc9f323df67b47c0110dadfbf508b3159cde7ce1a6c59dfd187a` | historical data |
| PPE1 split | `99467dea4d34834c4ea4aaea9e416620cd9bc16310f567f7b7fc1735abe74fce` | member boundary |
| PPE1 release | `4bdc91e2eed6ad8b8228bbc814767fe739a649599c197fade4bf9256ceab543a` | read-only oracle source |
| PPE1 prediction oracle | `9e7463b736cfa896acacf91dd354ff0a30ae71479e98a3db793f711a539c25d6` | parity |
| Iter015 uncertainty | `c9282bbad9abc2d6519329018ca9be026171f071e6e689a44fb2af102784f436` | unchanged linkage |
| MCMC worktree | `94bf1273ffc73e772932236809fee37a9600f22d` | read-only interface check |

## Job Ledger

| Unit | Submitted copy/config/manifest | Job ID | State | Accounting/retry |
| --- | --- | --- | --- | --- |
| preflight | attempt 1: script `97000a073b3f39c3fc373dc081b3291cd911427ad281f48bfcf065505b3c8583`; config `5f5d2139e88acf381cd5ecf837b0d55a6d876931e8d8774417c74df426eb067e`; manifest `66074f4034dbcb691afb5fc6639ec10382611509bcd0e1aec622a5fa100573bf` | `24887259` | `COMPLETED 0:0` | 00:00:24, TotalCPU 00:05.221, batch MaxRSS 1499520K, 4 CPUs/20 GB; report pass, locked snapshot/split, no training/PPE2; no retry |
| fixture | attempt 1: script `97c7f64a043aabf1b6e3dcb9a72a6b11e78fc3e2398c6d3630876cdb20282a5e`; config `5f5d2139e88acf381cd5ecf837b0d55a6d876931e8d8774417c74df426eb067e`; manifest `66074f4034dbcb691afb5fc6639ec10382611509bcd0e1aec622a5fa100573bf` | `24887289` | `COMPLETED 0:0` | 00:01:23, TotalCPU 00:54.810, batch MaxRSS 772872K, 8 CPUs/40 GB; 22 prior and 12 new negatives pass, 4,037,548 scanned values, 20 site/output array comparisons zero max difference; no retry |
| parity | attempt 1: script `2465149dadac94d8a56fac12e0aedbbf21ca06ee84a48cb6920b34fdf53a24ff`; config `5f5d2139e88acf381cd5ecf837b0d55a6d876931e8d8774417c74df426eb067e`; manifest `66074f4034dbcb691afb5fc6639ec10382611509bcd0e1aec622a5fa100573bf` | `24887363` | `COMPLETED 0:0` | 00:00:36, TotalCPU 00:13.886, batch MaxRSS 1562520K, 8 CPUs/40 GB; historical oracle report exact SHA `5263689073f7a41aee9c7f36ab7bf2acceae82d6b84c6e0045c0fdaf0954aae8`, 16-member array extension pass; no retry |
| benchmark | attempt 1: script `07003e9ba01b9177a756304e7b68339c3e5c623646418719f9640f334f36320e`; config `5f5d2139e88acf381cd5ecf837b0d55a6d876931e8d8774417c74df426eb067e`; manifest `66074f4034dbcb691afb5fc6639ec10382611509bcd0e1aec622a5fa100573bf` | `24887402` | `COMPLETED 0:0` | 00:05:03, TotalCPU 04:28.913, batch MaxRSS 7581868K, 16 CPUs/80 GB; report pass SHA `a684b84b18bd2f051d4fc1c11dd15bc942a56216d29a1516bb9b5e841efa6c23`, peak scratch 2.88 GB, 2M/16M GPP/SR at two iterations; no retry |

## Review, Evaluation and Closeout

- Independent package review: initial `BLOCK` on source manifest
  `351d6b5e377067be78034af8026243598f89bf86817ea30da919dae2c376638e`.
  Reviewer found absolute-script import-path risk, a Gaussian rather than
  fixture-derived benchmark with cumulative phase memory reporting, and a
  direct release API path without required configuration binding. Primary
  corrected all three before any submission; refreshed source/submitted hashes
  and requested re-review. The reviewer found that cumulative `ru_maxrss`
  did not independently measure each benchmark phase. Primary added a
  separate bounded RSS observer per phase and labeled the process high-water
  mark as cumulative. Independent refreshed re-review on source manifest
  `66074f4034dbcb691afb5fc6639ec10382611509bcd0e1aec622a5fa100573bf`
  returned `pass_with_concerns`, no blocker. The 50-ms phase sampler can miss
  brief spikes, so cumulative process and Slurm MaxRSS remain required. Repeated
  fixture rows limit extrapolation to production. Primary accepts both as
  explicit benchmark limitations under the locked resource-report gate.
- Runtime and result reviews: preflight report pass, locked PPE1 snapshot/split, no training/PPE2; fixture report `8a3114104b6a6673d17d2a8e954d30ff2d126165164ec825e7eabd88aa5b4874` and extension `39b46d0e578c0bbd3dd14b655f51ac570d915d6bd01ae7a4cc368e01609f9c2b` pass. Independent read-only fixture review passed: accounting complete; independently summed 4,037,548 scan values; 22+12 negatives, 20/20 zero-difference array comparisons, both repetition memberships/windows/releases, fixture flag, target-free and no fixed-test fit access verified. PPE1 parity reused exact historical oracle report SHA `5263689073f7a41aee9c7f36ab7bf2acceae82d6b84c6e0045c0fdaf0954aae8`; extension SHA `687ddab20f7d89c7dd684e7306f8eb0c388d273d66b73c12ccb048059146aa7a` reports 16-member `member_chunk=16` zero difference on five outputs, exact GPP gate and target-free provenance. Independent parity review passed: 45 comparisons, zero failures/max difference at fixed `rtol=atol=1e-6`, source and submitted hashes match. Benchmark report `a684b84b18bd2f051d4fc1c11dd15bc942a56216d29a1516bb9b5e841efa6c23` passed all four capped workers and 2.88 GB peak scratch; independent review `pass_with_concerns` accepts stated sampling, row-repetition and two-iteration limits. Technical evidence does not establish production PPE2 skill.
- Implementation result: `model_ELM/three_stage_general.py` now scans the full v2 scientific source in chunks before snapshot publication; binds actual train/validation IDs, configured windows and model settings, release and fit scope, and fixture status into artifacts; evaluates and stages only matching configurations; restores incremental scalers, sequential float32 mapped hourly matrices, site/member feature blocks, bounded gated GPP and common in-memory/array prediction logic. `model_ELM/three_stage_general_cli.py` passes the required release configuration. The existing 25/43/44 features, 24/168/720-hour rolling calculations, MLP configuration, physical GPP gate, target-free provenance and PPE1 legacy path were preserved. The old PPE1 `params` dependency remains.
- Resource characterization: [resource_characterization.md](../summaries/iter018/resource_characterization.md) combines measured 2M/16M fixture-derived workers and Iter015/016 accounting with illustrative four-site rows. Recommended future baseline and each robustness leaf: 32 CPU/160 GB/24 h/100 GiB scratch; 20 leaves at `%4` only with 128 CPUs/640 GB/400 GiB aggregate scratch. All-development refit: 40/200/24 h/100 GiB; fixed-test evaluation: 16/80/8 h/20 GiB; aggregation: 24/120/8 h/30 GiB; release validation: 16/80/4 h/10 GiB. These are provisional, memory-driven Puma CPU counts; benchmark effective compute was about one CPU. Scikit-learn fit allocations exceed mapped bytes. No production training occurred.
- MCMC compatibility: [mcmc_compatibility_handoff.md](../summaries/iter018/mcmc_compatibility_handoff.md) adds candidate profile `validated-coupled-generalized-iter018-hardening-v1` with exact source and evidence identities. Read-only independent MCMC worktree remains at `feature/mcmc-optimization` HEAD `94bf1273ffc73e772932236809fee37a9600f22d`, PPE1-only loader/prior and ABBY/JERC observation-window restrictions. Historical profile/release identities and Iter017 evidence remain intact. No MCMC merge, code change or run.
- Independent resource and MCMC handoff review: `pass`; the four-site arithmetic, measured/historical accounting, hashes, profile, MCMC branch restrictions and non-production limitations agree. A 61,320-hour model window after 720 history hours needs at least 62,040 forcing hours; actual site windows control rows.
- Overall acceptance/decision: `pass`; `generalized_hardening_validated`. Four planned jobs completed `0:0` in one attempt each; zero retries and zero cancellations. The four-site fixture and PPE1 parity establish technical behavior only, not PPE2 performance or production resource safety. All approval boundaries held.
- Campaign amendment recommendation: `none`; the user-requested durable `PLAN.md` amendment was completed separately before the Iter018 plan hash was locked. No further plan change is implied by this technical closeout.
- Next state: Iter018 terminal after validated no-push closeout; no subsequent iteration or production/MCMC runtime is authorized by this record.
- Closeout identity: expected parent `5905b4795c0e4533ab387fb172a18753a373a5b2`; one authorized local no-push commit with subject `Harden generalized three-stage surrogate`. Four-record validator `development/three_stage_surrogate/slurm/iter018/validate_closeout_iter018.sh`, SHA-256 `fe25ca871e2afa2ecf078766e061d50439304c23d9a7667cc246fed7d2412afc`, run as `bash development/three_stage_surrogate/slurm/iter018/validate_closeout_iter018.sh`, returned `ITER018_FOUR_RECORD_VALIDATE_PASS records=report,summary,registry,handoff result=pass decision=generalized_hardening_validated active_jobs=0`. Its first static run rejected only a case-sensitive report phrase; the validator text was corrected without runtime change. Record the final commit hash after creation without amending this locked record.
