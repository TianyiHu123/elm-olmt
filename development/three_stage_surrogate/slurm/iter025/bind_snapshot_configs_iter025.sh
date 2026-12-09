#!/usr/bin/env bash
# Primary-operator static binding after independent EFC snapshot validation.
set -euo pipefail

readonly repo=/xdisk/chopinsong/tianyihu/elm-olmt
readonly canonical="${repo}/development/three_stage_surrogate/slurm/iter025"
readonly source=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/NEON_ppe2_vertc_efc_l3s3
readonly snapshot="${source}/surrogate_input_data"
readonly native=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/NEON_ppe2_vertc/surrogate_input_data
readonly root=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/three_stage_surrogate/iter025_ppe2_efc_l3s3_full_release
readonly robustness="${canonical}/iter025_robustness_config.json"
readonly final="${canonical}/iter025_final_config.json"
test ! -e "${robustness}"
test ! -e "${final}"
test -f "${snapshot}/catalog.json"
test -f "${root}/evidence/scientific_validation.json"
test "$(jq -r '.result' "${root}/evidence/scientific_validation.json")" = pass
test "$(jq -r '.dataset_id' "${snapshot}/manifests/sources/common_v1.json")" = NEON_ppe2_vertc_efc_l3s3
readonly snapshot_rel="$(jq -r '.current_snapshot' "${snapshot}/catalog.json")"
readonly snapshot_sha="$(jq -r '.current_snapshot_sha256' "${snapshot}/catalog.json")"
test "$(sha256sum "${snapshot}/${snapshot_rel}" | cut -d' ' -f1)" = "${snapshot_sha}"
readonly split_sha="$(sha256sum "${snapshot}/splits/member_split.json" | cut -d' ' -f1)"
test "$(jq -r '.dataset_id' "${snapshot}/splits/member_split.json")" = NEON_ppe2_vertc_efc_l3s3
diff -u <(jq -c '[.development_member_ids_ranked,.fixed_test_member_ids_ranked]' "${native}/splits/member_split.json") \
        <(jq -c '[.development_member_ids_ranked,.fixed_test_member_ids_ranked]' "${snapshot}/splits/member_split.json")
test "$(jq -r '.source_global_split_sha256' "${root}/manifests/repeated_split_manifest.json")" = "${split_sha}"
test "$(sha256sum "${root}/manifests/repeated_split_manifest.json" | cut -d' ' -f1)" = \
     "$(cat "${root}/manifests/repeated_split_manifest.sha256")"
readonly approval_sha="$(sha256sum "${canonical}/kickoff_contract.md" | cut -d' ' -f1)"
readonly plan_sha="$(sha256sum "${repo}/development/three_stage_surrogate/PLAN.md" | cut -d' ' -f1)"
test "${plan_sha}" = ef71ea0e8ecbc67a14a1ed6380da6a9860c0e5622474f7c67d2acc6a8eb5aab3
readonly family="${source}/surrogate_products/three_stage_abby_jerc_osbs_soap"

jq --arg snap "${snapshot}" --arg sh "${snapshot_sha}" --arg split "${split_sha}" \
   --arg root "${root}" --arg plan "${plan_sha}" --arg approval "${approval_sha}" '
  .schema="three-stage-iter025-config-v1" |
  .repository_root="/xdisk/chopinsong/tianyihu/elm-olmt" |
  .snapshot_root=$snap | .snapshot_sha256=$sh | .global_split_sha256=$split |
  .output_root=$root | .plan_sha256=$plan | .approval_record_sha256=$approval |
  .run_template.snapshot_root=$snap | .run_template.snapshot_sha256=$sh |
  .run_template.global_split_sha256=$split |
  .run_template.release_name="release_iter025_robustness_only" |
  .run_template.design_authority.approved_iteration="iter025" |
  .run_template.design_authority.approval_record_sha256=$approval
' "${canonical}/../iter023/iter023_config.json" > "${robustness}.tmp"

jq --arg snap "${snapshot}" --arg sh "${snapshot_sha}" --arg split "${split_sha}" \
   --arg root "${root}" --arg family "${family}" --arg plan "${plan_sha}" --arg approval "${approval_sha}" '
  .schema="three-stage-iter025-config-v1" |
  .repository_root="/xdisk/chopinsong/tianyihu/elm-olmt" |
  .snapshot_root=$snap | .snapshot_sha256=$sh | .global_split_sha256=$split |
  .output_root=$root | .stable_family_root=$family |
  .plan_sha256=$plan | .approval_record_sha256=$approval |
  .run_config.snapshot_root=$snap | .run_config.snapshot_sha256=$sh |
  .run_config.global_split_sha256=$split |
  .run_config.design_authority.approved_iteration="iter025" |
  .run_config.design_authority.approval_record_sha256=$approval
' "${canonical}/../iter024/iter024_config.json" > "${final}.tmp"

jq -e '.schema=="three-stage-iter025-config-v1" and .run_template.train_count==655 and
       .run_template.validation_count==164 and .run_template.repetition_count==20' "${robustness}.tmp" >/dev/null
jq -e '.schema=="three-stage-iter025-config-v1" and .run_config.train_count==819 and
       .run_config.validation_count==0 and .run_config.repetition_count==1' "${final}.tmp" >/dev/null
mv "${robustness}.tmp" "${robustness}"
mv "${final}.tmp" "${final}"
sha256sum "${robustness}" "${final}"
