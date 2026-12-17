#!/usr/bin/env python3
"""Format or check reference citations against a named style.

Styles (rules in references/styles.md):
  nlm_short  default, matches EndNote style nlm_short.ens:
             Authors. Title. Journal, Year, Vol(Issue): Pages.
  vancouver  Authors. Title. Journal. Year;Vol(Issue):Pages.
  ama        Authors. Title. Journal. Year;Vol(Issue):Pages. doi:...

Usage:
  python3 scripts/format_citation.py --style nlm_short --input records.json --output refs.json
  python3 scripts/format_citation.py --style ama --check "Smith AB, Jones CD. Title. J Med. 2024;10(2):1-9."
  python3 scripts/format_citation.py --self-test

Exit codes: 0 ok, 1 violations found (--check), 2 bad input.
"""

from __future__ import annotations

import argparse
import json
import re
import sys

STYLE_ALIASES = {
    "nlm": "nlm_short",
    "nlm_short": "nlm_short",
    "vancouver": "vancouver",
    "ama": "ama",
    "gbt7714": "gbt7714",
    "gb": "gbt7714",
}

AUTHOR_LIMITS = {"nlm_short": 3, "vancouver": 6, "ama": 6, "gbt7714": 3}
TRUNCATION_KEEP = {"nlm_short": 3, "vancouver": 6, "ama": 3, "gbt7714": 3}

CJK_RE = re.compile(r"[\u3400-\u9fff]")


def resolve_style(style: str) -> str:
    key = (style or "").strip().lower()
    if key not in STYLE_ALIASES:
        raise ValueError("unknown style %r (choose from %s)" % (style, ", ".join(sorted(set(STYLE_ALIASES.values())))))
    return STYLE_ALIASES[key]


def _text(value) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _clean_title(title: str) -> str:
    title = title.strip().rstrip(".")
    if title and title[0].islower():
        title = title[0].upper() + title[1:]
    return title


def _authors_list(raw) -> list[str]:
    if not raw:
        return []
    if isinstance(raw, str):
        raw = [part for part in re.split(r"\s*;\s*|\s+and\s+", raw)]
    return [str(a).strip() for a in raw if str(a).strip()]


def format_authors(authors: list[str], style: str) -> str:
    if not authors:
        return ""
    limit = AUTHOR_LIMITS[style]
    keep = TRUNCATION_KEEP[style]
    if len(authors) <= limit:
        return ", ".join(authors)
    chosen = authors[:keep]
    if style == "gbt7714":
        suffix = "等" if any(CJK_RE.search(a) for a in chosen) else "et al."
    else:
        suffix = "et al."
    return ", ".join(chosen) + ", " + suffix


def format_citation(record: dict, style: str) -> dict:
    style = resolve_style(style)
    result = {"index": record.get("index")}
    if "work_id" in record:
        result["work_id"] = record["work_id"]
    missing = []

    title = _clean_title(_text(record.get("title")))
    year = _text(record.get("year"))
    journal = _text(record.get("journal"))
    volume = _text(record.get("volume"))
    issue = _text(record.get("issue"))
    pages = _text(record.get("pages"))
    doi = _text(record.get("doi"))
    authors = _authors_list(record.get("authors"))

    for name, value in (("title", title), ("year", year)):
        if not value:
            missing.append(name)
    for name, value in (("authors", authors), ("journal", journal), ("volume", volume),
                        ("issue", issue), ("pages", pages)):
        if not value:
            missing.append(name)

    if "title" in missing or "year" in missing:
        result.update({"reference_string": None, "missing": missing,
                       "error": "title and year are required"})
        return result

    author_part = format_authors(authors, style)
    if author_part:
        author_part = author_part + " " if author_part.endswith(".") else author_part + ". "

    vol_issue = ""
    if volume:
        vol_issue = volume
        if issue:
            vol_issue += "(%s)" % issue
    elif issue:
        vol_issue = "(%s)" % issue

    if style in ("nlm_short", "gbt7714"):
        tag = "[J]" if style == "gbt7714" else ""
        text = author_part + title + tag + ". "
        if journal:
            text += journal + ", "
        text += year
        if vol_issue:
            text += ", " + vol_issue
        if pages:
            text += ": " + pages
        text += "."
    else:  # vancouver, ama
        text = author_part + title + ". "
        if journal:
            text += journal + ". "
        text += year
        if vol_issue:
            text += ";" + vol_issue
        if pages:
            text += ":" + pages
        text += "."
        if style == "ama" and doi:
            text += " doi:" + doi

    if result.get("index") is not None:
        text = "%s. %s" % (result["index"], text)

    result.update({"reference_string": text, "missing": missing})
    return result


