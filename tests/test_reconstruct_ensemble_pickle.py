"""Focused real-NetCDF tests for the standalone legacy aggregate path."""
import json
import pickle
import tempfile
import types
import unittest
from pathlib import Path

import numpy as np
from netCDF4 import Dataset

from reconstruct_ensemble_pickle import reconstruct


class ReconstructionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.case_name = "SITE_test_I20TRCNPRDCTCBC"
        self.ids = [1, 3, 4]
        self.base = self.root / (self.case_name + ".pkl")
        self.candidate = self.root / "candidate.pkl"
        self.report = self.root / "report.json"
        self.inventory = self.root / "inventory.jsonl"
        self.case = types.SimpleNamespace(
            casename=self.case_name, runroot=str(self.root), nsamples=4,
            selected_members=self.ids, output_member_ids=[f"g{n:05d}" for n in self.ids],
            output_sample_rows=self.ids, ensemble_parms=["p1", "p2"],
            samples=np.arange(8, dtype=float).reshape(2, 4),
            postproc_vars=["GPP", "TSOI"], postproc_freq="hourly",
            postproc_startyear=2018, postproc_endyear=2018,
            strict_member_paths=True, per_variable_only=True, output={},
            preserved_marker={"reason": "metadata-only"})
        self.base.write_bytes(pickle.dumps(self.case))
        self.rows = []
        self.sources = {}
        for n in self.ids:
            mid = f"g{n:05d}"
            run = self.root / "UQ" / self.case_name / mid
            run.mkdir(parents=True)
            records = {}
            for var in ("GPP", "TSOI"):
                path = run / (var + ".nc")
                with Dataset(path, "w") as ds:
                    ds.createDimension("time", 8760)
                    ds.createDimension("nbnd", 2)
                    ds.createDimension("grid", 1)
                    if var == "TSOI":
                        ds.createDimension("levgrnd", 2)
                    t = ds.createVariable("time", "f8", ("time",))
                    t.units = "hours since 2018-01-01 00:00:00"
                    t.calendar = "noleap"
                    t[:] = np.arange(1, 8761, dtype=float)
                    b = ds.createVariable("time_bounds", "f8", ("time", "nbnd"))
                    b[:] = np.column_stack((np.arange(8760), np.arange(1, 8761)))
                    if var == "GPP":
                        shape = (8760, 1)
                        field = ds.createVariable(var, "f4", ("time", "grid"), fill_value=1e36)
                        field.units = "gC/m^2/s"
                        data = (n * 0.00001234 + np.arange(8760, dtype=np.float32) * 1e-10).astype("f4")
                        field[:, 0] = data
                    else:
                        shape = (8760, 2, 1)
                        field = ds.createVariable(var, "f4", ("time", "levgrnd", "grid"), fill_value=1e36)
                        field.units = "K"
                        data = (270 + n + np.arange(8760, dtype=np.float32) * 1e-4).astype("f4")
                        field[:, 0, 0] = data
                        field[:, 1, 0] = field._FillValue  # inactive layer is irrelevant
                self.sources[n, var] = data
                records[var] = {"path": str(path), "physical_hours": 8760,
                                "shape": list(shape), "units": "gC/m^2/s" if var == "GPP" else "K"}
            self.rows.append({"accepted": True, "site": "SITE", "member_id": mid,
                              "sample_row": n, "historical_run_dir": str(run),
                              "historical_products": records})
            native = run / (self.case_name + ".elm.h1.2018-01-01-00000.nc")
            with Dataset(native, "w") as ds:
                ds.case = self.case_name
                ds.createDimension("time", 2)
                ds.createDimension("nbnd", 2)
                ds.createDimension("grid", 1)
                ds.createDimension("levgrnd", 2)
                t = ds.createVariable("time", "f8", ("time",))
                t.units = "hours since 2018-01-01 00:00:00"
                t.calendar = "noleap"
                t[:] = [0, 1]
                b = ds.createVariable("time_bounds", "f8", ("time", "nbnd"))
                b[:] = [[-1, 0], [0, 1]]
                gpp = ds.createVariable("GPP", "f4", ("time", "grid"), fill_value=1e36)
                gpp.units = "gC/m^2/s"
                gpp[:, 0] = [np.float32(n * 0.00001987), self.sources[n, "GPP"][0]]
                tsoi = ds.createVariable("TSOI", "f4", ("time", "levgrnd", "grid"), fill_value=1e36)
                tsoi.units = "K"
                tsoi[:, 0, 0] = [np.float32(260+n), self.sources[n, "TSOI"][0]]
                tsoi[:, 1, 0] = tsoi._FillValue
            self.sources[n, "native_path"] = native
        self.write_rows(list(reversed(self.rows)))

    def args(self):
        return types.SimpleNamespace(input_pickle=str(self.base),
            output_pickle=str(self.candidate), member_inventory=str(self.inventory),
            startyear=2018, endyear=2018, unit_mode="legacy-ppe2",
            report=str(self.report))

    def write_rows(self, rows):
        self.inventory.write_text("".join(json.dumps(x) + "\n" for x in rows))

    def test_reordered_inventory_and_native_dtype_arithmetic(self):
        before = self.base.read_bytes()
        report = reconstruct(self.args())
        self.assertEqual(self.candidate.read_bytes()[:2], b"\x80\x04")
        with self.candidate.open("rb") as stream:
            candidate = pickle.load(stream)
        self.assertEqual(self.base.read_bytes(), before)
        self.assertTrue(candidate.per_variable_only)
        self.assertEqual(candidate.preserved_marker, self.case.preserved_marker)
        self.assertEqual(candidate.output_member_ids, ["g00001", "g00003", "g00004"])
        self.assertEqual(candidate.output["GPP"].dtype, np.dtype("f8"))
        self.assertEqual(candidate.output["GPP"].shape, (8760, 3))
        for col, n in enumerate(self.ids):
            expected = np.asarray(self.sources[n, "GPP"] * 86400, dtype=float)
            np.testing.assert_array_equal(candidate.output["GPP"][:, col], expected)
            np.testing.assert_array_equal(candidate.output["TSOI"][:, col],
                                          np.asarray(self.sources[n, "TSOI"] * 1.0, dtype=float))
        np.testing.assert_array_equal(candidate.output["taxis"],
                                      2018 + np.arange(8760, dtype=float) / 8760)
        self.assertEqual(report["members"], 3)
        self.assertEqual(report["variables"]["GPP"]["aggregate_units"], "gC/m^2/day")

    def test_probe_reads_requested_nonconsecutive_members_without_pickle(self):
        args = self.args()
        args.output_pickle = None
        args.probe_members = "g00001,g00004"
        report = reconstruct(args)
        self.assertEqual(report["member_ids"], ["g00001", "g00004"])
        self.assertEqual(set(report["variables"]), {"GPP", "TSOI"})
        self.assertFalse(self.candidate.exists())

    def test_legacy_shift_uses_native_early_hour_and_omits_accepted_last(self):
        args = self.args()
        args.time_mode = "legacy-ppe2-shifted"
        report = reconstruct(args)
        with self.candidate.open("rb") as stream:
            candidate = pickle.load(stream)
        for col, n in enumerate(self.ids):
            with Dataset(self.sources[n, "native_path"]) as ds:
                first = np.asarray(ds["GPP"][:2, 0] * 86400, dtype=float)[0]
            expected = np.concatenate((np.asarray([first]),
                np.asarray(self.sources[n, "GPP"][:-1] * 86400, dtype=float)))
            np.testing.assert_array_equal(candidate.output["GPP"][:, col], expected)
            expected_temperature = np.concatenate(([float(np.float32(260+n))],
                np.asarray(self.sources[n, "TSOI"][:-1] * 1.0, dtype=float)))
            np.testing.assert_array_equal(candidate.output["TSOI"][:, col], expected_temperature)
        self.assertEqual(report["time_mode"], "legacy-ppe2-shifted")
        self.assertEqual(report["taxis_label_offset_hours"], 1)
        self.assertEqual(len(report["early_sources"]), len(self.ids))

    def test_legacy_shift_rejects_missing_early_hour_or_bad_bridge(self):
        args = self.args()
        args.time_mode = "legacy-ppe2-shifted"
        native = self.sources[1, "native_path"]
        with Dataset(native, "r+") as ds:
            ds["time_bounds"][0, :] = [0, 0]
        with self.assertRaises(ValueError):
            reconstruct(args)
        self.assertFalse(self.candidate.exists())
        with Dataset(native, "r+") as ds:
            ds["time_bounds"][0, :] = [-1, 0]
            ds["GPP"][1, 0] = np.float32(0.5)
        with self.assertRaises(ValueError):
            reconstruct(args)
        self.assertFalse(self.candidate.exists())

    def test_declared_authority_hash_mismatch_fails_closed(self):
        args = self.args()
        args.input_sha256 = "0" * 64
        with self.assertRaisesRegex(ValueError, "input pickle authority hash mismatch"):
            reconstruct(args)
        self.assertFalse(self.candidate.exists())
        args.input_sha256 = None
        args.inventory_sha256 = "0" * 64
        with self.assertRaisesRegex(ValueError, "inventory authority hash mismatch"):
            reconstruct(args)
        self.assertFalse(self.candidate.exists())

    def test_incomplete_or_duplicate_inventory_fails_without_candidate(self):
        for rows in (self.rows[:-1], self.rows + [self.rows[0]]):
            self.write_rows(rows)
            with self.assertRaises(ValueError):
                reconstruct(self.args())
            self.assertFalse(self.candidate.exists())

    def test_wrong_row_path_and_existing_candidate_fail(self):
        wrong = json.loads(json.dumps(self.rows))
        wrong[0]["sample_row"] = 2
        self.write_rows(wrong)
        with self.assertRaises(ValueError):
            reconstruct(self.args())
        wrong = json.loads(json.dumps(self.rows))
        wrong[0]["historical_products"]["GPP"]["path"] = str(self.root / "other.nc")
        self.write_rows(wrong)
        with self.assertRaises(ValueError):
            reconstruct(self.args())
        self.write_rows(self.rows)
        self.candidate.write_text("do not replace")
        with self.assertRaises(ValueError):
            reconstruct(self.args())
        self.assertEqual(self.candidate.read_text(), "do not replace")

    def test_wrong_site_case_variable_and_nonempty_input_fail(self):
        for mutation in ("site", "case", "variable"):
            wrong = json.loads(json.dumps(self.rows))
            if mutation == "site":
                wrong[0]["site"] = "OTHER"
            elif mutation == "case":
                wrong[0]["historical_run_dir"] = str(self.root / "wrong_case")
            else:
                wrong[0]["historical_products"]["EXTRA"] = wrong[0]["historical_products"]["GPP"]
            self.write_rows(wrong)
            with self.assertRaises(ValueError):
                reconstruct(self.args())
            self.assertFalse(self.candidate.exists())
        self.write_rows(self.rows)
        self.case.output = {"GPP": np.zeros((1, 1))}
        self.base.write_bytes(pickle.dumps(self.case))
        with self.assertRaisesRegex(ValueError, "already has aggregate"):
            reconstruct(self.args())

    def test_duplicate_gap_and_terminal_interval_fail(self):
        path = Path(self.rows[0]["historical_products"]["GPP"]["path"])
        for index, bounds in ((1, [0, 1]), (1, [2, 3]), (8759, [8760, 8761])):
            with Dataset(path, "r+") as ds:
                old = np.asarray(ds["time_bounds"][index, :]).copy()
                ds["time_bounds"][index, :] = bounds
            with self.assertRaises(ValueError):
                reconstruct(self.args())
            self.assertFalse(self.candidate.exists())
            with Dataset(path, "r+") as ds:
                ds["time_bounds"][index, :] = old

    def test_shifted_hour_and_selected_fill_fail_atomically(self):
        path = Path(self.rows[0]["historical_products"]["GPP"]["path"])
        with Dataset(path, "r+") as ds:
            ds["time_bounds"][0, :] = [1, 2]
        with self.assertRaises(ValueError):
            reconstruct(self.args())
        self.assertFalse(self.candidate.exists())
        with Dataset(path, "r+") as ds:
            ds["time_bounds"][0, :] = [0, 1]
            ds["GPP"][0, 0] = ds["GPP"]._FillValue
        with self.assertRaises(ValueError):
            reconstruct(self.args())
        self.assertFalse(self.candidate.exists())


if __name__ == "__main__":
    unittest.main()
