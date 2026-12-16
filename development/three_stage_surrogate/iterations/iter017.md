# iter017 - Generalize surrogate configuration and prepare MCMC compatibility

## Status and Approval

- Iteration ID: `iter017`; work type: `implementation`.
- Run slug: `three_stage_surrogate_iter017_generalize_mcmc_compatibility`.
- Status: `completed`; Phase: `closed`; site profile: `development/hpc/puma.md`.
- Started: `2026-11-30T02:42:43-07:00`; Closed: `2026-11-30T15:47:29-07:00`.
- Exact user approval: `Approved.` received after the consolidated kickoff package; recorded at
  `2026-11-30T02:42:43-07:00` (Puma local time). This approves the separately presented campaign
  amendment and full Iter017 runtime contract. The approved plan hash is recorded below.
- One primary writer/operator; independent reviewer is read-only.
- Initialization: created the report, canonical `slurm/iter017/` directory, and the exact approved
  external `runs/{preflight,ppe1_parity,four_site_fixture}`, `evidence`, `handoff`, and `manifests`
  directories. No job had been submitted at initialization.

## Package Review and Execution Lock

- Independent read-only package review: `PASS` for canonical execution manifest SHA-256
  `926b06a5619ad876c005180e835c80d3d366ab53f23e7e3b920c733e206a9121`
  and Iter017 config SHA-256 `dd1a1505280b20ee8effd245f05fa340e093b9491fcafb8e6d56b19e0e8533bd`.
  The reviewer verified all 19 source entries, three submitted package copies, wrapper identity,
  Bash syntax, and diff formatting. The reviewer ran no repository Python or scheduler action.
- Review corrections before lock: fitted-member provenance, split overlap, exact integer coordinates
  and configuration, release-chain identity, two bounded fixture repetitions, effective model
  settings, public full-chain CLI coverage, Iter015 uncertainty hashes, and staged catalog publication.
- Runtime evidence remains pending; sequential preflight, parity, fixture and independent result
  review are required before any validation decision.

## Runtime Ledger

- Preflight attempt 1 submitted as Puma Slurm job `24872456`, from
  `runs/preflight/attempt_1/submit_preflight.slurm`; resources 1 node, 1 task, 4 CPU,
  20 GB derived memory, 30 minutes; output `runs/preflight/attempt_1/results`.
  `scontrol` confirmed the locked job name, account, workdir, 4 CPU and 20 GB allocation on
  `r7u09n1`. Terminal `sacct`: `COMPLETED`, `0:0`, elapsed `00:00:35`, batch MaxRSS
  `1505172K`, reason `None`. `preflight_report.json` SHA-256
  `8a35bcb94ec93c267789554fa212f3c59977b19ee2f6853ae734e1ae9a78fea3` reports pass,
  no training or PPE2 production preparation, exact PPE1 snapshot/split/parameter and feature
  identities. Source-manifest check passed. Result review pending.
- Independent read-only preflight result review: `PASS`. Reviewer confirmed report digest,
  19 locked source checks, PPE1 identities, no training/PPE2 production work, and no unexpected
  outputs. Stderr contained only an ArviZ import FutureWarning. Parity is eligible to proceed.
- PPE1 parity attempt 1 submitted as Puma Slurm job `24872514` from
  `runs/ppe1_parity/attempt_1/submit_ppe1_parity.slurm`; resources 1 node, 1 task, 4 CPU,
  20 GB derived memory, 1 hour; output `runs/ppe1_parity/attempt_1/results`. Terminal
  accounting and result review pending. Immediate job-scoped `scontrol` verified account,
  workdir, name, 4 CPU, 20 GB, 1-hour limit; initial state `PENDING` (Priority).
  Monitoring mechanism: job-scoped `sacct` at the Puma 300-second cadence; no active
  background monitor handle.
  Terminal `sacct`: `COMPLETED`, `0:0`, elapsed `00:00:29`, batch MaxRSS `1316224K`,
  reason `None`. Parity report SHA-256
  `5263689073f7a41aee9c7f36ab7bf2acceae82d6b84c6e0045c0fdaf0954aae8` reports
  45 comparisons, zero failed, maximum absolute difference zero at fixed `rtol=atol=1e-6`.
  PPE1 snapshot/split/artifact/oracle identities, target-free provenance, exact GPP gate,
  and production CLI prediction passed. Independent result review pending.
