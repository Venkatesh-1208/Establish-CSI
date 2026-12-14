import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from scripts.merge_all_benchmarks import merge_all, parse_excel_benchmark


def _create_minimal_xlsx(path: Path, sheets: dict[str, list[list[str]]]) -> None:
    """Create a valid minimal .xlsx workbook using only Python stdlib."""
    content_types = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
  {overrides}
</Types>"""

    rels_root = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>
</Relationships>"""

    wb_sheets = []
    wb_rels = []
    overrides = []
    sheet_xmls = {}

    for idx, (sname, rows) in enumerate(sheets.items(), start=1):
        rid = f"rId{idx}"
        wb_sheets.append(f'<sheet name="{sname}" sheetId="{idx}" r:id="{rid}"/>')
        wb_rels.append(
            f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{idx}.xml"/>'
        )
        overrides.append(
            f'<Override PartName="/xl/worksheets/sheet{idx}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        )
        xml_rows = []
        for r_idx, row in enumerate(rows, start=1):
            cells = []
            for c_idx, val in enumerate(row):
                col_letter = chr(ord("A") + c_idx)
                escaped = (
                    val.replace("&", "&amp;")
                    .replace("<", "&lt;")
                    .replace(">", "&gt;")
                )
                cells.append(
                    f'<c r="{col_letter}{r_idx}" t="inlineStr"><is><t>{escaped}</t></is></c>'
                )
            xml_rows.append(f'<row r="{r_idx}">{"".join(cells)}</row>')
        sheet_xmls[f"xl/worksheets/sheet{idx}.xml"] = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            f'<sheetData>{"".join(xml_rows)}</sheetData></worksheet>'
        )

    wb_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f'<sheets>{"".join(wb_sheets)}</sheets></workbook>'
    )
    wb_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        f'{"".join(wb_rels)}</Relationships>'
    )

    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("[Content_Types].xml", content_types.format(overrides="".join(overrides)))
        zf.writestr("_rels/.rels", rels_root)
        zf.writestr("xl/workbook.xml", wb_xml)
        zf.writestr("xl/_rels/workbook.xml.rels", wb_rels_xml)
        for s_path, s_xml in sheet_xmls.items():
            zf.writestr(s_path, s_xml)


class TestMergeAllBenchmarks(unittest.TestCase):
    def test_reads_xlsx_filters_level2_and_merges_with_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bdir = root / "benchmarks"
            bdir.mkdir(parents=True, exist_ok=True)

            # 1. Foundations JSON sharing a policy with AKS Excel
            foundations = {
                "Name": "CIS Microsoft Azure Foundations Benchmark v6.0.0",
                "Requirements": [
                    {
                        "Id": "7.1",
                        "Description": "Ensure RDP is restricted",
                        "Attributes": [
                            {
                                "Section": "7 Networking Services",
                                "Profile": "Level 1",
                                "AssessmentStatus": "Automated",
                                "AuditProcedure": "Policy ID: 22730e10-96f6-4aac-ad84-9383d35b5917",
                            }
                        ],
                    }
                ],
            }
            (bdir / "CIS Azure 6.0.json").write_text(json.dumps(foundations), encoding="utf-8")

            # 2. AKS Excel file with L1 + L2 rows and a shared Policy GUID + an unmapped L1 row
            aks_xlsx = bdir / "CIS_AKS_v2.0.xlsx"
            _create_minimal_xlsx(
                aks_xlsx,
                {
                    "Combined Profiles": [
                        ["Recommendation #", "Title", "Profile", "Assessment Status", "Audit Procedure"],
                        ["3.1.1", "Ensure management ports closed", "Level 1", "Automated", "Policy ID: 22730e10-96f6-4aac-ad84-9383d35b5917"],
                        ["4.1.1", "Ensure Azure Policy Add-on enabled", "Level 1", "Automated", "Check cluster addon"],
                        ["5.1.1", "Level 2 AKS hardening", "Level 2", "Manual", "Manual check"],
                    ]
                },
            )

            e_rows, l2_skipped = parse_excel_benchmark(aks_xlsx)
            self.assertEqual(len(e_rows), 2)
            self.assertEqual(l2_skipped, 1)

            stats = merge_all(bdir, root)
            self.assertEqual(stats["total_level1"], 3)
            self.assertEqual(stats["total_level2_excluded"], 1)
            # 7.1 and AKS 3.1.1 share 22730e10... -> 1 consolidated Policy!
            self.assertEqual(stats["unique_builtin_policies"], 1)
            self.assertEqual(stats["custom_policy_candidates"], 1)

            tfvars = json.loads(
                (root / "infra/terraform/generated/policy_mappings.auto.tfvars.json").read_text(encoding="utf-8")
            )
            entry = tfvars["policy_definitions"][0]
            self.assertEqual(entry["group_names"], ["AKS", "Foundations"])
            self.assertEqual(entry["cis_ids"], ["Foundations:7.1", "AKS:3.1.1"])


if __name__ == "__main__":
    unittest.main()
