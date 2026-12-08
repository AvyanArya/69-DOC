#!/usr/bin/env python3
"""List installed Claude Code skills (name, scope, description) from their SKILL.md frontmatter.

Looks in: <project>/.claude/skills (walking up from the current folder),
~/.claude/skills (personal) and ~/.claude/plugins/**/skills (plugins).
Usage: python3 -I list_skills.py [--json]
"""
import json, os, sys
from pathlib import Path


def frontmatter(path):
    meta, lines = {}, path.read_text(encoding="utf-8", errors="replace").splitlines()
    if not lines or lines[0].strip() != "---":
        return meta
    key = None
    for line in lines[1:]:
        if line.strip() == "---":
            break
        if line[:1] in (" ", "\t") and key:          # folded continuation line
            meta[key] += " " + line.strip()
        elif ":" in line:
            key, _, val = line.partition(":")
            key = key.strip()
            meta[key] = val.strip().strip("\"'")
    return meta


def roots():
    found, here = [], Path.cwd().resolve()
    for d in [here, *here.parents]:
        if (d / ".claude" / "skills").is_dir():
            found.append(("project", d / ".claude" / "skills"))
            break
    home = Path.home() / ".claude"
    if (home / "skills").is_dir():
        found.append(("personal", home / "skills"))
    if (home / "plugins").is_dir():
        for p in sorted((home / "plugins").rglob("skills")):
            if p.is_dir():
                found.append(("plugin", p))
    return found


def main():
    seen, rows = set(), []
    for scope, root in roots():
        for skill_md in sorted(root.glob("*/SKILL.md")):
            real = skill_md.resolve()
            if real in seen:
                continue
            seen.add(real)
            m = frontmatter(skill_md)
            rows.append({"name": m.get("name") or skill_md.parent.name, "scope": scope,
                         "description": m.get("description", ""), "path": str(skill_md)})
    if "--json" in sys.argv:
        print(json.dumps(rows, indent=1, ensure_ascii=False))
        return
    if not rows:
        print("No skills found in project, personal or plugin folders.")
        return
    w = max(len(r["name"]) for r in rows)
    for r in rows:
        d = r["description"]
        print(f"{r['name']:<{w}}  {r['scope']:<8}  {d[:110] + ('…' if len(d) > 110 else '')}")
    print(f"\n{len(rows)} skills")


if __name__ == "__main__":
    main()
