"""Write only fictional fixtures with fresh dates to a chosen development directory."""

from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
import csv, sys
from openpyxl import Workbook


def generate(folder):
    folder.mkdir(exist_ok=True, parents=True)
    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    with (folder / "apna-synthetic.csv").open(
        "w", encoding="utf-8-sig", newline=""
    ) as file:
        csv.writer(file).writerows(
            [
                ["SYNTHETIC EXAMPLE - illustrative Apna headers only"],
                [
                    "Candidate Name",
                    "Email ID",
                    "Mobile No.",
                    "Candidate ID",
                    "Job ID",
                    "Applied On",
                    "Qualification",
                    "Languages Known",
                    "Current Location",
                    "Expected Salary",
                    "Skills",
                    "Notice Period",
                    "Experience",
                    "Gender",
                ],
                [
                    "Synthetic North",
                    "north@example.invalid",
                    "0000000001",
                    "DEMO-A1",
                    "JOB-A",
                    today,
                    "Demo diploma",
                    "English, Kannada",
                    "Hebbal",
                    "",
                    "CRM",
                    "2 weeks",
                    "2 years",
                    "Ignored",
                ],
                [
                    "Synthetic Lake",
                    "lake@example.invalid",
                    "0000000002",
                    "DEMO-A2",
                    "JOB-A",
                    today,
                    "Demo degree",
                    "Hindi",
                    "Jakkur",
                    "",
                    "Sales",
                    "",
                    "1 year",
                    "Ignored",
                ],
            ]
        )
    b = Workbook()
    sheet = b.active
    sheet.title = "Synthetic WorkIndia"
    sheet.append(["SYNTHETIC EXAMPLE - illustrative WorkIndia headers only"])
    sheet.append(
        [
            "Applicant Name",
            "Email address",
            "Contact Number",
            "Profile ID",
            "Job Post ID",
            "Application Date",
            "Education",
            "Area",
            "Key Skills",
            "Work Experience",
        ]
    )
    sheet.append(
        [
            "Synthetic North",
            "NORTH@example.invalid",
            "+91 0000000001",
            "DEMO-W1",
            "JOB-W",
            today,
            "Demo diploma",
            "Hebbal",
            "CRM",
            "2 years",
        ]
    )
    sheet.append(
        [
            "Synthetic Park",
            "park@example.invalid",
            "0000000003",
            "DEMO-W2",
            "JOB-W",
            today,
            "Demo certificate",
            "Yelahanka",
            "Calling",
            "3 years",
        ]
    )
    b.save(folder / "workindia-synthetic.xlsx")


if __name__ == "__main__":
    generate(Path(sys.argv[1]) if len(sys.argv) > 1 else Path("tests/synthetic"))
