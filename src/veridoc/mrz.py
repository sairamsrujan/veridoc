"""ICAO Doc 9303 machine-readable zone (MRZ) arithmetic for TD3 (passport) documents.

Pure functions, no I/O. Used by:
- D6 (deterministic checks): validate check digits and compare MRZ with printed fields;
- the "careful attacker" in the edit pipeline: rewrite a field and recompute every check digit.

Only the three checksum-protected fields are ever compared with printed fields
(document number, date of birth, date of expiry), as in v1 ADR-18.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

WEIGHTS = (7, 3, 1)
TD3_LEN = 44
ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ<"


def char_value(c: str) -> int:
    """ICAO 9303 character value: digits 0-9, A-Z = 10-35, filler '<' = 0."""
    if c.isdigit():
        return int(c)
    if "A" <= c <= "Z":
        return ord(c) - ord("A") + 10
    if c == "<":
        return 0
    raise ValueError(f"character {c!r} is not allowed in an MRZ")


def check_digit(data: str) -> str:
    """Compute the ICAO 9303 check digit (weights 7, 3, 1 repeating, modulo 10)."""
    total = sum(char_value(c) * WEIGHTS[i % 3] for i, c in enumerate(data))
    return str(total % 10)


@dataclass(frozen=True)
class TD3:
    """Fields of a TD3 MRZ, line 2 (line 1 carries type, issuing state and name)."""

    document_number: str  # 9 chars, '<'-padded
    nationality: str  # 3 chars
    birth_date: str  # YYMMDD
    sex: str  # 'M', 'F' or '<'
    expiry_date: str  # YYMMDD
    optional_data: str  # 14 chars, '<'-padded

    def line2(self) -> str:
        """Compose line 2 with all five check digits recomputed."""
        doc = _pad(self.document_number, 9)
        opt = _pad(self.optional_data, 14)
        _require_len(self.nationality, 3, "nationality")
        _require_len(self.birth_date, 6, "birth_date")
        _require_len(self.expiry_date, 6, "expiry_date")
        _require_len(self.sex, 1, "sex")
        c_doc = check_digit(doc)
        c_dob = check_digit(self.birth_date)
        c_exp = check_digit(self.expiry_date)
        # Optional-data check digit: a filler is allowed when the field is empty.
        c_opt = "<" if opt == "<" * 14 else check_digit(opt)
        composite = doc + c_doc + self.birth_date + c_dob + self.expiry_date + c_exp + opt + c_opt
        c_all = check_digit(composite)
        line = (
            doc + c_doc + self.nationality + self.birth_date + c_dob + self.sex
            + self.expiry_date + c_exp + opt + c_opt + c_all
        )
        assert len(line) == TD3_LEN
        return line


@dataclass(frozen=True)
class CheckResult:
    """Outcome of validating TD3 line 2. `None` means "could not be checked", never "passed"."""

    document_number: bool | None
    birth_date: bool | None
    expiry_date: bool | None
    optional_data: bool | None
    composite: bool | None

    @property
    def all_valid(self) -> bool | None:
        values = [self.document_number, self.birth_date, self.expiry_date, self.composite]
        if any(v is None for v in values):
            return None
        return all(values) and self.optional_data is not False


def parse_td3_line2(line: str) -> TD3:
    line = line.strip()
    _require_len(line, TD3_LEN, "TD3 line 2")
    return TD3(
        document_number=line[0:9],
        nationality=line[10:13],
        birth_date=line[13:19],
        sex=line[20],
        expiry_date=line[21:27],
        optional_data=line[28:42],
    )


def validate_td3_line2(line: str) -> CheckResult:
    """Validate the five check digits of TD3 line 2.

    Returns `None` for every field when the line has the wrong length or contains
    characters outside the MRZ alphabet (for example an OCR error), so a caller can
    tell "failed" from "not checkable".
    """
    line = line.strip()
    if len(line) != TD3_LEN or any(c not in ALPHABET for c in line):
        return CheckResult(None, None, None, None, None)
    doc, c_doc = line[0:9], line[9]
    dob, c_dob = line[13:19], line[19]
    exp, c_exp = line[21:27], line[27]
    opt, c_opt = line[28:42], line[42]
    c_all = line[43]
    opt_ok = (c_opt in "<0" and opt == "<" * 14) or c_opt == check_digit(opt)
    composite = doc + c_doc + dob + c_dob + exp + c_exp + opt + c_opt
    return CheckResult(
        document_number=c_doc == check_digit(doc),
        birth_date=c_dob == check_digit(dob),
        expiry_date=c_exp == check_digit(exp),
        optional_data=opt_ok,
        composite=c_all == check_digit(composite),
    )


def replace_fields(line: str, **changes: str) -> str:
    """Return line 2 with some fields replaced and *all* check digits recomputed.

    This is exactly what a careful forger does after editing a printed field.
    """
    old = parse_td3_line2(line)
    fields = {**old.__dict__, **changes}
    new = TD3(**fields).line2()
    # An empty optional-data field may carry '0' or '<' as its check digit (both value 0).
    # Keep the issuer's own choice, or the "careful" forger changes a character for nothing.
    if new[42] in "0<" and line[42] in "0<" and new[28:42] == line[28:42]:
        new = new[:42] + line[42] + new[43:]
    return new


_MONTHS = {m: i for i, m in enumerate(
    ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"), 1)}
_MONTHS["OKT"] = 10  # Greek passports in MIDV-2020 print "Okt"


def date_to_yymmdd(printed: str) -> str:
    """Convert a printed date ('14.08.1994', '28.09.1974.', '02 Jan 87') to 'YYMMDD'."""
    parts = _split_date(printed)
    if len(parts) != 3:
        raise ValueError(f"cannot parse date {printed!r}")
    day, month, year = parts
    month_num = _MONTHS.get(month.upper()[:3]) if not month.isdigit() else int(month)
    if month_num is None or not (day.isdigit() and year.isdigit()):
        raise ValueError(f"cannot parse date {printed!r}")
    return f"{int(year) % 100:02d}{month_num:02d}{int(day):02d}"


def _split_date(s: str) -> list[str]:
    for sep in (".", "-", "/", " "):
        s = s.replace(sep, " ")
    return [p for p in s.split() if p]


def _pad(value: str, n: int) -> str:
    value = value.replace(" ", "<")
    if len(value) > n:
        raise ValueError(f"{value!r} is longer than {n} characters")
    return value + "<" * (n - len(value))


def _require_len(value: str, n: int, name: str) -> None:
    if len(value) != n:
        raise ValueError(f"{name} must be {n} characters, got {len(value)}: {value!r}")


def repair_filler(line: str, length: int = 44) -> str:
    """Fix the commonest reader error on fixed-length MRZ lines: one '<' too many or too few.

    The length is fixed by ICAO 9303, so the longest run of '<' is grown or shrunk to fit.
    This never invents a letter or digit; if anything else was misread, the check digits
    still fail and validate_td3_line2 says so.
    """
    diff = length - len(line)
    if diff == 0 or "<" not in line:
        return line
    runs = [(m.start(), m.end()) for m in re.finditer(r"<+", line)]
    start, end = max(runs, key=lambda r: r[1] - r[0])
    if diff < 0 and end - start <= -diff:
        return line
    new_run = "<" * (end - start + diff)
    return line[:start] + new_run + line[end:]
