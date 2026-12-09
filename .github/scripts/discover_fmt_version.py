#!/usr/bin/env python3
"""Find the newest stable FMT tag and decide whether docs need refreshing."""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

FMT_REPOSITORY_URL = "https://github.com/Bureau-du-Forestier-en-chef/FMT.git"
VERSION_MARKER = Path("docSiteContent/static/doxygen/FMT_VERSION")
STABLE_TAG_PATTERN = re.compile(
    r"^v(0|[1-9][0-9]*)\\.(0|[1-9][0-9]*)\\.(0|[1-9][0-9]*)$"
)
SHA_PATTERN = re.compile(r"^(?:[0-9a-f]{40}|[0-9a-f]{64})$")


def version_tuple(tag: str) -> tuple[int, int, int] | None:
    """Return numeric version components for an exact stable vX.Y.Z tag."""
    match = STABLE_TAG_PATTERN.fullmatch(tag)
    if match is None:
        return None
    return tuple(int(component) for component in match.groups())


def newest_stable_tag(ls_remote_output: str) -> tuple[str, str]:
    """Return (tag, commit SHA), handling annotated and lightweight tags."""
    tag_refs: dict[str, str] = {}
    peeled_refs: dict[str, str] = {}

    for line in ls_remote_output.splitlines():
        if not line.strip():
            continue
        try:
            sha, ref = line.split("\\t", maxsplit=1)
        except ValueError as error:
            raise ValueError(f"Unexpected git ls-remote output: {line!r}") from error

        if not SHA_PATTERN.fullmatch(sha) or not ref.startswith("refs/tags/"):
            continue

        tag_ref = ref.removeprefix("refs/tags/")
        peeled = tag_ref.endswith("^{}")
        tag = tag_ref[:-3] if peeled else tag_ref
        if version_tuple(tag) is None:
            continue

        target = peeled_refs if peeled else tag_refs
        target[tag] = sha

    candidates = {
        tag: peeled_refs.get(tag, tag_sha)
        for tag, tag_sha in tag_refs.items()
    }
    if not candidates:
        raise RuntimeError("No stable FMT tags matching vMAJOR.MINOR.PATCH were found.")

    tag = max(candidates, key=lambda candidate: version_tuple(candidate) or (-1, -1, -1))
    return tag, candidates[tag]


def read_version_marker(path: Path = VERSION_MARKER) -> tuple[str, str] | None:
    """Read the documented tag and commit SHA, or return None on first run."""
    if not path.exists():
        return None

    values: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        key, separator, value = line.partition("=")
        if not separator or key not in {"tag", "commit"} or key in values:
            raise ValueError(f"Invalid FMT version marker line: {line!r}")
        values[key] = value.strip()

    tag = values.get("tag", "")
    commit = values.get("commit", "")
    if version_tuple(tag) is None or not SHA_PATTERN.fullmatch(commit):
        raise ValueError(f"Invalid FMT version marker: {path}")
    return tag, commit


def should_refresh(
    latest_tag: str, latest_commit: str, documented: tuple[str, str] | None
) -> bool:
    """Refresh on first run, a newer version, or a moved tag at the same version."""
    if documented is None:
        return True

    documented_tag, documented_commit = documented
    latest_version = version_tuple(latest_tag)
    documented_version = version_tuple(documented_tag)
    if latest_version is None or documented_version is None:
        raise ValueError("Only stable vMAJOR.MINOR.PATCH tags may be compared.")

    return latest_version > documented_version or (
        latest_version == documented_version and latest_commit != documented_commit
    )


def main() -> None:
    result = subprocess.run(
        ["git", "ls-remote", "--tags", FMT_REPOSITORY_URL],
        check=True,
        capture_output=True,
        text=True,
        timeout=90,
    )
    latest_tag, latest_commit = newest_stable_tag(result.stdout)
    documented = read_version_marker()
    refresh = should_refresh(latest_tag, latest_commit, documented)

    print(f"Latest stable FMT tag: {latest_tag}")
    print(f"Resolved FMT commit: {latest_commit}")
    if documented is None:
        print("No version marker exists; performing the initial synchronization.")
    else:
        print(f"Currently documented: {documented[0]} ({documented[1]})")
    print("Documentation refresh required." if refresh else "Documentation is already up to date.")

    output_path = os.environ.get("GITHUB_OUTPUT")
    if not output_path:
        raise RuntimeError("GITHUB_OUTPUT is not set; run this script from GitHub Actions.")
    with Path(output_path).open("a", encoding="utf-8") as output:
        output.write(f"should_refresh={'true' if refresh else 'false'}\\n")
        output.write(f"fmt_tag={latest_tag}\\n")
        output.write(f"fmt_commit={latest_commit}\\n")


if __name__ == "__main__":
    main()
