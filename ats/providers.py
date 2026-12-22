"""Offline export readers and explicit, non-network account capabilities."""

import csv, io, zipfile
from dataclasses import dataclass
from typing import Protocol
from defusedxml import ElementTree
from openpyxl import load_workbook


class ImportProblem(ValueError):
    """Only fixed, non-personal error descriptions belong here."""


class ConnectionUnavailable(RuntimeError):
    pass


class RateLimited(ConnectionUnavailable):
    def __init__(self, retry_after):
        self.retry_after = retry_after
        super().__init__("Provider rate limit reached.")


@dataclass(frozen=True)
class Page:
    records: list
    next_cursor: str | None = None
    checkpoint: str | None = None


class RecruitmentProvider(Protocol):
    def test_connection(self) -> bool: ...
    def health(self) -> str: ...
    def fetch_jobs(self, cursor=None) -> Page: ...
    def fetch_applications(self, job, cursor=None, since=None) -> Page: ...
    def sync(self, checkpoint=None) -> Page: ...


class DisabledAccount:
    # An environment variable name is a reference, never a credential or authorization.
    credential_ref: str

    def test_connection(self):
        return False

    def health(self):
        return "Awaiting authorization"

    def fetch_jobs(self, cursor=None):
        raise ConnectionUnavailable(self.health())

    def fetch_applications(self, job, cursor=None, since=None):
        raise ConnectionUnavailable(self.health())

    def sync(self, checkpoint=None):
        raise ConnectionUnavailable(self.health())


class ApnaProvider(DisabledAccount):
    credential_ref = "APNA_CREDENTIAL_REF"


class WorkIndiaProvider(DisabledAccount):
    credential_ref = "WORKINDIA_CREDENTIAL_REF"


class ReadOnlySheetsProvider(DisabledAccount):
    credential_ref = "SHEETS_READONLY_CREDENTIAL_REF"


BOARDS = {"Apna": ApnaProvider(), "WorkIndia": WorkIndiaProvider()}


def office_zip(data, part):
    z = zipfile.ZipFile(io.BytesIO(data))
    if (
        part not in z.namelist()
        or len(z.filelist) > 300
        or len(set(z.namelist())) != len(z.filelist)
        or sum(i.file_size for i in z.filelist) > 8000000
        or any(
            i.flag_bits & 1
            or i.filename.lower().endswith(".bin")
            or "externallinks/" in i.filename.lower()
            for i in z.filelist
        )
    ):
        raise ImportProblem(
            "Unsupported archive, active content or expanded file over 8 MB."
        )
    return z


def validate(rows):
    out = []
    for n, row in enumerate(rows, 1):
        if n > 520 or len(row) > 80:
            raise ImportProblem("Limit of 520 lines and 80 columns per file.")
        if any(len(cell) > 4096 or "\x00" in cell for cell in row):
            raise ImportProblem("Invalid cell or content over 4096 characters.")
        out.append(row)
    return out


class FileProvider:
    def __init__(self, data=None):
        self.table = self.rows(data) if data is not None else []

    def test_connection(self):
        return bool(self.table)

    def health(self):
        return "Local file only"

    def fetch_jobs(self, cursor=None):
        return Page([])

    def fetch_applications(self, job=None, cursor=None, since=None):
        # Return raw rows only. Job ownership and header mapping are checked in intake.
        start = int(cursor or since or 0)
        if not 0 <= start <= len(self.table):
            raise ImportProblem("Invalid file offset.")
        end = min(start + 100, len(self.table))
        return Page(
            self.table[start:end], str(end) if end < len(self.table) else None, str(end)
        )

    def sync(self, checkpoint=None):
        return self.fetch_applications(since=checkpoint)


class CSVProvider(FileProvider):
    def rows(self, data):
        if data.startswith((b"PK", b"\xd0\xcf")):
            raise ImportProblem("Use a CSV text file.")
        try:
            content = data.decode(
                "utf-16" if data.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
            )
        except UnicodeError:
            raise ImportProblem("Save the CSV as UTF-8 or BOM-marked UTF-16.") from None
        # Ignore preamble titles when selecting the delimiter.
        choices = [",", ";", "\t"]
        sep = max(
            choices,
            key=lambda c: max(
                (l.count(c) for l in content[:8192].splitlines()[:20]), default=0
            ),
        )
        return validate(
            csv.reader(io.StringIO(content, newline=""), delimiter=sep, strict=True)
        )


class ExcelProvider(FileProvider):
    def rows(self, data):
        if not data.startswith(b"PK\x03\x04"):
            raise ImportProblem("Expected an XLSX workbook.")
        with office_zip(data, "xl/workbook.xml") as z:
            for part in z.namelist():
                if part.startswith("xl/worksheets/") and part.endswith(".xml"):
                    # Check actual coordinates too. Incorrect dimension metadata can hide rows.
                    from openpyxl.utils.cell import coordinate_to_tuple

                    for _, element in ElementTree.iterparse(
                        io.BytesIO(z.read(part)), events=("end",)
                    ):
                        tag = element.tag.split("}")[-1]
                        if tag == "f":
                            raise ImportProblem(
                                "Formula cells are blocked. Export values only."
                            )
                        if tag == "c":
                            row, col = coordinate_to_tuple(element.attrib["r"])
                            if not 1 <= row <= 520 or not 1 <= col <= 80:
                                raise ImportProblem(
                                    "Excel limit is 520 lines and 80 columns."
                                )
                        if tag == "row" and int(element.get("r", 0)) > 520:
                            raise ImportProblem("Excel limit is 520 lines.")
                        element.clear()
        book = load_workbook(
            io.BytesIO(data), read_only=True, keep_links=False, data_only=False
        )
        try:
            if len(book.sheetnames) != 1:
                raise ImportProblem("Use one worksheet per file.")
            sheet = book.worksheets[0]
            if (sheet.max_column or 0) > 80 or (sheet.max_row or 0) > 520:
                raise ImportProblem("Excel limit is 520 lines and 80 columns.")
            rows = []
            for cells in sheet.iter_rows(max_row=520, max_col=80):
                if any(c.data_type in ("f", "e") for c in cells):
                    raise ImportProblem("Remove formulas and error cells.")
                row = [
                    str(c.value if c.value is not None else "").strip() for c in cells
                ]
                while row and not row[-1]:
                    row.pop()
                rows.append(row)
            return validate(rows)
        finally:
            book.close()


def read_upload(filename, data):
    ext = filename.rsplit(".", 1)[-1].lower()
    provider = {"csv": CSVProvider, "xlsx": ExcelProvider}.get(ext)
    if not provider:
        raise ImportProblem(
            "Use CSV or XLSX. Convert legacy XLS to values only in a trusted offline editor."
        )
    if not data:
        raise ImportProblem("Empty file.")
    try:
        return provider().rows(data)
    except ImportProblem:
        raise
    except Exception:
        raise ImportProblem(
            "Unreadable file. Check encoding, workbook format and quoting."
        ) from None


def safe_cell(value):
    value = str(value)
    return (
        "'" + value
        if value.lstrip(" \t\r\n\ufeff").startswith(
            ("=", "+", "-", "@", "＝", "＋", "－", "＠")
        )
        or value.startswith(("\t", "\r", "\n"))
        else value
    )