- Independent read-only PPE1 parity result review: `PASS`. Reviewer independently confirmed
  all 45 expected oracle/chunk/production-CLI comparisons, positive counts, zero failures,
  zero maximum absolute and nonzero-relative differences, exact locked identities and fixed-test
  member order, target-free and gate flags, 19 source checks, and CLI output hash
  `7f1a5439d6254c04b0bb7849c0add109dbd4fdcc65d707e0b6904d0429338f06`.
  `ncdump` was unavailable to the reviewer; locked runner schema/units assertions and report
  digest were checked. Fixture is eligible to proceed.
- Four-site fixture attempt 1 submitted as Puma Slurm job `24872547` from
  `runs/four_site_fixture/attempt_1/submit_four_site_fixture.slurm`; resources 1 node,
  1 task, 8 CPU, 40 GB derived memory, 4 hours; output
  `runs/four_site_fixture/attempt_1/results`. Terminal accounting and result review pending.
  Immediate job-scoped `scontrol` verified account, workdir, name, 8 CPU, 40 GB, 4-hour limit;
  initial state `PENDING` (Priority). Monitoring mechanism: job-scoped `sacct` at the Puma
  300-second cadence; no active background monitor handle. The user subsequently requested
  monitoring stop and will ping after the job is done or failed. An in-flight job-scoped
  `sacct` query was terminated without a returned state. No later scheduler query is authorized
  by this turn; job `24872547` remains unaccounted pending the user's ping. Do not infer
  completion from output files or queue departure. On ping, reconcile this exact job in `sacct`
  before reading results or deciding any next action.
  The user pinged to resume. Job-scoped terminal `sacct` then showed `COMPLETED`, `0:0`,
  elapsed `00:00:48`, 8 CPU/40 GB, batch MaxRSS `682M`; parent `Reason` field reported
  `AssocGrpCPUMinutesLimit` despite terminal success, retained as observed scheduler metadata.
  The fixture report SHA-256 is
  `4b35f3c886247bdbbde8255d853bab39790f0199879470300f395a5e051b171e` and reports
  pass, two distinct 4/2 development repetitions, four site periods of 48/72/96/120 hours,
  22 invalid-input rejections, target-free inference, exact GPP gate, non-January calendar
  phase check, and no fixed-test fit access or PPE2 production preparation. External root uses
  approximately 26 MiB, below both storage caps. Independent result review pending.
  Independent read-only fixture result review: `PASS`. Reviewer rehashed all 16 prepared
  components, both three-file fit packages, four release files, all report/figure/CLI/roundtrip
  identities, and all 19 locked source entries. Both 24-row validation reports have finite
  values and expected units/resolutions; two 4/2 splits exclude both fixed-test members;
  offsets are 192/480/864/1344 hourly rows; all 22 negative cases and target-free/gate checks
  passed. The measured external root was 26,411,611 bytes. No reviewer Python or scheduler
  action occurred. No retry, cancellation, or further submission was used.

## Acceptance and Decision

- Overall acceptance result: `pass`; decision: `generalized_implementation_validated`.
- PPE1 historical artifact interpretation and the production coupled prediction path passed
  exact bounded replay: 45/45 comparisons with zero absolute difference, tighter than the
  immutable `rtol=atol=1e-6` tolerances. Exact source, snapshot, split, release, oracle,
  catalog, target-free, GPP-gate, parameter-order, units and member checks passed.
