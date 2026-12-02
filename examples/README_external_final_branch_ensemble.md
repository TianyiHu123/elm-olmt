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

Use `--prepare-only` to generate CIME cases, namelists, pickle metadata and
ensemble Slurm scripts without submission. Inspect the effective XML,
`lnd_in`, `drv_in`, `datm_in`, stream files and scripts before submitting. The
normal `submit_case(ensemble=True, depend=<final_job_id>)` path submits the
historical stage with `afterok`. The manager requires a successful model exit,
fresh terminal restart and required postprocessing. The branch mode preserves
the older transient-only `startup_finidat` ensemble guard.