def format_records(records, style: str) -> list[dict]:
    if isinstance(records, dict):
        records = [records]
    if not isinstance(records, list):
        raise ValueError("input must be a JSON array of records")
    return [format_citation(rec, style) for rec in records]


def check_citation(text: str, style: str) -> list[str]:
    style = resolve_style(style)
    text = (text or "").strip()
    if not text:
        return ["empty citation"]
    body = re.sub(r"^\s*\d+\.\s+", "", text)
    violations: list[str] = []

    has_id = re.search(r"https?://|\b10\.\d{4,9}/|doi\s*:", body, re.I)
    if style != "ama" and has_id:
        violations.append("style %s omits DOI/URL identifiers" % style)

    tags = re.findall(r"\[[A-Z]{1,3}(?:/[A-Z]{1,3})?\]", body)
    if style == "gbt7714":
        if "[J]" not in tags:
            violations.append("gb/t 7714 requires the document type tag [J] after the title")
    elif tags:
        violations.append("unexpected document type tag %s" % tags[0])

    year = r"(?:19|20)\d{2}"
    if style in ("nlm_short", "gbt7714"):
        if re.search(year + r"\s*;\s*\d", body):
            violations.append("year must be followed by a comma before volume")
        if re.search(r"\)\s*:\s*\d", body) and not re.search(r"\)\s*:\s+\d", body):
            violations.append("pages must be separated by ': ' (colon + space)")
    else:
        if re.search(year + r"\s*,\s*\d", body):
            violations.append("year must be followed by a semicolon before volume")
        if re.search(r"\)\s*:\s+\d", body):
            violations.append("pages must be separated by ':' without a space")

    if style == "ama" and "doi:" in body.lower() and not re.search(r"\.\s+doi:\S+$", body, re.I):
        violations.append("AMA DOI must close the citation as '. doi:...'")

    if not body.rstrip().endswith(".") and not (style == "ama" and re.search(r"doi:\S+$", body, re.I)):
        violations.append("citation must end with a period")

    author_seg = re.split(r"\.\s", body, maxsplit=1)[0]
    names = [n for n in re.split(r"[,，]\s*", author_seg) if n.strip()]
    truncated = bool(re.search(r"(?:^|,)\s*(?:et al\.?|等)\s*$", author_seg))
    if truncated:
        kept = [n for n in names if not re.fullmatch(r"\s*(?:et al\.?|等)\s*", n)]
        if style == "ama" and len(kept) > 3:
            violations.append("AMA lists at most the first 3 authors before et al.")
        if style == "gbt7714":
            cjk = any(CJK_RE.search(n) for n in kept)
            if cjk and not author_seg.rstrip().endswith("等"):
                violations.append("Chinese author lists end with ', 等' in GB/T 7714")
            if not cjk and "等" in author_seg:
                violations.append("Western author lists end with ', et al.' in GB/T 7714")
    else:
        limit = AUTHOR_LIMITS[style]
        if len(names) > limit:
            violations.append(
                "style %s lists at most %d authors before truncation (found %d)" % (style, limit, len(names))
            )

    return violations


