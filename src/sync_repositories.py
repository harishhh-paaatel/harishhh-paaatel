"""Refresh the linked repository panel in the GitHub profile README."""

import argparse
import json
import os
import re
from hashlib import sha256
from html import escape
from pathlib import Path
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

from build import REPOSITORY_TITLE, build_repository_banner, build_repository_row


README = Path(__file__).resolve().parents[1] / "README.md"
ASSETS = README.parent / "assets" / "repos"
START = "<!-- repositories:start -->"
END = "<!-- repositories:end -->"

# Titles and summaries for known repositories. New ones use GitHub metadata.
REPOSITORY_DETAILS = {
    "portfolio_01": (
        "Portfolio",
        "Personal site with a cursor-driven portrait that reveals a machine-vision layer.",
    ),
    "llm-fine-tuning-lora-qlora": (
        "LoRA / QLoRA LLM Fine-Tuning",
        "Qwen2.5-1.5B fine-tuning and evaluation on SciQ, with a measured 4-bit baseline.",
    ),
    "restro": (
        "GetInfo Restro Automation",
        "Restaurant prototype with QR ordering, a live kitchen board, and an owner dashboard.",
    ),
    "getlekka": (
        "GetLekka",
        "Kannada-first voice ledger for small shops to record credit, payments, and cash sales.",
    ),
    "graphrag-knowledge-system": (
        "GraphRAG Knowledge System",
        "Local document Q&A with citations. Hybrid vector and graph retrieval reached 100% Recall@3 in a benchmark.",
    ),
    "harishhh-paaatel": (
        "GitHub Profile",
        "Animated profile README with an automatically updated repository catalog.",
    ),
    "incodevision-intern": (
        "Incodevision ML Internship",
        "Jupyter notebooks for data cleaning, exploratory analysis, and house-price prediction.",
    ),
    "dronetwin": (
        "DroneSwim",
        "Simulated drone flight and 3D reconstruction from RGB-D frames. Second place at Innovotsava 2026.",
    ),
    "book-buddy-pro": (
        "Book Buddy Pro",
        "React library app with student and admin roles, a catalogue, and book issue tracking.",
    ),
    "fusion-hospital": (
        "Fusion Prime Care Hospital",
        "Flask and SQLite app for patients, doctors, and appointments, with a data warehouse module.",
    ),
}


def fetch_repositories(owner):
    """Yield public repositories in order of creation, newest first."""
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "github-profile-repository-sync",
    }
    if token := os.environ.get("GH_TOKEN"):
        headers["Authorization"] = f"Bearer {token}"

    page = 1
    while True:
        params = urlencode(
            {"type": "owner", "sort": "created", "direction": "desc", "per_page": 100, "page": page}
        )
        endpoint = f"https://api.github.com/users/{quote(owner, safe='')}/repos?{params}"
        request = Request(endpoint, headers=headers)
        with urlopen(request, timeout=30) as response:
            repositories = json.load(response)
        if not isinstance(repositories, list):
            raise ValueError("Expected a list of repositories from the GitHub API.")
        yield from repositories
        if len(repositories) < 100:
            break
        page += 1


def image_tag(filename, svg, alt):
    # A changed image gets a new URL so the README can bypass cached artwork.
    version = sha256(svg.encode("utf-8")).hexdigest()[:10]
    return f'<img width="100%" align="top" src="./assets/repos/{filename}?v={version}" alt="{escape(alt)}">'


def render_repositories(readme, owner, repositories):
    lines = readme.split("\n")
    if lines.count(START) != 1 or lines.count(END) != 1:
        raise ValueError("README must contain exactly one pair of repository markers.")
    start, end = lines.index(START), lines.index(END)
    if start >= end:
        raise ValueError("README repository markers are out of order.")

    rows = {}
    for repo in repositories:
        if repo["visibility"] != "public" or repo["owner"]["login"].casefold() != owner.casefold():
            continue
        filename = f"repo-{repo['id']:d}.svg"
        if filename in rows:
            continue
        name = repo["name"]
        title, description = REPOSITORY_DETAILS.get(name.casefold(), (name, repo.get("description")))
        summary = " ".join((description or "").split())
        if not summary:
            language = repo.get("language")
            summary = f"{language} repository." if language else "Public GitHub repository."
        url = f"https://github.com/{quote(owner, safe='')}/{quote(name, safe='')}"
        rows[filename] = (title, summary, url)

    if not rows:
        rows["empty.svg"] = ("No public repositories yet.", "", "")

    banner = build_repository_banner()
    assets = {"banner.svg": banner}
    entries = [image_tag("banner.svg", banner, REPOSITORY_TITLE)]
    for index, (filename, (title, summary, url)) in enumerate(rows.items(), 1):
        row = build_repository_row(title, summary, last=index == len(rows))
        assets[filename] = row
        image = image_tag(filename, row, f"{title} — {summary}" if summary else title)
        entries.append(f'<a href="{url}">{image}</a>' if url else image)

    # Keep the full-width slices in one block so the renderer adds no paragraph gaps.
    section = "\n".join(['<a name="repositories"></a>', "", '<div role="group" aria-label="Repositories">',
                         *entries, "</div>"])
    updated = "\n".join(lines[: start + 1] + ["", section, ""] + lines[end:])
    return updated, assets


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("owner", help="GitHub username for the profile")
    args = parser.parse_args()

    readme = README.read_text(encoding="utf-8")
    updated, assets = render_repositories(readme, args.owner, fetch_repositories(args.owner))
    ASSETS.mkdir(parents=True, exist_ok=True)
    changed = False
    for filename, svg in assets.items():
        path = ASSETS / filename
        if not path.exists() or path.read_text(encoding="utf-8") != svg:
            path.write_text(svg, encoding="utf-8", newline="\n")
            changed = True

    if updated != readme:
        README.write_text(updated, encoding="utf-8", newline="\n")
        changed = True

    for path in ASSETS.glob("*.svg"):
        if re.fullmatch(r"(?:empty|repo-\d+)\.svg", path.name) and path.name not in assets:
            path.unlink()
            changed = True

    if changed:
        print("Updated the repository section and artwork.")
    else:
        print("Public repositories are already up to date.")


if __name__ == "__main__":
    main()
