# Three-Stage Surrogate - Current Handoff

## Campaign and Iteration State

- Plan: `development/three_stage_surrogate/PLAN.md`, prospective user-approved amendment
  SHA-256 `5d2ef1572cf7d3643fa270ad8f65e10820eba70b44a59215046c35c918c5e2d5`.
  Alignment `aligned`; approved deviation `none`. Completed Iter001-016 records retain their
  original plan identities and are unchanged.
- Latest closed: Iter017, `implementation`; Status: `completed`; Phase: `closed`;
  decision `generalized_implementation_validated`. The user's exact `Approved.` response
  to the separate campaign amendment and consolidated Iter017 contract was recorded at
  `2026-11-30T02:42:43-07:00` in `iterations/iter017.md`.
- Branch: `feature/three-stage-surrogate`; bootstrap parent commit
  `98a5a28a55a7db3400c792474adb397988cbbb98`; local closeout commit is authorized;
  no push or merge is authorized.
- Reviewed runtime source manifest SHA-256
  `926b06a5619ad876c005180e835c80d3d366ab53f23e7e3b920c733e206a9121`;
  Iter017 config SHA-256 `dd1a1505280b20ee8effd245f05fa340e093b9491fcafb8e6d56b19e0e8533bd`.
  Independent package, preflight, PPE1 parity, fixture and MCMC handoff reviews passed.
  Four-record closeout validator SHA-256
  `db49eacee802b520ce59b4ea7231592814afc11c98223d0e802ff0812d1009c7`
  returned `ITER017_FOUR_RECORD_VALIDATE_PASS`.

## Evidence, Decision and Limits

- Preflight `24872456` completed `0:0`; PPE1 parity `24872514` completed `0:0`;
  four-site fixture `24872547` completed `0:0`. All were reconciled with job-scoped
  `sacct`; compact accounting is `summaries/iter017/job_accounting.psv`. Active job scope: none.
  Active monitoring: none. There was no retry or cancellation.
- PPE1 parity: 45/45 comparisons passed with zero maximum absolute difference at locked
  `rtol=atol=1e-6`. Report SHA-256
  `5263689073f7a41aee9c7f36ab7bf2acceae82d6b84c6e0045c0fdaf0954aae8`.
- Four-site fixture: ABBY/JERC/OSBS/SOAP, distinct 48/72/96/120-hour model windows,
  two bounded development-only repetitions, 22 negative-input rejections, validated
  snapshot/release serialization, target-free inference and exact physical GPP gate.
  Report SHA-256 `4b35f3c886247bdbbde8255d853bab39790f0199879470300f395a5e051b171e`.
- External evidence root:
  `/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/three_stage_surrogate/iter017_generalize_mcmc_compatibility`;
  measured 26,411,611 bytes. Compact evidence and the reviewed MCMC implementation-profile
  handoff are in `summaries/iter017/`. The exact external handoff copy is under `handoff/`.
- Acceptance result `pass`; decision `generalized_implementation_validated`. This validates
  existing PPE1 parity and a small synthetic four-site technical fixture. It does not
  establish production PPE2 skill or authorize production PPE2 preparation, full fitting,
  robustness, MCMC changes or runs. The MCMC branch remains independent and retains
  PPE1-only prior/release and observation-time restrictions.
- Campaign-plan amendment recommendation: `none` beyond the approved prospective amendment.
  Iter017 is terminal. No Iter018 runtime or kickoff is authorized. Production PPE2 data
  preparation may be proposed as Iter018 under a fresh consolidated package and approval.

## Next Action

Preserve the validated Iter017 records and local commit. Any Iter018 package starts from
`PLAN.md`, `WORKFLOW.md`, this handoff, Iter017 evidence, and `development/hpc/puma.md`;
no new execution or scheduler action follows from this handoff.
