#!/usr/bin/env bash
# Archive exactly the approved sixty Iter008 proposal ledgers. This job deletes none.
set -euo pipefail
readonly OLD_ROOT=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter008_initialization_move_matrix
readonly NEW_ROOT=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter009_extended_mcmc_comparison
readonly ARCHIVE_ROOT="${NEW_ROOT}/archive/iter008_ledgers"
readonly EVIDENCE_ROOT="${NEW_ROOT}/validation"
readonly ATTEMPT="${ITER009_ATTEMPT:?cleanup attempt is required}"
readonly ATTEMPT_DIR="${EVIDENCE_ROOT}/cleanup_attempt_$(printf '%03d' "${ATTEMPT}")"
readonly MANIFEST="${ATTEMPT_DIR}/iter008_ledger_archive.tsv"
test ! -e "${ATTEMPT_DIR}"
mkdir -p "${ATTEMPT_DIR}"
test ! -e "${MANIFEST}"
test "$(sha256sum "${OLD_ROOT}/validation/approved_population_gate.json" | cut -d' ' -f1)" = 7fe2215ce96d04c7ec31f4563c8e13308aa6e25e21b4aee3ab49bac0e549b4bc
readonly SIZE_BEFORE="$(du -sb "${OLD_ROOT}" | cut -f1)"
printf 'site\ttask\toriginal\toriginal_bytes\toriginal_sha256\tarchive\tarchive_bytes\tarchive_sha256\trestored_sha256\n' > "${MANIFEST}"
count=0
original_total=0
archive_total=0
for site in ABBY JERC; do
  for task_number in $(seq -w 0 29); do
    readonly_source="${OLD_ROOT}/chains/${site}/task_${task_number}/attempt_001/proposal_ledger.jsonl"
    archive_dir="${ARCHIVE_ROOT}/${site}/task_${task_number}/attempt_001"
    archive="${archive_dir}/proposal_ledger.jsonl.gz"
    test -f "${readonly_source}"
    mkdir -p "${archive_dir}"
    original_bytes="$(stat -c %s "${readonly_source}")"
    original_sha="$(sha256sum "${readonly_source}" | cut -d' ' -f1)"
    if [[ ! -f "${archive}" ]]; then
      temporary="${archive}.attempt_${ATTEMPT}.incomplete"
      test ! -e "${temporary}"
      gzip -n -1 -c "${readonly_source}" > "${temporary}"
      gzip -t "${temporary}"
      restored_sha="$(gzip -cd "${temporary}" | sha256sum | cut -d' ' -f1)"
      test "${restored_sha}" = "${original_sha}"
      cmp -s "${readonly_source}" <(gzip -cd "${temporary}")
      mv "${temporary}" "${archive}"
    fi
    gzip -t "${archive}"
    restored_sha="$(gzip -cd "${archive}" | sha256sum | cut -d' ' -f1)"
    test "${restored_sha}" = "${original_sha}"
    cmp -s "${readonly_source}" <(gzip -cd "${archive}")
    archive_bytes="$(stat -c %s "${archive}")"
    archive_sha="$(sha256sum "${archive}" | cut -d' ' -f1)"
    printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' \
      "${site}" "${task_number}" "${readonly_source}" "${original_bytes}" "${original_sha}" \
      "${archive}" "${archive_bytes}" "${archive_sha}" "${restored_sha}" >> "${MANIFEST}"
    count=$((count + 1))
    original_total=$((original_total + original_bytes))
    archive_total=$((archive_total + archive_bytes))
  done
done
test "${count}" -eq 60
test "${original_total}" -eq 8306339992
test "$(wc -l < "${MANIFEST}")" -eq 61
test ! -e "${EVIDENCE_ROOT}/iter008_ledger_archive.tsv"
cp -p "${MANIFEST}" "${EVIDENCE_ROOT}/iter008_ledger_archive.tsv"
readonly SIZE_AFTER="$(du -sb "${OLD_ROOT}" | cut -f1)"
test "${SIZE_AFTER}" -eq "${SIZE_BEFORE}"
printf 'count=%s original_bytes=%s archive_bytes=%s archive_sha256=%s iter008_size_unchanged=%s\n' \
  "${count}" "${original_total}" "${archive_total}" \
  "$(sha256sum "${MANIFEST}" | cut -d' ' -f1)" "${SIZE_AFTER}"
printf 'MCMC_ITER009_LEDGER_ARCHIVE_PASS\n'
