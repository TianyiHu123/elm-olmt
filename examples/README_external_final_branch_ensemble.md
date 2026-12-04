# External final-spinup ensemble branch

`external_final_branch_ensemble.cfg` is the opt-in ELM+DATM full-component
branch workflow. It creates a final-spinup ensemble at the supplied reference
date and a dependent historical ensemble initialized from each member's new
terminal **land** restart. The historical case uses `RUN_TYPE=startup` and its
configured historical calendar. It does not continue the coupler/DATM state.

The ordered manifest is CSV with `member_id,restart_dir`. Each `member_id` is
the original `gNNNNN` sample row, and `restart_dir` is an absolute path to that
member's original final-spinup runtime directory. Optional `refcase` and
`refdate` columns must match the common values in the config. The full sample
matrix and `nsamples=1024` remain unchanged when `selected_members` names a
small pilot subset. Omit `selected_members` to run all rows. Never use a
campaign runroot inside the original PPE2 root.

For full PPE2 production set `source_root`, `production_root`, and
`require_full_population=True`. The manifest must contain every original
`g00001`–`g01024` row, with each source exactly at
`source_root/<site>/UQ/<refcase>/<member_id>`. Resolved aliases, swapped
member directories, duplicate sources and wrong site/case paths fail before
case creation. `protected_roots` lists prior accepted directories that the
new case/build/run targets cannot overlap. Targets must be separate children
of the isolated `production_root`; symlink resolution is checked before any
member staging. The original PPE2 parameter list and full Sobol matrix paths
are required when `source_root` is set.

The selected original member must have its dated ELM `.elm.r`, coupler `.cpl.r`,
DATM `.datm.rs1.bin`, ELM `.elm.rh0` and `.elm.rh1`, and source
`rpointer.lnd`, `rpointer.drv`, and two-line
`rpointer.atm`. The first DATM pointer line names a conventional `.datm.r.nc`
placeholder; the second line names the required stream-state binary. Any
additional dated `.elm.rh*` history restarts are copied as well. The manifest is validated
before CIME creation. Member staging makes independent local copies after
normal OLMT parameter and namelist preparation. A populated member run
directory is rejected. `restart_*` and `INI` alterations are rejected for this
external branch mode.

`nyears_ad=0` creates no AD stage. The branch starts at `refdate` before
forcing and case construction. Its duration must be an exact multiple of the
spinup forcing cycle. Set `REST_N` to the cycle length for cycle-boundary
restarts. The DATM spinup `yearAlign` is the model start year, preserving the
forcing phase; historical DATM aligns to meteorological calendar years.
The dependent historical finidat name is derived from branch start plus
duration. Its file is required only when the historical member actually
starts, after the predecessor job succeeds. Slurm uses `afterok`.

For a small Perlmutter shared-QOS pilot, set `[ensemble] memory` (for example
`32G`) so Slurm does not request a full node's default memory. For full
population production, use the original regular-QOS packing strategy and
appropriate `np_ensemble` (initially 512 subject to node capacity).
Shared-QOS branch scripts use the configured walltime for each stage directly;
set a realistic margin for member execution and required postprocessing.
On current Perlmutter CPU nodes, 256 hardware threads correspond to 128
physical cores. The original PPE2 jobs requested two nodes and 512 tasks,
but without an SMT hint Slurm admitted 128 one-rank steps per node: 256
members ran at once in four waves. `slots_per_node=256` reproduces that
working request and placement. Do not set a full-node `--mem` request on a
production job: this can restrict `srun --exact` to one member per node.
Set `postproc_workers` from the
available memory and I/O capacity; eight is the initial bounded production
value. Resource changes on pending jobs also require updating the effective
Slurm request and saved case pickle; editing the script alone does not change
an already submitted job. A timed-out strict branch ensemble may resume with
`manage_ensemble.py --case CASE --resume_strict`: it verifies complete prior
member states and successful coupler logs, launches only absent member run
directories, then processes all selected members. Move incomplete populated
member directories into a separate attempt archive before using this mode;
the manager refuses to overwrite them. Keep the original full-row case pickle.

`[spinup_postprocessing]` controls the spinup h1 driver tape and per-variable
products; `[postprocessing]` keeps its historical meaning. In this workflow,
spinup h0 explicitly includes annual stock/flux variables, including
`TOTSOMC` and `TOTSOMN`. Hourly h1 retains native units and full vertical
coordinates and writes the site's `lndgrid` view for TSOI, H2OSOI and NPP,
matching the existing EFC predictor input interface. Per-variable extraction uses decoded noleap `time_bounds` to
include exactly the requested physical hours; it handles the extra initial
boundary record and terminal-boundary file by their intervals. Native history
files remain intact. Pilot pickle outputs have selected columns labeled by
their original `gNNNNN` IDs and sample rows; the full sample matrix is still
used to construct member parameters.