- Four-site v2 preparation, loading, two bounded direct sequential fits, validation-only
  evaluation, serialization/reload, release inventory, plotting, production CLI inference,
  site-specific no-leap periods, first-five-year climatology, and invalid-input rejection
  passed. The fixture is a technical smoke test; its metrics do not establish production
  PPE2 skill. Original 25/43/44 features, 24/168/720-hour windows, units, full-profile C/N
  definitions, and `hard_zero_v1` were retained. The smoke GPP/SR fits used two iterations
  with early stopping off, explicitly recorded in resolved configuration.
- The compatibility handoff is
  `development/three_stage_surrogate/summaries/iter017/mcmc_compatibility_handoff.md`.
  It proposes a separately validated implementation profile through the existing MCMC release
  loader after a later normal merge from the then-current MCMC head, preserving historical
  source-file and PPE1 artifact hash checks. MCMC branch edits, integration, prior changes,
  observation-time mapping changes and MCMC runs were outside scope. Independent read-only
  handoff review: `PASS`; the reviewer matched the source hashes and parity/fixture report
  identities and checked the actual MCMC loader, prior and observation-time restrictions.
- Scientific and operational limitations: the approved validation covered existing PPE1
  prediction parity and a small synthetic four-site fixture only; no production PPE2 data
  preparation, full refit, robustness campaign, or performance threshold was attempted.
  PPE2 conditional `k_s4` differs from the PPE1 prior. MCMC release/prior and observation
  windows remain PPE1-only. `/xdisk` evidence is temporary and unbacked.
- Campaign-plan amendment recommendation: `none` beyond the separately user-approved
  prospective amendment already recorded. Historical completed iteration records and
  release artifacts were not changed.
- Next state: Iter017 is terminal after closeout; no Iter018 runtime or kickoff is authorized.
  Production PPE2 preparation may be proposed as a separate Iter018 package under a fresh
  approval boundary. No active or unaccounted Iter017 job remains.

## Consolidated Kickoff Package and Runtime Contract

The complete approved scope, inputs, four work units, three planned submissions, fixed gates,
resource and retry limits, output layout, cancellation conditions, outside-sandbox commands,
MCMC boundary, and one scoped local no-push closeout commit follow verbatim from the approved
planning proposal below. Approval authorizes initialization, directory creation, implementation,
preflight, sequential execution, review, evaluation, records, and closeout within those limits.
Source identity at bootstrap: `98a5a28a55a7db3400c792474adb397988cbbb98`.

## Approved Planning Proposal and Campaign Alignment

## Campaign and Live State

- Plan: development/three_stage_surrogate/PLAN.md. User-directed prospective amendment dated 2026-11-30; SHA-256 5d2ef1572cf7d3643fa270ad8f65e10820eba70b44a59215046c35c918c5e2d5. This separate planning revision does not reinterpret completed iterations. Historical Iter016 plan SHA-256: 6fe376067f122a4b6f049b4d5420c69d2f1fcce40e3e6954202814346473214d.
- Latest closed: iter016, completed, coupled_release_published; no active jobs or monitoring. Its report is unchanged and explicitly terminal. The user-directed 2026-11-30 continuation supersedes that terminal next direction for planning only.
- Branch: feature/three-stage-surrogate; bootstrap HEAD 98a5a28a55a7db3400c792474adb397988cbbb98. Plan and handoff edits are uncommitted.
- Proposed sequential iteration: iter017; implementation; status not_initialized; phase ready_for_kickoff_approval. No Iter017 scaffold, repository Python, scheduler action, external output directory, or commit is authorized.
- Profile: development/hpc/puma.md; observed host junonia.hpc.arizona.edu; proposed chopinsong/standard, CPU-only OLMT_puma.

## Complete Planning-Only Iter017 Proposal

