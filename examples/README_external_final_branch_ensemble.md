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