The opt-in `per_variable_only=True` setting writes and validates every
requested run-folder NetCDF while keeping the case pickle's full parameter
matrix and original member labels. Its `output` dictionary contains no large
aggregate time-series arrays. This is appropriate when downstream readers
consume per-variable NetCDF and restarts, as the EFC predictor and C/N
preprocessor do. Native units and full vertical dimensions stay in NetCDF.
The default aggregate pickle behavior remains unchanged.

For a completed strict branch ensemble, run `manage_ensemble.py --case CASE
--postproc_only --n_postproc_workers N` in an appropriately resourced job.
Recovery first checks each member's readable ELM/coupler/DATM terminal set and
the matching successful coupler termination log. It never launches ELM or
stages a new run directory. A complete existing per-variable file is reused
only after its exact noleap physical-hour grid, native end timestamps,
variable dimensions/units, and source/member metadata match the native tape.
An invalid file is regenerated through private temporary paths and replaced
only after the new file validates. Native histories and other products remain
untouched. Normal fresh model runs still require a successful process exit
and newly written terminal states.

Use `--prepare-only` to generate CIME cases, namelists, pickle metadata and
ensemble Slurm scripts without submission. Inspect the effective XML,
`lnd_in`, `drv_in`, `datm_in`, stream files and scripts before submitting. The
normal `submit_case(ensemble=True, depend=<final_job_id>)` path submits the
historical stage with `afterok`. The manager requires a successful model exit,
fresh terminal restart and required postprocessing. The branch mode preserves
the older transient-only `startup_finidat` ensemble guard.

## Ordered quick start on Perlmutter

1. Activate the working OLMT Python environment and check that the native
   executable matches the original site's restart/build inputs. Use the
   original full parameter list and 1,024-row Sobol matrix. Choose new,
   disjoint `caseroot`, `runroot`, `exeroot`, and `production_root`; retain the
   original PPE2 and accepted campaign roots as read-only inputs. Check the
   site's original config and effective member namelists for static inputs,
   forcing, and the site-specific baseline parameter file (SOAP differs).
2. Build an ordered CSV from the original member directories, after checking
   each source has the dated ELM, coupler, DATM stream and ELM history restart
   set described above. This example uses an existing original PPE2 tree; it
   only writes a new manifest:

   ```bash
   export PPE=/pscratch/sd/t/tianyihu/E3SM_out/SOIL_project/NEON_ppe2_vertc
   export SITE=ABBY
   export REFCASE=ABBY_ppe2_vertc_I1850CNPRDCTCBC
   export MANIFEST=/absolute/new/campaign/path/ABBY_final_0201.csv
   python - <<'PY'
   import csv, os
   from pathlib import Path
   root = Path(os.environ['PPE']) / os.environ['SITE'] / 'UQ' / os.environ['REFCASE']
   destination = Path(os.environ['MANIFEST'])
   with destination.open('x', newline='') as stream:
       writer = csv.writer(stream)
       writer.writerow(['member_id', 'restart_dir'])
       for row in range(1, 1025):
           member = f'g{row:05d}'
           source = root / member
           if not source.is_dir():
               raise FileNotFoundError(source)
           writer.writerow([member, str(source.resolve())])
   PY
   ```

   For example, the first data row is
   `g00001,/pscratch/sd/t/tianyihu/E3SM_out/SOIL_project/NEON_ppe2_vertc/ABBY/UQ/ABBY_ppe2_vertc_I1850CNPRDCTCBC/g00001`.
   Each member has its own source directory; do not reuse `g00001` for another
   row. `rpointer.lnd` and `rpointer.drv` name the original ELM and coupler
   restart. `rpointer.atm` has two lines: a conventional `.datm.r.nc`
   placeholder followed by the required `.datm.rs1.bin` stream state. The
   placeholder need not be a real NetCDF; the binary must exist. Preserve the
   `.elm.rh0/.elm.rh1` and any other dated `.elm.rh*` files.
3. Copy `external_final_branch_ensemble.cfg` to a new config, replace every
   placeholder from the original site's inputs, and set the manifest path.
   Keep `nsamples=1024` and the complete original matrix even for a pilot
   selected by `selected_members`. The demonstrated full population uses
   `require_full_population=True` and no selection restriction. Check the
   resulting config's unique case prefix and all protected roots.
