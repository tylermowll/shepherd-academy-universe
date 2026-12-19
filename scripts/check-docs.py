"""Check local Markdown references, skill metadata and documented Make targets offline."""

import os
import re
import subprocess
from pathlib import Path
from urllib.parse import unquote, urlsplit

import yaml
from markdown_it import MarkdownIt

ROOT = Path(__file__).resolve().parents[1]


def skill_errors(path: Path, text: str) -> list[str]:
    header = re.match(r"---\n(.*?)\n---(?:\n|$)", text, re.DOTALL)
    try:
        fields = yaml.safe_load(header[1]) if header else None
    except yaml.YAMLError:
        fields = None
    if not isinstance(fields, dict):
        return [f"{path}: missing or invalid YAML frontmatter"]
    errors = []
    name = path.parent.name
    if (
        fields.get("name") != name
        or len(name) > 64
        or not re.fullmatch("[a-z0-9]+(-[a-z0-9]+)*", name)
    ):
        errors.append(f"{path}: skill name must be valid and match its directory")
    description = fields.get("description")
    if not isinstance(description, str) or not description.strip() or len(description) > 1024:
        errors.append(f"{path}: expected a nonempty description of at most 1024 characters")
    return errors


def main() -> None:
    # Resolve links against tracked paths only. Never open the link destination.
    index = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
    files = {Path(os.fsdecode(p)) for p in index.split(b"\0") if p}
    files = {p for p in files if (ROOT / p).is_file() and not (ROOT / p).is_symlink()}
    paths = files | {parent for path in files for parent in path.parents}
    targets = set()
    for line in (ROOT / "Makefile").read_text().splitlines():
        if re.match(r"^[a-z][a-z0-9 -]*:", line):
            targets.update(line.partition(":")[0].split())

    parser = MarkdownIt().enable("table")
    headings: dict[Path, set[str]] = {}
    links = []
    errors = []
    for path in sorted(p for p in files if p.suffix == ".md"):
        text = (ROOT / path).read_text()
        if path.match(".agents/skills/*/SKILL.md"):
            errors.extend(skill_errors(path, text))
        instructions = path.name == "AGENTS.md" or path.parts[0] == ".agents"
        anchors = headings[path] = set()
        tokens = parser.parse(text)
        for i, token in enumerate(tokens):
            if token.type != "inline":
                continue
            children = token.children or []
            if tokens[i - 1].type == "heading_open":
                title = "".join(t.content for t in children if t.type in {"text", "code_inline"})
                slug = re.sub(r"[^\w -]", "", title.lower()).replace(" ", "-")
                anchor = slug
                suffix = 0
                while anchor in anchors:
                    suffix += 1
                    anchor = f"{slug}-{suffix}"
                anchors.add(anchor)
            for child in children:
                if child.type in {"link_open", "image"}:
                    href = str(child.attrs["href" if child.type == "link_open" else "src"])
                    url = urlsplit(href)
                    if not url.scheme and not url.netloc:
                        links.append((path, url))
                if (
                    instructions
                    and child.type == "code_inline"
                    and child.content.startswith("make ")
                ):
                    for arg in child.content.split()[1:]:
                        if not re.fullmatch("[a-z][a-z0-9-]*", arg):
                            break
                        if arg not in targets:
                            errors.append(f"{path}: unknown Make target {arg}")

    for path, url in links:
        dest = unquote(url.path)
        target = Path(os.path.normpath(path.parent / dest)) if dest else path
        if target not in paths:
            errors.append(f"{path}: missing tracked destination {target}")
        elif url.fragment and target in headings and unquote(url.fragment) not in headings[target]:
            errors.append(f"{path}: missing heading {target}#{url.fragment}")
    if errors:
        raise SystemExit("\n".join(errors))
    print(f"Checked {len(headings)} Markdown files, {len(links)} local links and agent guidance.")


if __name__ == "__main__":
    main()
