#!/usr/bin/env python3
"""Lint an API contract written from assets/template.html.

usage: check.py <contract.html>
Exits 1 when a required section or contents row is missing, section 3 and the endpoint blocks do not match, an
endpoint block lacks a required part, a ⟦template placeholder⟧ is left, or something looks like a secret. Prints
warnings otherwise.
"""
import html
import re
import sys

SECTIONS = {
    1: "Conventions", 2: "Shared data shapes", 3: "Endpoint summary", 5: "Existing endpoints",
    6: "Background", 7: "End-to-end flows", 8: "Edge cases", 9: "mismatches", 10: "Unresolved questions",
    11: "Summary",
}  # section 4's title is the feature's own; only its number is required
ENDPOINT_PARTS = {  # the bold-led paragraphs every section-4 endpoint block needs
    "Purpose:": r"<b>Purpose:</b>", "Request": r"<b>Request\b", "Response": r"<b>Response\b",
    "Errors": r"<b>Errors</b>", "Backend processing:": r"<b>Backend processing:</b>",
    "Frontend:": r"<b>Frontend:</b>", "Sources:": r"\bSources:",
}
CAPTURE_STATES = ("captured", "rolled back", "from code")
PLACEHOLDER = re.compile(r"⟦[^⟧]*⟧?")
SECRETS = (
    (re.compile(r"eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"), "JWT-looking string"),
    (re.compile(r"(?i)\b(?:bearer|jwt|token)\s+[A-Za-z0-9._-]{24,}"), "token after an auth scheme"),
    (re.compile(r"(?i)\"?(?:secret|password|passwd|api[_-]?key|client_secret)\"?\s*[:=]\s*\"(?!…)[^\"\s]{6,}\""),
     "secret / password / api key value"),
)


def text_of(fragment):
    return html.unescape(re.sub(r"<[^>]+>", "", fragment))


def strip_comments(raw):
    """Drop HTML comments as build.py does, keeping their newlines so line numbers stay right."""
    return re.sub(r"<!--.*?-->", lambda m: "\n" * m.group(0).count("\n"), raw, flags=re.S)


def section(doc, number):
    """HTML from <h3 id="sN"> up to the next <h3> or <h2>, or '' when the heading is missing."""
    start = re.search(rf'<h3\b[^>]*\bid="s{number}"', doc)
    if not start:
        return ""
    end = re.search(r"<h[23]\b", doc[start.end():])
    return doc[start.start():start.end() + end.start() if end else len(doc)]


def main(path):
    raw = open(path, encoding="utf-8").read()
    doc = strip_comments(raw)
    errors, warnings = [], []

    headings = {int(m.group(1)): text_of(m.group(2))
                for m in re.finditer(r'<h3\b[^>]*\bid="s(\d+)"[^>]*>(.*?)</h3>', doc, re.S)}
    if 4 not in headings:
        errors.append("missing section '<h3 id=\"s4\">4. …' (feature endpoints)")
    for number, word in SECTIONS.items():
        if number not in headings or word.lower() not in headings[number].lower():
            errors.append(f"missing section '<h3 id=\"s{number}\">{number}. …{word}…'")
    contents = set(re.findall(r'data-for="([^"]+)"', doc))
    ids = set(re.findall(r'<h[23]\b[^>]*\bid="([^"]+)"', doc))
    for number in headings:
        if f"s{number}" not in contents:
            errors.append(f"section {number} has no contents row (data-for=\"s{number}\")")
    for target in sorted(contents - ids):
        errors.append(f"contents row data-for=\"{target}\" has no heading with that id")

    blocks = [(m.group(1), m.start()) for m in re.finditer(r'<h4\b[^>]*\bid="(e[45]-\d+)"', doc)]
    block_ids = {ref for ref, _ in blocks}
    listed = set(re.findall(r'href="#(e[45]-\d+)"', section(doc, 3)))
    for ref in sorted(listed - block_ids):
        errors.append(f"section 3 links #{ref} but there is no <h4 id=\"{ref}\"> endpoint block")
    for ref in sorted(block_ids - listed):
        errors.append(f"endpoint block {ref} has no row in section 3")
    s4 = section(doc, 4)
    if s4 and not re.search(r'<h4\b[^>]*\bid="e4-\d+"', s4):
        errors.append("section 4 has no endpoint block (<h4 id=\"e4-1\">4.1 …)")
    for m in re.finditer(r"<h4\b([^>]*)>\s*([45]\.\d+)\b", doc):
        if not re.search(r'\bid="e[45]-\d+"', m.group(1)):
            errors.append(f"endpoint heading {m.group(2)} has no id=\"e{m.group(2).replace('.', '-')}\"")

    ends = [start for _, start in blocks[1:]] + [len(doc)]
    for (ref, start), end in zip(blocks, ends):
        if not ref.startswith("e4-"):
            continue
        body = doc[start:end]
        cut = re.search(r"<h[23]\b", body)
        body = body[:cut.start()] if cut else body
        missing = [name for name, pattern in ENDPOINT_PARTS.items() if not re.search(pattern, body)]
        if missing:
            errors.append(f"endpoint {ref} is missing: {', '.join(missing)}")
        state = re.search(r"<b>Response\b[^<]*</b>\s*\(([^)]*)\)", body)
        if not state or not any(word in state.group(1) for word in CAPTURE_STATES):
            warnings.append(f"endpoint {ref}: say after 'Response' whether it was captured, rolled back or "
                            "read from code")

    for line_no, line in enumerate(doc.splitlines(), 1):
        for match in PLACEHOLDER.finditer(line):
            errors.append(f"line {line_no}: placeholder left: {match.group(0)}")
        for pattern, label in SECRETS:
            if pattern.search(html.unescape(line)) or pattern.search(text_of(line)):
                errors.append(f"line {line_no}: looks like a {label}; redact it")

    if not re.search(r"<b>Verification:</b>", section(doc, 11)):
        errors.append("section 11 has no <b>Verification:</b> paragraph")
    s9 = section(doc, 9)
    if not re.search(r"<td>(?:<b>)?M\d+", s9) and "none found" not in text_of(s9).lower():
        warnings.append("no mismatches (M1…) listed in section 9; write 'None found' if that is true")

    for message in warnings:
        print(f"warning: {message}")
    for message in errors:
        print(f"error: {message}")
    print(f"{path}: {len(errors)} error(s), {len(warnings)} warning(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1]))
