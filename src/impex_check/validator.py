"""Validator for SAP Commerce Cloud Impex files (.impex).

Checks, per file:
- INSERT / UPDATE / REMOVE / INSERT_UPDATE header syntax
- missing trailing ``;`` on data lines
- wrong column count versus the current header
- duplicate INSERT_UPDATE keys (first column) within a header block
- use of undefined ``$macros``
- macros defined but never used (warning)
- data lines with no preceding header (error)

Empty lines are ignored. Lines starting with ``#`` are comments
(lines starting with ``#%`` are Impex directives and are also skipped).
"""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Issue:
    """One validation finding."""

    line: int
    severity: str  # "error" or "warning"
    code: str
    message: str

    def __str__(self) -> str:
        return f"{self.line}: {self.severity}: [{self.code}] {self.message}"


# Header keywords recognised by Impex.
_HEADER_RE = re.compile(
    r"^(INSERT_UPDATE|INSERT|UPDATE|REMOVE)\s+"
    r"[A-Za-z_][\w.]*"  # item type, e.g. Product, Category, Media
    r"(?:\s*;\s*.+)?$"
)
_MACRO_DEF_RE = re.compile(r"^\$([A-Za-z_][A-Za-z0-9_]*)\s*=(.*)$")
_MACRO_USE_RE = re.compile(r"\$([A-Za-z_][A-Za-z0-9_]*)")
# A macro definition line is "$name=value" (value may be empty).
# A header line starts with one of the keywords above.


def split_impex_fields(line: str) -> list[str]:
    """Split an Impex line on ``;`` respecting double-quoted values.

    A ``;`` inside ``"..."`` does not split a field. Doubled quotes
    (``""``) inside a quoted value are an escaped quote.
    """
    fields: list[str] = []
    current: list[str] = []
    in_quotes = False
    i = 0
    while i < len(line):
        ch = line[i]
        if ch == '"':
            if in_quotes and i + 1 < len(line) and line[i + 1] == '"':
                current.append('"')
                i += 2
                continue
            in_quotes = not in_quotes
            current.append(ch)
        elif ch == ";" and not in_quotes:
            fields.append("".join(current))
            current = []
        else:
            current.append(ch)
        i += 1
    fields.append("".join(current))
    return fields


def _field_count(line: str) -> int:
    """Number of fields on a ``;``-terminated Impex line.

    ``"a;b;c;"`` has 3 fields; the split leaves a trailing empty
    element after the final ``;``, which is not a field.
    """
    parts = split_impex_fields(line)
    if parts and parts[-1] == "":
        parts = parts[:-1]
    return len(parts)


def _data_fields(line: str) -> list[str]:
    """Fields of a data line.

    Data lines start with a leading ``;`` (``";p1;Shirt;"``), which
    is a separator, not a field. Strip that leading empty element
    as well as the trailing one left by the final ``;``.
    """
    parts = split_impex_fields(line)
    if parts and parts[-1] == "":
        parts = parts[:-1]
    if parts and parts[0] == "":
        parts = parts[1:]
    return parts


def validate_text(text: str) -> list[Issue]:
    """Validate Impex source text and return a list of issues."""
    issues: list[Issue] = []
    defined_macros: dict[str, int] = {}  # name -> definition line
    used_macros: dict[str, int] = {}  # name -> first use line
    header_columns: int | None = None
    header_mode: str | None = None
    seen_keys: set[str] = set()

    lines = text.splitlines()
    for lineno, raw_line in enumerate(lines, start=1):
        line = raw_line.strip()
        if not line:
            continue  # empty line
        if line.startswith("#"):
            continue  # comment or #% directive

        # --- Macro definition: $name=value -------------------------------
        macro_def = _MACRO_DEF_RE.match(line)
        if macro_def:
            name = macro_def.group(1)
            if name in defined_macros:
                issues.append(
                    Issue(
                        lineno,
                        "warning",
                        "macro-redefined",
                        f"Macro ${name} redefined "
                        f"(first defined on line {defined_macros[name]}).",
                    )
                )
            else:
                defined_macros[name] = lineno
            # A macro value may itself reference another macro.
            for used in _MACRO_USE_RE.findall(macro_def.group(2)):
                used_macros.setdefault(used, lineno)
            continue

        # --- Header line --------------------------------------------------
        first_word = line.split(None, 1)[0].rstrip(";")
        if first_word in ("INSERT", "UPDATE", "REMOVE", "INSERT_UPDATE"):
            if not _HEADER_RE.match(line):
                issues.append(
                    Issue(
                        lineno,
                        "error",
                        "bad-header",
                        f"Invalid header syntax: {line!r}. Expected e.g. "
                        "'INSERT_UPDATE Product;code[unique=true];name[lang=en]'.",
                    )
                )
                header_columns = None
                header_mode = None
                seen_keys = set()
                continue
            # Real Impex headers do NOT end with ';' (data lines do);
            # accept a trailing ';' too, but never require it.
            header_columns = _field_count(line)
            # First field is the item type; the rest are columns.
            header_columns -= 1
            header_mode = first_word
            seen_keys = set()
            for used in _MACRO_USE_RE.findall(line):
                used_macros.setdefault(used, lineno)
            if header_columns < 1:
                issues.append(
                    Issue(
                        lineno,
                        "error",
                        "bad-header",
                        "Header declares no columns.",
                    )
                )
            continue

        # --- Data line ----------------------------------------------------
        if header_columns is None:
            issues.append(
                Issue(
                    lineno,
                    "error",
                    "no-header",
                    "Data line found before any header.",
                )
            )
            continue

        if not line.endswith(";"):
            issues.append(
                Issue(
                    lineno,
                    "error",
                    "missing-semicolon",
                    "Data line must end with ';'.",
                )
            )
        count = len(_data_fields(line))
        if count != header_columns:
            issues.append(
                Issue(
                    lineno,
                    "error",
                    "column-count",
                    f"Expected {header_columns} columns for this header, "
                    f"found {count}.",
                )
            )
        fields = _data_fields(line)
        if header_mode == "INSERT_UPDATE" and fields:
            key = fields[0]
            if key in seen_keys:
                issues.append(
                    Issue(
                        lineno,
                        "error",
                        "duplicate-key",
                        f"Duplicate INSERT_UPDATE key {key!r} in this block.",
                    )
                )
            else:
                seen_keys.add(key)
        for used in _MACRO_USE_RE.findall(line):
            used_macros.setdefault(used, lineno)

    # --- Macro cross-checks (after the whole file) ------------------------
    for name, use_line in sorted(used_macros.items(), key=lambda kv: kv[1]):
        if name not in defined_macros:
            issues.append(
                Issue(
                    use_line,
                    "error",
                    "undefined-macro",
                    f"Macro ${name} is used but never defined.",
                )
            )
    for name, def_line in sorted(defined_macros.items(), key=lambda kv: kv[1]):
        if name not in used_macros:
            issues.append(
                Issue(
                    def_line,
                    "warning",
                    "unused-macro",
                    f"Macro ${name} is defined but never used.",
                )
            )

    # Keep output in file order (line, then severity: errors first).
    issues.sort(key=lambda i: (i.line, 0 if i.severity == "error" else 1))
    return issues


def validate_file(path: str) -> list[Issue]:
    """Validate an Impex file on disk."""
    with open(path, encoding="utf-8") as fh:
        return validate_text(fh.read())


def has_errors(issues: list[Issue]) -> bool:
    """Return True if any issue is an error (warnings alone pass)."""
    return any(issue.severity == "error" for issue in issues)
