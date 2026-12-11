import json
import tempfile
import unittest
from pathlib import Path

from scripts.parse_cis_v6 import parse_benchmark, run_pipeline


SAMPLE_BENCHMARK = {
    "Framework": "CIS",
    "Name": "CIS Microsoft Azure Foundations Benchmark v6.0.0",
    "Version": "6.0",
    "Requirements": [
        {
            "Id": "7.1",
            "Description": "Ensure RDP is restricted",
            "Attributes": [
                {
                    "Section": "7 Networking Services",
                    "Profile": "Level 1",
                    "AssessmentStatus": "Automated",
                    "AuditProcedure": (
                        "- **Policy ID:** [22730e10-96f6-4aac-ad84-9383d35b5917]"
                        "(https://portal.azure.com) **- Name:** 'Management ports should be closed'"
                    ),
                }
            ],
        },
        {
            "Id": "7.2",
            "Description": "Ensure SSH is restricted",
            "Attributes": [
                {
                    "Section": "7 Networking Services",
                    "Profile": "Level 1",
                    "AssessmentStatus": "Automated",
                    "AuditProcedure": (
                        "- **Policy ID:** [22730e10-96f6-4aac-ad84-9383d35b5917]"
                        "(https://portal.azure.com) **- Name:** 'Management ports should be closed'"
                    ),
                }
            ],
        },
        {
            "Id": "6.1.2.9",
            "Description": "Ensure Activity Log Alert Exists for Public IP",
            "Attributes": [
                {
                    "Section": "6 Management and Governance Services",
                    "SubSection": "6.1 Logging and Monitoring",
                    "Profile": "Level 1",
                    "AssessmentStatus": "Automated",
                    "AuditProcedure": (
                        "- **Policy ID:** [1513498c-3091-461a-b321-e9b433218d28]"
                        "(https://portal.azure.com) **- Name:** 'Enable logging by category group'"
                    ),
                }
            ],
        },
        {
            "Id": "5.1.1",
            "Description": "Ensure security defaults is Enabled in Entra ID",
            "Attributes": [
                {
                    "Section": "5 Identity Services",
                    "Profile": "Level 1",
                    "AssessmentStatus": "Automated",
                    "AuditProcedure": "",
                }
            ],
        },
        {
            "Id": "9.1.1",
            "Description": "Ensure Soft Delete for Azure File Shares is Enabled",
            "Attributes": [
                {
                    "Section": "9 Storage Services",
                    "Profile": "Level 1",
                    "AssessmentStatus": "Automated",
                    "AuditProcedure": "",
                }
            ],
        },
        {
            "Id": "3.1.1",
            "Description": "Level 2 control should be excluded",
            "Attributes": [
                {
                    "Section": "3 Compute Services",
                    "Profile": "Level 2",
                    "AssessmentStatus": "Manual",
                    "AuditProcedure": "",
                }
            ],
        },
    ],
}


class TestParseCisV6(unittest.TestCase):
    def test_filters_level2_and_classifies_controls(self) -> None:
        rows, l2_count = parse_benchmark(SAMPLE_BENCHMARK)
        self.assertEqual(l2_count, 1)
        self.assertEqual(len(rows), 5)

        by_id = {r["CIS_Recommendation_ID"]: r for r in rows}
        self.assertIn("22730e10-96f6-4aac-ad84-9383d35b5917 (x2)", by_id["7.1"]["Duplicate_Policy_Flag"])
        self.assertEqual(by_id["7.1"]["Mapping_Status"], "Standard_Builtin_Policy")
        self.assertEqual(by_id["6.1.2.9"]["Mapping_Status"], "Mismatch_Verify_Source")
        self.assertEqual(by_id["5.1.1"]["Mapping_Status"], "Non_Policy_Control")
        self.assertEqual(by_id["9.1.1"]["Mapping_Status"], "Custom_Policy_Candidate_Or_Lookup")

    def test_run_pipeline_splits_custom_candidates_and_non_policy(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            input_file = root / "benchmarks/CIS Azure 6.0.json"
            input_file.parent.mkdir(parents=True, exist_ok=True)
            input_file.write_text(json.dumps(SAMPLE_BENCHMARK), encoding="utf-8")

            stats = run_pipeline(input_file, root)
            self.assertEqual(stats["level1"], 5)
            self.assertEqual(stats["level2"], 1)
            self.assertEqual(stats["unique_builtin_policies"], 1)
            self.assertEqual(stats["custom_policy_candidates"], 2)
            self.assertEqual(stats["non_policy_controls"], 1)

            self.assertTrue((root / "catalog/custom_policy_candidates.csv").exists())
            self.assertTrue((root / "catalog/non_policy_control_register.csv").exists())

            tfvars_path = root / "infra/terraform/generated/policy_mappings.auto.tfvars.json"
            tfvars = json.loads(tfvars_path.read_text(encoding="utf-8"))
            self.assertEqual(len(tfvars["policy_definitions"]), 1)
            self.assertEqual(tfvars["policy_definitions"][0]["cis_ids"], ["7.1", "7.2"])


if __name__ == "__main__":
    unittest.main()