- Run slug: three_stage_surrogate_iter017_generalize_mcmc_compatibility.
- Campaign phase/alignment: technical prerequisite after item 8 and before PPE2 production preparation; aligned to amended plan; proposed deviation none.
- Objective: generalize active preparation, direct sequential fitting, evaluation, release, and coupled inference for configured campaigns and site time periods while preserving PPE1 behavior; deliver a validated implementation-identity handoff for later MCMC integration.
- Locked PPE1 inputs to revalidate before use: snapshot r0001 39b05495a57bfc9f323df67b47c0110dadfbf508b3159cde7ce1a6c59dfd187a; global split 99467dea4d34834c4ea4aaea9e416620cd9bc16310f567f7b7fc1735abe74fce; coupled release manifest 4bdc91e2eed6ad8b8228bbc814767fe739a649599c197fade4bf9256ceab543a; catalog 89a636b98b3866d6721e663c5b7ee3a9a7698248c8355dde0d9d4fe1fd4285da; Iter015 uncertainty handoff c9282bbad9abc2d6519329018ca9be026171f071e6e689a44fb2af102784f436; fixed-test predictions 9e7463b736cfa896acacf91dd354ff0a30ae71479e98a3db793f711a539c25d6; frozen model configurations in slurm/iter016/iter016_config.json. PPE2 parameter names SHA-256 828532016d779aafa817e0b3b11dee39544da9cd80f4ecb0e94182e41aed6abe and metadata b4f155806042e11e4f7de68f020bd4b2a3349dd1b2f24b48820b345ec49336db at NEON_ppe2_vertc/params/. External xdisk storage is temporary and unbacked.
- Four finite work units: (1) implementation, CLI/config, static validation and independent package review; (2) bounded compute-node preflight; (3) bounded PPE1 parity; (4) synthetic four-site preparation/loading/fitting/serialization/inference/evaluation plus final compatibility handoff. Three planned Slurm submissions. Obtain independent read-only result review and final four-record validation.
- Fixture-only configuration: eight global synthetic members, six development/two fixed test, four train/two validation, two repetitions; fixed parameter rows independent of the production PPE2 design. No-leap forcing origins are ABBY 2018-01-01, JERC 2019-01-01, OSBS 2020-01-01, SOAP 2021-01-01, each with its first 43,800 hours complete for climatology. Selected model windows are respectively [43800,43848), [43800,43872), [43800,43896), [43800,43920), with 48/72/96/120 hourly rows per member. Its counts require explicit fixture mode and cannot become production defaults. PPE1 defaults remain 1024/819/205, 655/164 and 20 repetitions.
- Scope exclusions: production PPE2 preparation, production fit/refit, robustness campaign, hyperparameter search, feature redesign, fixed-test reinterpretation, historical release mutation, MCMC code or run, branch integration, push and unapproved scheduler work.
- Immutable gates: exact identities, ordered parameter metadata and 18-parameter support; global member mapping and split isolation; invalid identity/support rejection; 25/43/44 ordered features and unchanged transformations/units; no-leap timestamp alignment, first five forcing years for climatology, 24/168/720-hour windows; full-profile soil-only C/N; direct predicted-upstream training; physical-unit hard_zero_v1 before SR; target-free coupled inference; artifact round trip. PPE1 parity on both sites, two members and first/later bounded windows against stored/reloaded release predictions uses rtol=1e-6, atol=1e-6 for C/N, raw/gated GPP and SR; gate equality, coordinates, units, identities and provenance are exact. Record mismatch counts and maxima without changing tolerances. All gates and reviews pass -> generalized_implementation_validated; otherwise stop and classify. No performance threshold.
- Proposed output root: /xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/three_stage_surrogate/iter017_generalize_mcmc_compatibility. Exact layout: runs/preflight/attempt_N, runs/ppe1_parity/attempt_N, runs/four_site_fixture/attempt_N, evidence/, handoff/, manifests/. Transient cap 5 GiB; successful retained cap 1 GiB; preserve failed attempts; no stable publication.
- Proposed resources: one node/task, CPU-only. Preflight 4 CPU/derived 20 GB/30 min; parity 4/20/1 h; fixture 8/40/4 h. One independently reviewed wrapper/import/manifest-only preflight correction and rerun; one unchanged-scope infrastructure retry per planned job; at most seven submissions total. Substantive application/interface/schema/data/numerical failure, OOM, timeout, storage cap, or changed gate requires new authority.
- Proposed lifecycle authority after approval: initialize; implement focused code, CLI, tests, scripts, configs, manifests and validators; create exact directories; obtain independent read-only package/result review; submit jobs sequentially; job-scoped monitor at 300-second cadence and reconcile every job with sacct; evaluate; update report, summary, registry and handoff; one scoped local no-push closeout commit. Outside-sandbox request: locked sbatch and authorized resubmissions; job-scoped squeue, read-only scontrol show job, sacct, seff, job-history, job-limits; scancel only for recorded Iter017 IDs if duplicate, outside contract, invalidated by proven common defect, or threatening safety/storage. Pending or slow jobs do not qualify. Stop at terminal accounting and complete closeout or a material decision gate.
- Expected evidence: resolved configuration/source hashes; explicit member/time/parameter inventories; parity arrays/report; fixture source and three bounded fits; serialized artifacts and reload; metrics, negative-input and target-free reports; units/gate metadata; MCMC interface and implementation-profile handoff. Canonical execution material belongs under slurm/iter017 only after approval; bulk logs remain external.
- MCMC interface: engine.predict(parameter_matrix, site=..., forcing=..., time=..., start=..., end=..., member_chunk=...) returns totsomc, totsomn, gpp_raw, gpp and sr with target-free provenance. Expose parameter order, supported sites, per-site time metadata, units, gate policy, release/dependency identities. Observed MCMC head 62e2ffa69c4d35b90208080b5a880079223e6b37. Later normal merge of tested Iter017 commit into a temporary integration branch from then-current MCMC head, followed by focused existing-loader support for an explicitly validated new implementation profile: profile ID, post-refactor source-hash inventory, unchanged PPE1 artifact/uncertainty hashes, exact interface/schema checks, bounded PPE1 parity report/hash, and negative-case validation. Retain the existing validated-coupled-release-v1 profile and historical PPE1 hash checks without removal or overwrite. PPE1-only prior/release and observation-time restrictions remain separate.

