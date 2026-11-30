# Iter017 compact summary

- Status/work type: `completed` / `implementation`; result `pass`; decision
  `generalized_implementation_validated`.
- Approved campaign plan SHA-256: `5d2ef1572cf7d3643fa270ad8f65e10820eba70b44a59215046c35c918c5e2d5`;
  alignment `aligned`, deviation `none`. This user-approved prospective amendment did not
  reinterpret completed iteration records.
- Implementation: configured v2 preparation, site/time/member metadata, validated ordered
  18-parameter bounds and joint support, direct predicted-upstream fitting, generalized
  release and target-free inference, reusable prepare/fit/evaluate/plot/release CLI, and
  production coupled prediction CLI. Historical PPE1 v1 release loading remains supported.
- PPE1 parity: predeclared `rtol=atol=1e-6`; 45 comparisons across ABBY/JERC, two fixed-test
  members, early/later 48-hour windows, five outputs, chunk sizes and production CLI had zero
  failures and zero maximum absolute difference. Report SHA-256
  `5263689073f7a41aee9c7f36ab7bf2acceae82d6b84c6e0045c0fdaf0954aae8`.
- Four-site fixture: ABBY/JERC/OSBS/SOAP use 43,800-hour first-five-year no-leap climatology
  prefixes, 48/72/96/120-hour selected model periods, eight members with six development
  and two fixed-test, and two distinct 4-train/2-validation bounded repetitions. Both fits,
  24-row per-repetition validation reports, snapshot and release reload, serialization,
  production prediction CLI, physical-unit GPP gate, target-free provenance, and 22
  invalid-input rejections passed. Report SHA-256
  `4b35f3c886247bdbbde8255d853bab39790f0199879470300f395a5e051b171e`.
- Independent read-only reviews passed for the locked package and each of preflight, PPE1
  parity and fixture results. Execution manifest SHA-256
  `926b06a5619ad876c005180e835c80d3d366ab53f23e7e3b920c733e206a9121`.
- Accounting: preflight `24872456` completed `0:0` in 35 s; PPE1 parity `24872514`
  completed `0:0` in 29 s; fixture `24872547` completed `0:0` in 48 s. All three jobs
  are terminal. No retry or cancellation occurred. Total external evidence root was
  26,411,611 bytes, below 1 GiB retained and 5 GiB transient caps.
- MCMC handoff: [mcmc_compatibility_handoff.md](mcmc_compatibility_handoff.md) records a
  candidate post-merge implementation profile with exact source and unchanged PPE1 release/
  uncertainty identities; independent read-only handoff review passed. The MCMC branch remains
  independent; no merge, MCMC code change,
  prior change, observation-time change, or MCMC run occurred.
- Boundary: no production PPE2 preparation or fit, robustness campaign, hyperparameter search,
  scientific redesign, historical release modification, push, or Iter018 authority. The
  fixture is technical validation and does not establish PPE2 predictive performance.
- Campaign-plan amendment recommendation: `none`. Iter017 is terminal after closeout;
  Iter018 requires a separate consolidated package and approval.
- Four-record closeout validator SHA-256
  `db49eacee802b520ce59b4ea7231592814afc11c98223d0e802ff0812d1009c7`;
  final result `ITER017_FOUR_RECORD_VALIDATE_PASS`. Its first attempt found only a textual
  JSON zero comparison in the validator; numeric equality passed without runtime change.
