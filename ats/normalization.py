"""Pure header discovery and recruitment field validation without external services."""

import re, unicodedata, datetime, json
from collections import Counter
from django.core.exceptions import ValidationError
from django.utils.crypto import salted_hmac
from django.utils import timezone
from .models import Application
from .forms import normalize_phone
from .providers import ImportProblem

ALIASES = {
    "name": "Candidate name|applicant name|full name|candidate|applicant|name of candidate|person",
    "phone": "Phone number|mobile|mobile no|phone no|contact number|contact no|mobile number|candidate mobile|candidate phone|contact|mobile no 91|whatsapp number|contact details|candidate mobile number",
    "email": "Email address|e mail|email id|candidate email|mail id|candidate email id",
    "locality": "Locality|location|current locality|area|current location|city|candidate location",
    "experience": "Experience|work experience|years of experience|total experience|experience years|relevant experience|experience in years",
    "qualification": "Qualification|education|highest qualification|educational qualification|highest education|degree",
    "skills": "Skills|key skills|skill set|skill",
    "languages": "Languages|languages known|language proficiency|language|spoken languages|languages spoken",
    "expectations": "Salary expectations|expected salary|salary expectation|expected ctc|expected monthly salary",
    "availability": "Interview availability|available for interview|available slots",
    "interest": "Candidate interest|interest status|interested|candidate interested",
    "notice": "Notice period|notice days|notice period days",
    "applied": "Application date|applied date|date of application|applied on|date applied|applied at|application time|application received on",
    "external_id": "External candidate ID|candidate id|applicant id|candidate code|profile id|user id",
    "external_job_id": "External job ID|job id|job post id|job code|posting id",
    "job": "Job applied for|job title|job role|role|position|applied for|job name|designation|position applied for",
    "source": "Recruitment source|platform|job portal|job board",
}


def canonical(value):
    return re.sub(r"[\W_]", "", unicodedata.normalize("NFKC", value).casefold())


FORBIDDEN = (
    "aadhaar",
    "aadhar",
    "pancard",
    "pannumber",
    "bank",
    "accountnumber",
    "gender",
    "religion",
    "marital",
    "caste",
    "dateofbirth",
    "birthdate",
    "photograph",
    "disability",
    "nationality",
    "passport",
    "identitynumber",
    "medical",
    "ethnicity",
    "sexual",
    "voterid",
    "fathername",
    "mothersname",
)


def forbidden(value):
    key = canonical(value)
    return key in (
        "age",
        "dob",
        "pan",
        "sex",
        "photo",
        "address",
        "salaryhistory",
    ) or any(s in key for s in FORBIDDEN)


def fields(mapping):
    return [
        (k, labels.split("|")[0], mapping.get(k, "")) for k, labels in ALIASES.items()
    ]


def detect(table, mapping):
    choices = {
        k: {canonical(v) for v in [k, *labels.split("|")]}
        for k, labels in ALIASES.items()
    }
    for k, v in mapping.items():
        if k in choices and v.strip():
            if forbidden(v) or not canonical(v):
                raise ImportProblem("Use only recruitment headers in the mapping.")
            choices[k] = {canonical(v)}

    def candidates(row):
        return {
            k: [
                i
                for i, h in enumerate(row)
                if canonical(h) in names and not forbidden(h)
            ]
            for k, names in choices.items()
        }

    if not table:
        raise ImportProblem("No header found.")
    pos = max(
        range(min(len(table), 20)),
        key=lambda i: sum(bool(v) for v in candidates(table[i]).values()),
    )
    header = table[pos]
    hits = candidates(header)
    if any(len(matches) > 1 for matches in hits.values()):
        raise ImportProblem(
            "Ambiguous columns. Map one exact header per field or rename duplicate columns."
        )
    indexes = {k: v[0] for k, v in hits.items() if v}
    if len(set(indexes.values())) != len(indexes):
        raise ImportProblem("The same column cannot supply two fields.")
    if "name" not in indexes or not ("phone" in indexes or "email" in indexes):
        raise ImportProblem(
            "Missing name or contact column. Map a name and phone or email."
        )
    return pos, indexes


def parse_date(value):
    text = value.strip().split(" ")[0].split("T")[0]
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d-%b-%Y", "%Y/%m/%d", "%d.%m.%Y"):
        try:
            return datetime.datetime.strptime(text, fmt).date()
        except ValueError:
            pass
    raise ImportProblem("Check application date. Use YYYY-MM-DD or DD/MM/YYYY.")


def digest(*parts):
    return salted_hmac(
        "hirelocal.import.v1",
        json.dumps(parts, ensure_ascii=False, sort_keys=True, default=str),
        algorithm="sha256",
    ).hexdigest()


