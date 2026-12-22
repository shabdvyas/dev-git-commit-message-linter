"""Lint git commit messages against Conventional Commits style rules.

Checks the type/scope prefix, subject length and punctuation, imperative
mood hints, the blank line before the body, body line width, and footer
trailers such as BREAKING CHANGE and issue references. Each message gets
a 0-100 score plus actionable warnings and errors.
"""

import re
from dataclasses import dataclass, field

ALLOWED_TYPES = {"feat", "fix", "docs", "style", "refactor", "perf",
                 "test", "build", "ci", "chore", "revert"}
HEADER_RE = re.compile(
    r"^(?P<type>[a-z]+)(?:\((?P<scope>[a-z0-9/_-]+)\))?(?P<bang>!)?: (?P<subject>.+)$")
# Common past-tense / gerund openers that break imperative mood.
NON_IMPERATIVE = {"added", "adds", "adding", "fixed", "fixes", "fixing",
                  "changed", "changes", "updated", "updates", "removed",
                  "removes", "created", "improved", "implemented"}
MAX_SUBJECT = 72
MAX_BODY_LINE = 100


@dataclass
class LintResult:
    message: str
    errors: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    parsed: dict = field(default_factory=dict)

    @property
    def score(self):
        return max(0, 100 - 25 * len(self.errors) - 8 * len(self.warnings))

    @property
    def ok(self):
        return not self.errors

    def describe(self):
        first = self.message.splitlines()[0] if self.message else "(empty)"
        lines = [f"[{self.score:3d}/100] {first}"]
        lines.extend(f"    ERROR: {e}" for e in self.errors)
        lines.extend(f"    warn:  {w}" for w in self.warnings)
        if self.ok and not self.warnings:
            lines.append("    clean - follows every rule")
        return "\n".join(lines)


def lint_commit(message):
    """Return a LintResult for one full commit message string."""
    result = LintResult(message=message)
    lines = message.strip("\n").splitlines()
    if not lines or not lines[0].strip():
        result.errors.append("commit message is empty")
        return result

    header = lines[0].rstrip()
    match = HEADER_RE.match(header)
    if not match:
        result.errors.append(
            "header must look like 'type(scope): subject' "
            "(e.g. 'feat(auth): add login form')")
        subject = header
    else:
        result.parsed = {k: v for k, v in match.groupdict().items() if v}
        if match.group("type") not in ALLOWED_TYPES:
            result.errors.append(
                f"unknown type '{match.group('type')}'; "
                f"use one of {sorted(ALLOWED_TYPES)}")
        subject = match.group("subject")

    if len(header) > MAX_SUBJECT:
        result.warnings.append(
            f"header is {len(header)} chars; keep it under {MAX_SUBJECT}")
    if subject.endswith("."):
        result.warnings.append("subject should not end with a period")
    if subject[:1].isupper():
        result.warnings.append("subject should start lowercase after the colon")
    first_word = re.split(r"\s+", subject.strip().lower())[0] if subject.strip() else ""
    if first_word in NON_IMPERATIVE:
        result.warnings.append(
            f"'{first_word}' is not imperative mood; "
            "write it as a command, e.g. 'add' not 'added'")
    if len(subject.split()) < 3:
        result.warnings.append("subject is very short; say what changed and where")

    body = lines[1:]
    if body and body[0].strip():
        result.errors.append("leave a blank line between header and body")
    for number, line in enumerate(body, start=2):
        if len(line) > MAX_BODY_LINE and not line.startswith(("http", "BREAKING")):
            result.warnings.append(
                f"body line {number} is {len(line)} chars; wrap near {MAX_BODY_LINE}")

    breaking = bool(result.parsed.get("bang")) or "BREAKING CHANGE:" in message
    if breaking:
        result.parsed["breaking"] = True
        if "BREAKING CHANGE:" not in message:
            result.warnings.append(
                "'!' marks a breaking change; explain it in a "
                "'BREAKING CHANGE:' footer")
    if re.search(r"#\d+", message):
        result.parsed["issues"] = re.findall(r"#(\d+)", message)
    return result


def lint_many(messages):
    """Lint a batch and return (results, average_score)."""
    results = [lint_commit(m) for m in messages]
    average = sum(r.score for r in results) / len(results) if results else 0
    return results, average


SAMPLES = [
    "feat(auth): add Google sign-in button\n\n"
    "Lets users log in with their school account.\n\nCloses #42",
    "Fixed the bug.",
    "feat(api)!: drop v1 endpoints",
    "update stuff",
    "docs(readme): Added setup steps and screenshots for the new dashboard page layout.",
    "fix(cart): prevent duplicate items on double click\n"
    "This body starts without a blank line above it.",
    "perf(images): lazy-load gallery thumbnails\n\n"
    "Cuts first paint on slow connections.\n\nBREAKING CHANGE: none",
]


def demo():
    results, average = lint_many(SAMPLES)
    for result in results:
        print(result.describe())
        if result.parsed:
            print(f"    parsed: {result.parsed}")
    clean = sum(1 for r in results if r.ok and not r.warnings)
    print(f"\n{clean}/{len(results)} messages fully clean, "
          f"average score {average:.0f}/100")


if __name__ == "__main__":
    demo()