def self_test() -> int:
    checks = []

    def expect(name, cond):
        checks.append((name, bool(cond)))

    base = {
        "authors": ["Li J", "Zhou QH", "Chen J", "Wang X"],
        "title": "Construction and screening of a cDNA library",
        "journal": "Zhongguo Fei Ai Za Zhi",
        "year": "2007",
        "volume": "10",
        "issue": "3",
        "pages": "163-167",
    }

    nlm = format_citation(dict(base), "nlm_short")["reference_string"]
    expect("nlm_short truncates to 3 authors with et al.",
           nlm == "Li J, Zhou QH, Chen J, et al. Construction and screening of a cDNA library. "
                  "Zhongguo Fei Ai Za Zhi, 2007, 10(3): 163-167.")
    check_nlm = format_citation(dict(base), "nlm_short")
    expect("nlm_short error field is None", "error" not in check_nlm)
    three = dict(base, authors=["Li J", "Zhou QH", "Chen J"])
    expect("nlm_short keeps 3 authors without et al.",
           "et al." not in format_citation(three, "nlm_short")["reference_string"])

    seven = dict(base, authors=["A A", "B B", "C C", "D D", "E E", "F F", "G G"])
    van = format_citation(seven, "vancouver")["reference_string"]
    expect("vancouver keeps 6 then et al.",
           van.startswith("A A, B B, C C, D D, E E, F F, et al. ")
           and "Zhongguo Fei Ai Za Zhi. 2007;10(3):163-167." in van)
    ama = format_citation(dict(seven, doi="10.3779/j.issn.1009-3419.2007.03.001"), "ama")["reference_string"]
    expect("ama lists first 3 then et al. and appends doi",
           ama.startswith("A A, B B, C C, et al. ")
           and ama.endswith(" doi:10.3779/j.issn.1009-3419.2007.03.001"))
    expect("ama leaves doi out of nlm_short",
           "doi:" not in format_citation(dict(base, doi="10.1/x"), "nlm_short")["reference_string"])

    zh = dict(base, authors=["李娟", "周清华", "陈军", "王五"], title="人大细胞肺癌高转移细胞系的建立",
              journal="中国肺癌杂志")
    gb = format_citation(zh, "gbt7714")["reference_string"]
    expect("gbt7714 uses 等 for Chinese authors and [J]",
           gb == "李娟, 周清华, 陈军, 等. 人大细胞肺癌高转移细胞系的建立[J]. 中国肺癌杂志, 2007, 10(3): 163-167.")
    gb_en = format_citation(base, "gbt7714")["reference_string"]
    expect("gbt7714 uses et al. for Western authors",
           gb_en.startswith("Li J, Zhou QH, Chen J, et al. ") and "[J]." in gb_en)

    no_year = format_citation({k: v for k, v in base.items() if k != "year"}, "nlm_short")
    expect("missing year refuses formatting", no_year["reference_string"] is None and "error" in no_year)
    no_title = format_citation({k: v for k, v in base.items() if k != "title"}, "nlm_short")
    expect("missing title refuses formatting", no_title["reference_string"] is None and "error" in no_title)
    sparse = format_citation({"title": "T", "year": "2024"}, "nlm_short")
    expect("missing optional fields are omitted and reported",
           sparse["reference_string"] == "T. 2024." and set(sparse["missing"]) >= {"authors", "journal", "pages"})
    indexed = format_citation(dict(base, index=2), "nlm_short")["reference_string"]
    expect("index prefixes the citation", indexed.startswith("2. Li J, "))

    expect("check accepts a valid nlm_short citation", check_citation(nlm, "nlm_short") == [])
    expect("check rejects DOI in nlm_short", check_citation(nlm[:-1] + ". doi:10.1/x", "nlm_short") != [])
    expect("check rejects [J] in nlm_short", check_citation(nlm.replace("library.", "library[J]."), "nlm_short") != [])
    expect("check rejects a semicolon year in nlm_short",
           check_citation(nlm.replace("2007, 10", "2007; 10"), "nlm_short") != [])
    expect("check rejects ': ' pages in vancouver",
           check_citation(van.replace(":163-167", ": 163-167"), "vancouver") != [])
    expect("check rejects a comma year in vancouver",
           check_citation(van.replace("2007;", "2007,"), "vancouver") != [])
    expect("check requires [J] in gbt7714", check_citation(gb.replace("[J]", ""), "gbt7714") != [])
    expect("check accepts a valid gbt7714 citation", check_citation(gb, "gbt7714") == [])
    expect("check rejects untruncated 4-author nlm_short",
           check_citation("Li J, Zhou QH, Chen J, Wang X. T. J, 2007, 10(3): 163-167.", "nlm_short") != [])
    expect("check rejects AMA with 4 names before et al.",
           check_citation("A A, B B, C C, D D, et al. T. J. 2007;10(3):1-2.", "ama") != [])
    expect("check accepts a valid ama citation",
           check_citation(ama, "ama") == [])

    failed = [name for name, ok in checks if not ok]
    for name, ok in checks:
        print(("PASS " if ok else "FAIL ") + name)
    print(json.dumps({"ok": not failed, "checks": len(checks), "failed": failed}, ensure_ascii=False))
    return 0 if not failed else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Format or check citations against a named style.")
    parser.add_argument("--style", default="nlm_short", help="nlm_short (default), vancouver, ama, or gbt7714")
    parser.add_argument("--input", help="JSON file with one record or an array of records")
    parser.add_argument("--output", help="write formatted records to this JSON file (default: stdout)")
    parser.add_argument("--check", help="check one citation string against the style")
    parser.add_argument("--self-test", action="store_true", help="run the built-in checks")
    args = parser.parse_args()

    try:
        style = resolve_style(args.style)
    except ValueError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2

    if args.self_test:
        return self_test()

    if args.check is not None:
        violations = check_citation(args.check, style)
        print(json.dumps({"ok": not violations, "style": style, "violations": violations}, ensure_ascii=False))
        return 0 if not violations else 1

    if not args.input:
        print(json.dumps({"ok": False, "error": "--input is required unless --check or --self-test is used"},
                         ensure_ascii=False), file=sys.stderr)
        return 2
    try:
        with open(args.input, encoding="utf-8") as handle:
            records = json.load(handle)
        formatted = format_records(records, style)
    except (OSError, ValueError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2

    payload = json.dumps(formatted, ensure_ascii=False, indent=2)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as handle:
            handle.write(payload + "\n")
    else:
        print(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