def row_data(d, source, job, days, synthetic):
    today = timezone.localdate()
    if any(v.startswith(("=", "@", "-", "+")) for k, v in d.items() if k != "phone"):
        raise ImportProblem(
            "Formula-like cell in a mapped column. Provide plain values."
        )
    if d["source"] and canonical(d["source"]) not in {
        source.lower(),
        source.lower() + "jobs",
        source.lower() + "in",
    }:
        raise ImportProblem("Source does not match the selected board.")
    if d["job"] and d["job"].casefold() != " ".join(job.title.split()).casefold():
        raise ImportProblem(
            "Job title differs. Split the report by role and choose the matching job."
        )
    if not d["name"] or not (d["email"] or d["phone"]):
        raise ImportProblem("Name and email or phone are required.")
    try:
        d["phone"] = normalize_phone(d["phone"])
    except ValidationError:
        raise ImportProblem("Invalid phone number.") from None
    d["email"] = d["email"].lower()
    if not d["applied"] and (source == "Apna" or not synthetic):
        raise ImportProblem("Original application date required for retention.")
    date = parse_date(d["applied"]) if d["applied"] else today
    if date > today:
        raise ImportProblem("Application date is in the future.")
    expiry = date + datetime.timedelta(days=days)
    if expiry <= today:
        raise ImportProblem("Application is outside the permitted retention period.")
    if d["interest"]:
        label = {
            "yes": "Interested",
            "interested": "Interested",
            "no": "Not interested",
            "notinterested": "Not interested",
            "unknown": "Unknown",
            "followuplater": "Follow up later",
            "pending": "Unknown",
        }
        if canonical(d["interest"]) not in label:
            raise ImportProblem("Check candidate interest. Use Yes, No or Unknown.")
        d["interest"] = label[canonical(d["interest"])]
    else:
        d["interest"] = "Unknown"
    values = {k: v for k, v in d.items() if k not in ("job", "source", "applied")}
    for k, v in values.items():
        try:
            Application._meta.get_field(k).clean(v, None)
        except ValidationError:
            raise ImportProblem("Check " + ALIASES[k].split("|")[0] + ".") from None
    return dict(values, applied=date, expires_on=expiry)


def normalize(table, mapping, source, job, days, synthetic, file_number, file_digest):
    pos, indexes = detect(table, mapping)
    detected = [
        (ALIASES[k].split("|")[0], table[pos][i][:100]) for k, i in indexes.items()
    ]
    records = []
    errors = []
    counts = Counter()
    for n, row in enumerate(table[pos + 1 :], pos + 2):
        if not any(c.strip() for c in row):
            continue
        if len(records) + len(errors) >= 500:
            raise ImportProblem("Limit of 500 data rows per file.")
        try:
            if len(row) > len(table[pos]) and any(row[len(table[pos]) :]):
                raise ImportProblem("More values than headers.")
            values = {
                k: (
                    " ".join(row[indexes[k]].split())
                    if k in indexes and indexes[k] < len(row)
                    else ""
                )
                for k in ALIASES
            }
            d = row_data(values, source, job, days, synthetic)
            # Occurrence preserves separate, identical lines inside one export.
            sig = digest(
                source, job.pk, {k: v for k, v in d.items() if k != "expires_on"}
            )
            counts[sig] += 1
            d.update(
                import_key=digest(sig, counts[sig]),
                file_key=digest(source, job.pk, file_digest, n),
            )
            records.append((file_number, n, d))
        except ImportProblem as e:
            errors.append([file_number, n, str(e)])
    if not records and not errors:
        raise ImportProblem("No application rows after the header.")
    return records, errors, (file_number, pos + 1, detected)


def identifiers(a):
    if a.email:
        yield ("email", a.email.strip().lower())
    if a.phone:
        try:
            yield ("phone", normalize_phone(a.phone))
        except ValidationError:
            pass
    if a.external_id:
        yield ("external", a.source, a.external_id)


def classify(records, source, job):
    keys = set()
    seen = set()
    for a in Application.objects.only(
        "source", "phone", "email", "external_id", "import_key", "file_key"
    ).iterator():
        seen.update(identifiers(a))
        if a.import_key:
            keys.update([a.import_key, a.file_key])
    preview = []
    new = []
    for file, row, d in records:
        a = Application(job=job, source=source, **d)
        contact = set(identifiers(a))
        repeated = bool(keys.intersection((a.import_key, a.file_key)))
        status = (
            "Already imported"
            if repeated
            else ("Possible duplicate" if seen & contact else "New")
        )
        if not repeated:
            keys.update([a.import_key, a.file_key])
            seen.update(contact)
            new.append(a)
        preview.append((file, row, a, status))
    return preview, new
