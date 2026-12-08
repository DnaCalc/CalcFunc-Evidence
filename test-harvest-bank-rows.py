import csv
import gzip
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


HERE = Path(__file__).resolve().parent
RECAPTURE = Path("recaptures/excel-20625/dc-uxtku.json")
SWEEP = Path("readings/excel-20527/discrepancies/sweep.json")


class HarvestDiscrepancies(unittest.TestCase):
    def test_sweep_00009555_is_held_from_archive_and_lane_intake(self):
        held = json.loads((HERE / RECAPTURE).read_text())["rows"][0]
        later = {**held, "excel_build": "16.0.20625.20174"}
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            evidence, runs = root / "evidence", root / "runs"
            archive = evidence / f"{SWEEP}.gz"
            archive.parent.mkdir(parents=True)
            (evidence / RECAPTURE).parent.mkdir(parents=True)
            shutil.copyfile(HERE / RECAPTURE, evidence / RECAPTURE)

            raw = json.dumps({"format": "dnacalc-study-bank/1", "lane": "sweep",
                              "rows": [held, later]}).encode() + b"\n"
            blob = gzip.compress(raw, mtime=0)
            archive.write_bytes(blob)
            with (evidence / "discrepancies-manifest.tsv").open("w") as handle:
                writer = csv.writer(handle, delimiter="\t", lineterminator="\n")
                writer.writerow(("path", "raw_bytes", "raw_sha256", "gz_bytes", "gz_sha256"))
                writer.writerow((SWEEP, len(raw), hashlib.sha256(raw).hexdigest(),
                                 len(blob), hashlib.sha256(blob).hexdigest()))

            source = runs / held["source"]
            source.parent.mkdir(parents=True)
            reading = {field: held[field] for field in
                       ("excel_build", "cpu", "platform", "bitness", "timestamp", "invocation")}
            reading.update(id="r0", source=held["original_source"])
            witness = {"id": held["locator"], "args": held["args"], "reading": "r0",
                       "expected_bits": held["expected_bits"],
                       "calc_func": held["discrepancy"]["recorded"]}
            source.write_text(json.dumps({"format": "dnacalc-witness-set/1", "function": held["function"],
                                          "readings": [reading], "witnesses": [witness]}))

            subprocess.run([sys.executable, str(HERE / "harvest-bank-rows.py"), "--intake-only",
                            "--evidence", str(evidence), "--runs", str(runs), "sweep"], check=True)
            with gzip.open(archive, "rt") as handle:
                self.assertEqual(json.load(handle)["rows"], [later])


if __name__ == "__main__":
    unittest.main()