## Next Action

Present the complete kickoff package for explicit approval. No Iter017 initialization, repository Python, scheduler action, external directory creation, or commit before that approval.

## Final Closeout State

The preceding Next Action is the preserved approved planning proposal, before the user's
`Approved.` response. Iter017 closed with result `pass` and decision
`generalized_implementation_validated`; the final next state is terminal with no active
or unaccounted jobs. No Iter018 runtime or kickoff is authorized. The source lock, result
reports, compact summary, MCMC handoff, final accounting and four-record validator identify
the controlled evidence. Closeout commit authority is limited to one local no-push commit
from parent `98a5a28a55a7db3400c792474adb397988cbbb98`, subject
`Generalize three-stage surrogate configuration`.
Four-record validator `development/three_stage_surrogate/slurm/iter017/validate_closeout_iter017.sh`
(SHA-256 `db49eacee802b520ce59b4ea7231592814afc11c98223d0e802ff0812d1009c7`)
was run as `bash development/three_stage_surrogate/slurm/iter017/validate_closeout_iter017.sh`.
Its initial run caught a validator-only string comparison of JSON `0.0` against `0`; the
check was corrected to numeric equality without changing any runtime artifact or gate.
The final output was `ITER017_FOUR_RECORD_VALIDATE_PASS records=report,summary,registry,handoff result=pass decision=generalized_implementation_validated active_jobs=0`.
Independent read-only four-record closeout review: `PASS` on the same plan/source/evidence
identities, all three terminal job records, unchanged Iter016 records, and the terminal
no-Iter018-authority state; no blocker remains for the authorized local no-push commit.
