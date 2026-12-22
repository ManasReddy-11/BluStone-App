import io, re
from django.core.exceptions import ValidationError
from pypdf import PdfReader
from defusedxml import ElementTree


def extract(text):
    facts = []
    for n, line in enumerate(text.splitlines(), 1):
        m = re.match(
            r"(?i)^\s*(employment|experience|skills|education|languages|name)\s*[:–-]\s*(.+)",
            line,
        )
        if m:
            facts.append(
                dict(field=m[1].lower(), value=m[2].strip(), line=n, quote=line)
            )
    return dict(
        text=text,
        facts=facts,
        missing=sorted(
            {"employment", "skills", "education"} - {x["field"] for x in facts}
        ),
    )


class ResumeExtractor:
    def read(self, file):
        from .intake import office_zip

        if not file:
            return {}
        try:
            data = file.read()
            if len(data) > 2000000:
                raise ValueError()
            if (
                file.name.lower().endswith(".pdf")
                and data.startswith(b"%PDF-")
                and file.content_type == "application/pdf"
            ):
                pdf = PdfReader(io.BytesIO(data), strict=True)
                if pdf.is_encrypted or len(pdf.pages) > 10:
                    raise ValueError()
                text = "\n".join(p.extract_text() for p in pdf.pages)
            elif (
                file.name.lower().endswith(".docx")
                and file.content_type
                == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            ):
                part = "word/document.xml"
                doc = ElementTree.fromstring(office_zip(data, part).read(part))
                text = "\n".join(
                    "".join(t.text or "" for t in p.findall(".//{*}t"))
                    for p in doc.findall(".//{*}p")
                )
            else:
                raise ValueError()
            if not text.strip() or len(text) > 60000 or "\x00" in text:
                raise ValueError()
            return extract(text)
        except Exception:
            raise ValidationError(
                "Use a readable PDF or DOCX up to 2 MB, or apply without it."
            ) from None
