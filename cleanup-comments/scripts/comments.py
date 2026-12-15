#!/usr/bin/env python3
"""List the Python comments a change added, and prove that a comment cleanup left the code alone.

  comments.py list  [--base REF] [--all] [path ...]
  comments.py check [--against DIR] [path ...]

Run inside the repository. `list` shows comments added since the merge base with REF (default: origin/HEAD), uncommitted
and untracked files included; --all shows every comment under the paths. `check` compares each changed file's syntax
tree, docstrings aside, with HEAD or with the copy under DIR.
"""
import argparse
import ast
import io
import os
import re
import subprocess
import sys
import tokenize

DIRECTIVE = re.compile(
    r"#\s*(!|noqa|type:|pragma|fmt:|ruff:|isort:|pylint:|mypy:|pyright:|nosec|-\*-|coding[:=]|copyright|license|spdx)"
    r"|#.*\b(TODO|FIXME)\b",
    re.IGNORECASE,
)


def git(*args):
    result = subprocess.run(["git", *args], check=False, capture_output=True, text=True, encoding="utf-8")
    if result.returncode:
        sys.exit(result.stderr.strip() or f"git {args[0]} failed")
    return result.stdout


def names(*args, paths):
    specs = [":(glob)**/*.py" if path == "." else path for path in paths] or ["*.py"]
    return {name for name in git(*args, "-z", "--", *specs).split("\0") if name.endswith(".py")}


def read(path):
    with tokenize.open(path) as file:
        return file.read()


def added_lines(base, path):
    lines = set()
    for start, count in re.findall(r"^@@ .*?\+(\d+)(?:,(\d+))? @@", git("diff", "-U0", base, "--", path), re.MULTILINE):
        lines.update(range(int(start), int(start) + int(count or 1)))
    return lines


def documented(tree):
    kinds = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
    return [node for node in ast.walk(tree) if isinstance(node, kinds) and ast.get_docstring(node, clean=False) is not None]


def without_docstrings(source):
    tree = ast.parse(source)
    for node in documented(tree):
        node.body = node.body[1:] or [ast.Pass()]
    return ast.dump(tree)


def list_comments(args):
    untracked = names("ls-files", "--others", "--exclude-standard", paths=args.paths)
    if args.all:
        base, files = None, untracked | names("ls-files", paths=args.paths)
    else:
        base = git("merge-base", args.base, "HEAD").strip()
        files = untracked | names("diff", "--name-only", "--diff-filter=d", base, paths=args.paths)
    comments = docstrings = 0
    for path in sorted(files):
        if not os.path.exists(path):
            continue
        source = read(path)
        lines = source.splitlines()
        everything = set(range(1, len(lines) + 1))
        added = everything if args.all or path in untracked else added_lines(base, path)
        found = {
            token.start[0]: token
            for token in tokenize.generate_tokens(io.StringIO(source).readline)
            if token.type == tokenize.COMMENT
        }
        whole = {number for number in found if lines[number - 1].lstrip().startswith("#")}
        for number in sorted(found.keys() & added):
            label = "trailing"
            if number in whole:
                first = last = number
                while first - 1 in whole:
                    first -= 1
                while last + 1 in whole:
                    last += 1
                label = "line" if set(range(first, last + 1)) <= added else "MIXED"
            if DIRECTIVE.match(found[number].string):
                label = "KEEP?"
            comments += 1
            print(f"{label:8} {path}:{number}: {lines[number - 1].strip()[:140]}")
        for node in documented(ast.parse(source)):
            text = node.body[0]
            if text.end_lineno > text.lineno and added & set(range(text.lineno, text.end_lineno + 1)):
                docstrings += 1
                print(f"{'DOC':8} {path}:{text.lineno}: {getattr(node, 'name', 'module')}, "
                      f"{text.end_lineno - text.lineno + 1} lines")
    print(f"{comments} comments, {docstrings} docstrings longer than one line")


def check(args):
    changed = names("diff", "--name-only", "--diff-filter=d", "HEAD", paths=args.paths)
    if args.against:
        changed |= names("ls-files", "--others", "--exclude-standard", paths=args.paths)
    new = names("diff", "--name-only", "--diff-filter=A", "HEAD", paths=args.paths)
    different = compared = 0
    for path in sorted(changed):
        if args.against:
            copy = os.path.join(args.against, path)
            old = read(copy) if os.path.exists(copy) else None
        else:
            old = None if path in new else git("show", f"HEAD:{path}")
        if old is None:
            print(f"NO OLD COPY  {path}")
            different += 1
            continue
        compared += 1
        if without_docstrings(old) != without_docstrings(read(path)):
            print(f"CODE CHANGED {path}")
            different += 1
    print(f"{compared} files compared, {different} to look at")
    return 1 if different else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    listing = commands.add_parser("list")
    listing.add_argument("--base", default="origin/HEAD")
    listing.add_argument("--all", action="store_true")
    checking = commands.add_parser("check")
    checking.add_argument("--against")
    for command in (listing, checking):
        command.add_argument("paths", nargs="*")
    args = parser.parse_args()
    args.paths = [os.path.relpath(path, git("rev-parse", "--show-toplevel").strip()) for path in args.paths]
    if getattr(args, "against", None):
        args.against = os.path.abspath(args.against)
    os.chdir(git("rev-parse", "--show-toplevel").strip())
    return check(args) if args.command == "check" else list_comments(args)


if __name__ == "__main__":
    sys.exit(main())
