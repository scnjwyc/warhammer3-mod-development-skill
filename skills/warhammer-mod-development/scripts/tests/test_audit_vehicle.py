"""Offline reference, overlay and portability tests for the vehicle audit."""
import csv
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "audit_vehicle.py"
spec = importlib.util.spec_from_file_location("vehicle_audit", SCRIPT)
vehicle = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vehicle)


class VehicleAuditTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "mod"
        self.source.mkdir()
        self.vanilla = self.root / "vanilla"
        self.vanilla.mkdir()
        self.write(self.vanilla, "main_units", [("unit_a", "land_a")])
        self.write(self.vanilla, "land_units", [("land_a", "body", "engine", "mount", "joint")])
        self.write(self.vanilla, "battlefield_engines", [("engine", "engine_entity")])
        self.write(self.vanilla, "mounts", [("mount", "mount_entity")])
        self.write(self.vanilla, "land_unit_articulated_vehicles", [("joint", "joint_entity")])
        self.write(self.vanilla, "battle_entities", [
            ("body", "4", "0.7"), ("engine_entity", "4", "0.7"),
            ("mount_entity", "7", "1.5"), ("joint_entity", "4", "0.7"),
        ])

    def write(self, root, table, rows, filename="data", header=None):
        path = root / (table + "_tables") / (filename + ".tsv")
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
            writer.writerow(header or vehicle.FIELDS[table])
            writer.writerow([f"#{table}_tables;0;db/{table}_tables/{filename}"])
            writer.writerows(rows)
        return path

    def run_audit(self):
        return vehicle.audit(self.source, self.vanilla, "unit_a")

    def test_four_chains_and_inputs_remain_unchanged(self):
        before = {p: p.read_bytes() for p in self.root.rglob("*.tsv")}
        result = self.run_audit()
        self.assertTrue(result["ok"])
        self.assertEqual(len(result["speed_chain"]), 4)
        self.assertEqual(result["speed_chain"][-1]["entity"], "joint_entity")
        self.assertTrue(result["mixed_run_speeds"])
        self.assertEqual(before, {p: p.read_bytes() for p in self.root.rglob("*.tsv")})

    def test_source_overlay_uses_named_key_and_records_origin(self):
        path = self.write(self.source / "db", "battle_entities", [("9", "2", "joint_entity")],
                          header=("run_speed", "acceleration", "key"))
        result = self.run_audit()
        self.assertEqual(result["speed_chain"][-1]["run_speed"], "9")
        record = next(r for r in result["resolved_records"] if r["key"] == "joint_entity")
        self.assertEqual(record["selected"], {"layer": "source", "file": str(path), "line": 3})
        self.assertEqual(len(record["definitions"]), 2)
        self.assertIn("run_speed", record["overridden_fields"])

    def test_missing_intermediate_and_missing_unit_are_reported(self):
        self.write(self.source, "land_units", [("land_a", "body", "absent", "", "")])
        result = self.run_audit()
        self.assertFalse(result["ok"])
        self.assertEqual(result["missing_references"][0]["key"], "absent")
        result = vehicle.audit(self.source, self.vanilla, "land_a")
        self.assertFalse(result["ok"])
        self.assertIsNone(result["land_unit"])
        self.assertEqual(result["missing_references"][0]["table"], "main_units")

    def test_same_layer_conflict_does_not_guess_filename_priority(self):
        self.write(self.source, "battle_entities", [("joint_entity", "9", "2")], "a")
        self.write(self.source, "battle_entities", [("joint_entity", "10", "2")], "z")
        result = self.run_audit()
        self.assertFalse(result["ok"])
        self.assertEqual(result["conflicts"][0]["key"], "joint_entity")
        self.assertEqual(len(result["conflicts"][0]["definitions"]), 2)
        self.assertNotIn("joint_entity", [r["entity"] for r in result["speed_chain"]])

    def test_identical_duplicates_are_traceable_and_not_ambiguous(self):
        for name in ("a", "z"):
            self.write(self.source, "battle_entities", [("joint_entity", "9", "2")], name)
        result = self.run_audit()
        self.assertTrue(result["ok"])
        record = next(r for r in result["resolved_records"] if r["key"] == "joint_entity")
        self.assertEqual(len(record["definitions"]), 3)

    def test_bad_directory_schema_row_and_numeric_input_fail(self):
        with self.assertRaisesRegex(ValueError, "directory"):
            vehicle.audit(self.root / "absent", self.vanilla, "unit_a")
        with self.assertRaisesRegex(ValueError, "explicit"):
            vehicle.audit(self.source, self.vanilla, "")
        path = self.write(self.source, "battle_entities", [("joint_entity", "NaN", "2")])
        with self.assertRaisesRegex(ValueError, "Invalid run_speed"):
            self.run_audit()
        self.write(self.source, "battle_entities", [("joint_entity", "9")])
        with self.assertRaisesRegex(ValueError, "Column mismatch"):
            self.run_audit()
        path.write_text("key\trun_speed\n#battle_entities_tables;0;x\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "columns"):
            self.run_audit()

    def test_relocated_cli_from_an_unrelated_directory_and_exit_codes(self):
        relocated = self.root / "portable" / "audit_vehicle.py"
        relocated.parent.mkdir()
        shutil.copyfile(SCRIPT, relocated)
        command = [sys.executable, "-B", "-X", "utf8", str(relocated), str(self.source),
                   "--vanilla", str(self.vanilla), "--unit", "unit_a"]
        result = subprocess.run(command, cwd=self.root, capture_output=True, text=True,
                                encoding="utf-8", check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(json.loads(result.stdout)["speed_chain"]), 4)
        command[-1] = "missing"
        result = subprocess.run(command, cwd=self.root, capture_output=True, text=True,
                                encoding="utf-8", check=False)
        self.assertEqual(result.returncode, 1)
        self.assertFalse(json.loads(result.stdout)["ok"])
        result = subprocess.run(command[:-2], cwd=self.root, capture_output=True, text=True,
                                encoding="utf-8", check=False)
        self.assertEqual(result.returncode, 2)


if __name__ == "__main__":
    unittest.main()
