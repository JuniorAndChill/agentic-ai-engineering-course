#!/usr/bin/env python3
"""Publish the course wiki/ pages to the wiki of a GitHub or GitLab remote.

Both hosts keep a project wiki in a sibling Git repository (<repo>.wiki.git),
but they differ in a few conventions. This script renders wiki/*.md for the
host behind a Git remote and pushes the result:

* Repository links are written against the canonical GitHub URL in wiki/.
  They are rewritten to the remote's own web URL, and on GitLab blob/tree
  links gain the "/-/" segment GitLab routes require.
* GitLab serves the front page from the slug "home" and the sidebar from
  "_sidebar", so Home.md and _Sidebar.md are renamed. GitLab has no footer
  page, so _Footer.md is appended to every page instead.

Usage:
    python3 scripts/publish_wiki.py                      # publish via 'origin'
    python3 scripts/publish_wiki.py --remote gitlab      # another remote name
    python3 scripts/publish_wiki.py --out /tmp/preview   # render only, no push
    python3 scripts/publish_wiki.py --host gitlab ...    # self-hosted GitLab
"""
from __future__ import annotations

import argparse
import re
import os
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WIKI_SRC = ROOT / "wiki"
CANONICAL = "https://github.com/JuniorAndChill/agentic-ai-engineering-course"


def run(*args: str, cwd: Path | None = None, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(args, cwd=cwd, check=check, text=True, capture_output=True)


def parse_remote(url: str) -> tuple[str, str]:
    """Return (host, project path) for https, ssh:// and scp-style Git URLs."""
    url = url.strip()
    m = re.match(r"^(?:https?|ssh|git)://(?:[^@/]+@)?([^/:]+)(?::\d+)?/(.+?)(?:\.git)?/?$", url)
    if not m:
        m = re.match(r"^(?:[^@]+@)?([^:/]+):(.+?)(?:\.git)?/?$", url)
    if not m:
        sys.exit(f"[FAIL] Cannot parse Git remote URL: {url}")
    return m.group(1), m.group(2)


def wiki_remote_url(url: str) -> str:
    """Same transport and credentials as the code remote, pointed at .wiki.git."""
    url = url.strip().rstrip("/")
    if url.endswith(".git"):
        url = url[: -len(".git")]
    return url + ".wiki.git"


def detect_host(host: str, override: str | None) -> str:
    if override:
        return override
    if host == "github.com" or host.endswith(".github.com"):
        return "github"
    if "gitlab" in host:
        return "gitlab"
    sys.exit(f"[FAIL] Cannot tell whether {host} is GitHub or GitLab. Pass --host github|gitlab.")


def render(kind: str, web_url: str) -> dict[str, str]:
    """Return {filename: content} for the target host."""
    pages = {p.name: p.read_text(encoding="utf-8") for p in sorted(WIKI_SRC.glob("*.md"))}
    if not pages:
        sys.exit(f"[FAIL] No markdown pages found in {WIKI_SRC}")

    def fix_links(text: str) -> str:
        if kind == "gitlab":
            text = re.sub(re.escape(CANONICAL) + r"/(blob|tree)/", web_url + r"/-/\1/", text)
        return text.replace(CANONICAL, web_url)

    pages = {name: fix_links(body) for name, body in pages.items()}
    if kind == "github":
        return pages

    footer = pages.pop("_Footer.md", None)
    out: dict[str, str] = {}
    for name, body in pages.items():
        body = body.replace("](Home)", "](home)")
        if name == "Home.md":
            name = "home.md"
        elif name == "_Sidebar.md":
            name = "_sidebar.md"
        elif footer:
            body = body.rstrip("\n") + "\n\n---\n\n" + footer
        out[name] = body
    return out


def write_pages(pages: dict[str, str], dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    for name, body in pages.items():
        # Always LF, even on Windows, so the wiki repo does not churn line endings.
        (dest / name).write_bytes(body.encode("utf-8"))


def _force_remove(func, path, _exc):
    """Windows marks Git object files read-only; clear the bit and retry."""
    os.chmod(path, stat.S_IWRITE)
    func(path)


def first_page_help(kind: str, web_url: str) -> str:
    if kind == "github":
        return (
            "[ACTION REQUIRED] GitHub only provisions the wiki repository after the first page\n"
            "  is saved once in the browser:\n"
            f"  1. Open {web_url}/wiki/_new\n"
            "  2. Click 'Save Page' (any text is fine; it will be overwritten)\n"
            "  3. Re-run: make publish-wiki"
        )
    return (
        "[ACTION REQUIRED] GitLab only creates the wiki repository after the first page exists:\n"
        f"  1. Open {web_url}/-/wikis (if there is no Wiki entry under Plan, enable it in\n"
        "     Settings > General > Visibility, project features, permissions > Wiki)\n"
        "  2. Select 'Create your first page' and save it with the title 'home'\n"
        "  3. Re-run: make publish-wiki"
    )


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--remote", default="origin", help="Git remote name or URL (default: origin)")
    ap.add_argument("--host", choices=["github", "gitlab"], help="Force host type (e.g. self-hosted GitLab)")
    ap.add_argument("--out", type=Path, help="Render pages into this folder and stop (no push)")
    args = ap.parse_args()

    remote = args.remote
    if not re.search(r"[:/]", remote):
        res = run("git", "remote", "get-url", remote, cwd=ROOT, check=False)
        if res.returncode != 0:
            sys.exit(f"[FAIL] No Git remote named '{remote}'. Add one or pass --remote <url>.")
        remote = res.stdout.strip()

    host, path = parse_remote(remote)
    kind = detect_host(host, args.host)
    web_url = f"https://{host}/{path}"
    wiki_url = wiki_remote_url(remote)
    wiki_web = f"{web_url}/wiki" if kind == "github" else f"{web_url}/-/wikis/home"
    pages = render(kind, web_url)

    if args.out:
        write_pages(pages, args.out)
        print(f"[OK] Rendered {len(pages)} {kind} wiki pages into {args.out}")
        return 0

    if kind == "github" and shutil.which("gh"):
        run("gh", "repo", "edit", path, "--enable-wiki=true", check=False)

    if run("git", "ls-remote", wiki_url, check=False).returncode != 0:
        print(first_page_help(kind, web_url))
        return 1

    tmp = tempfile.mkdtemp()
    try:
        clone = Path(tmp) / "wiki"
        subprocess.run(["git", "clone", "--depth", "1", wiki_url, str(clone)], check=True)
        for old in clone.glob("*.md"):
            old.unlink()
        write_pages(pages, clone)
        run("git", "add", "-A", cwd=clone)
        if run("git", "diff", "--cached", "--quiet", cwd=clone, check=False).returncode == 0:
            print(f"[OK] Wiki is already up to date ({wiki_web}).")
            return 0
        run("git", "commit", "-m", "Sync course wiki pages from wiki/", cwd=clone)
        subprocess.run(["git", "push"], cwd=clone, check=True)
    finally:
        shutil.rmtree(tmp, onerror=_force_remove)
    print(f"[OK] Published {len(pages)} wiki pages to {wiki_web}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
