#!/usr/bin/env python3
"""Render deployment-specific Slack/Teams manifests from templates.

Reads deployments/<name>.values.yaml and substitutes ${var} placeholders in
every deploy/**/*.template.* file. Writes the rendered output to
build/<name>/ preserving the deploy/ subdirectory layout (minus the
.template suffix).

Substitution is intentionally narrow: only ${name} (with braces) is matched.
Bare $name is left alone so JSON Schema's "$schema" key survives untouched.

Usage:
    uv run python scripts/render_deployment.py bitstorm-sandbox
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
DEPLOYMENTS_DIR = REPO_ROOT / "deployments"
DEPLOY_DIR = REPO_ROOT / "deploy"
BUILD_DIR = REPO_ROOT / "build"

PLACEHOLDER = re.compile(r"\$\{([a-zA-Z_][a-zA-Z0-9_]*)\}")


def substitute(text: str, values: dict[str, str], source: Path) -> str:
    missing: set[str] = set()

    def replace(match: re.Match[str]) -> str:
        key = match.group(1)
        if key not in values:
            missing.add(key)
            return match.group(0)
        return str(values[key])

    rendered = PLACEHOLDER.sub(replace, text)
    if missing:
        keys = ", ".join(sorted(missing))
        raise SystemExit(f"error: {source} references undefined values: {keys}")
    return rendered


def render(deployment_name: str) -> None:
    values_file = DEPLOYMENTS_DIR / f"{deployment_name}.values.yaml"
    if not values_file.exists():
        raise SystemExit(f"error: {values_file} does not exist")

    with values_file.open() as f:
        values = yaml.safe_load(f)
    if not isinstance(values, dict):
        raise SystemExit(f"error: {values_file} must be a YAML mapping")

    templates = sorted(DEPLOY_DIR.rglob("*.template.*"))
    if not templates:
        raise SystemExit(f"error: no *.template.* files under {DEPLOY_DIR}")

    output_root = BUILD_DIR / deployment_name
    for template in templates:
        relative = template.relative_to(DEPLOY_DIR)
        output_name = relative.name.replace(".template", "", 1)
        output_path = output_root / relative.parent / output_name
        output_path.parent.mkdir(parents=True, exist_ok=True)
        rendered = substitute(template.read_text(), values, template)
        output_path.write_text(rendered)
        print(f"rendered {template.relative_to(REPO_ROOT)} -> {output_path.relative_to(REPO_ROOT)}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "deployment_name",
        help="Deployment slug matching deployments/<name>.values.yaml (e.g., bitstorm-sandbox)",
    )
    args = parser.parse_args()
    render(args.deployment_name)


if __name__ == "__main__":
    main()
