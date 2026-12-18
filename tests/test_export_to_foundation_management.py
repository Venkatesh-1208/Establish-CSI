import csv
import json
import tempfile
import unittest
from pathlib import Path

from scripts.export_to_foundation_management import build_initiative_json


class TestExportToFoundationManagement(unittest.TestCase):
    def test_excludes_deprecated_and_formats_foundation_management_schema(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cons = root / "combined_l1_consolidated.csv"
            val = root / "policy_validation_report.csv"

            with cons.open("w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(
                    f,
                    fieldnames=[
                        "Baseline_Control_ID",
                        "Azure_Policy_ID",
                        "Source_Benchmarks",
                        "Mapped_CIS_IDs",
                    ],
                )
                w.writeheader()
                w.writerow({
                    "Baseline_Control_ID": "BASE-L1-001",
                    "Azure_Policy_ID": "22730e10-96f6-4aac-ad84-9383d35b5917",
                    "Source_Benchmarks": "Foundations; AKS",
                    "Mapped_CIS_IDs": "Foundations:7.1; AKS:3.1.1",
                })
                w.writerow({
                    "Baseline_Control_ID": "BASE-L1-002",
                    "Azure_Policy_ID": "eb4d34ab-0929-491c-bbf3-61e13da19f9a",
                    "Source_Benchmarks": "Compute",
                    "Mapped_CIS_IDs": "Compute:2.7",
                })

            with val.open("w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(
                    f,
                    fieldnames=["CIS_ID", "Policy_ID", "Allowed_Effects", "Required_Params", "Status"],
                )
                w.writeheader()
                w.writerow({
                    "CIS_ID": "7.1",
                    "Policy_ID": "22730e10-96f6-4aac-ad84-9383d35b5917",
                    "Allowed_Effects": "Audit, Deny, Disabled",
                    "Required_Params": "",
                    "Status": "VALID",
                })
                w.writerow({
                    "CIS_ID": "2.7",
                    "Policy_ID": "eb4d34ab-0929-491c-bbf3-61e13da19f9a",
                    "Allowed_Effects": "Audit, Disabled",
                    "Required_Params": "",
                    "Status": "DEPRECATED_CHECK",
                })

            payload, stats = build_initiative_json(cons, val)
            self.assertEqual(stats["included_policies"], 1)
            self.assertEqual(len(stats["skipped_non_valid"]), 1)

            props = payload["properties"]
            self.assertEqual(props["policyType"], "Custom")
            self.assertEqual(len(props["policyDefinitions"]), 1)
            self.assertEqual(
                props["policyDefinitions"][0]["parameters"],
                {"effect": {"value": "Audit"}},
            )
            self.assertEqual(props["policyDefinitions"][0]["groupNames"], ["Foundations", "AKS"])
            # Ensure all 5 keys required by foundation_management/terraform/management/policy_sets.tf exist
            for grp in props["policyDefinitionGroups"]:
                for key in ("name", "displayName", "category", "description", "additionalMetadataId"):
                    self.assertIn(key, grp)


if __name__ == "__main__":
    unittest.main()