4. From the OLMT worktree, prepare **once**:

   ```bash
   python elm_olmt_Tianyi.py --config /absolute/new/campaign/path/site.cfg --prepare-only
   ```

   Inspect both generated case directories' XML (`RUN_TYPE`, `RUN_STARTDATE`,
   `RUN_REFCASE`, `RUN_REFDATE`, `STOP_N`, `REST_N`, `DATM` alignment), effective
   `drv_in`, `lnd_in`, `datm_in`, streams, `case.submit_ensemble`, and serialized
   case metadata/pickles. The final case must branch from the original
   checkpoint; historical must start from the *new* same-member final land
   checkpoint. Confirm the final case's expected terminal date and the
   historical `afterok` dependency before submission.
5. If the prepared targets have never been submitted, submit the scripts in
   order. Replace paths with the prepared case directories; the shell example
   checks the first submission before releasing the dependent job:

   ```bash
   final_job=$(sbatch --parsable /absolute/new/cases/SITE_UNIQUE_I1850CNPRDCTCBC/case.submit_ensemble) || exit 1
   final_job=${final_job%%;*}
   sbatch --parsable --dependency=afterok:${final_job} /absolute/new/cases/SITE_UNIQUE_I20TRCNPRDCTCBC/case.submit_ensemble
   ```

   Record both job IDs and check `sacct`, member coupler logs, terminal
   restarts, and each run folder's per-variable NetCDFs. The case pickle and
   manager metadata retain original member IDs and sample rows. Verify the
   actual generated `#SBATCH` lines, because config walltimes are inputs to
   stage-specific multipliers.

   Alternatively, on **different fresh targets**, the normal
   `python elm_olmt_Tianyi.py --config /absolute/new/campaign/path/site.cfg`
   prepares and submits both stages through OLMT's case-object API with the
   historical `afterok` dependency. Do not run this after `--prepare-only` on
   the same populated targets.

## Resource behavior observed in 06C2

The regular-QOS full-population config requested `np_ensemble=512`,
`slots_per_node=256`: two CPU nodes and 512 Slurm tasks. On the tested
Perlmutter configuration, 128 one-rank member steps ran per node (256 physical
concurrent members), in waves. `postproc_workers=8` bounded extraction.
Regular-QOS production scripts requested no explicit job/step memory; the
observed explicit full-node-memory request serialized member steps and timed
out. This is measured behavior, not a placement guarantee on other systems.
The shared-QOS two-member pilot used a 32G memory request and different
walltime behavior.

On regular QOS, OLMT multiplies `walltime_final` by 3 and `walltime_trans` by
4. The example's `02:00:00` inputs therefore generate 6 h final and 8 h
historical limits. The successful 06C2 retry **requested** 8 h final and 6 h
historical in its reviewed effective scripts; these are not the unchanged
example's generated limits. Inspect the scripts and actual scheduler request
before submission or retry.

## Bounded recovery of an accepted input set

Check that no previous stage job is active and preserve its logs. Keep the
original full-population config, matrix, scientific inputs, and case pickle.
Check which members have successful model/coupler completion and readable
terminal restarts. Move incomplete populated member directories into a
separate attempt archive, retaining them for diagnosis; never delete native
histories or overwrite completed members. Edit the **prepared final-spinup**
`case.submit_ensemble` launcher so its `manage_ensemble.py --case <final-case>`
invocation also has `--resume_strict`, then inspect the complete script and
submit that final stage. Submit the appropriate prepared historical stage with
`sbatch --dependency=afterok:<recovered_final_job_id>` only if it has not
already been submitted. Keep an explicit attempt-to-output and job-ID record.
`--resume_strict` is supported for the final-spinup strict branch workflow;
it is not a general historical-resume option. Use new isolated paths and
owner review for any historical model retry rather than assuming it can be
resumed in place.

For a **completed** strict branch workflow stage in `per_variable_only=True`
mode, schedule the prepared manager with
`manage_ensemble.py --case <case-name> --postproc_only --n_postproc_workers 8`
in a suitably resourced job. This requires retained successful model evidence
and readable terminal states; it never launches ELM. Valid derived products
are reused after structural, metadata, physical-time, and native-tape checks;
missing or invalid products are regenerated via private temporary files and
published only after validation. Native history and restart files stay in
place. The checks do not prove full data-payload equivalence between attempts.

The owner deferred review finding A: aggregate-output recovery does not yet
forward the same reuse/repair policy. Finding B: arbitrary reference dates,
forcing phases and output frequencies are outside the demonstrated scope.
The validated branch uses a January-1 midnight cycle-aligned checkpoint and
hourly direct h1 variables in per-variable-only mode; it makes no claim for
arbitrary-day restarts or PFT extraction. Finding C: same-input recovery relies
on the user supplying the original correct configuration and data; OLMT does
not fingerprint all scientific inputs or establish cross-attempt equivalence.
No functional change for A–C is implied by this documentation.
