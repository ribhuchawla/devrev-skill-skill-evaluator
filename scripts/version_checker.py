#!/usr/bin/env python3
"""
Version Checker for Skill Evaluator

Validates versioning:
- Semantic versioning format (MAJOR.MINOR.PATCH)
- Version bump validation
- Changelog documentation
"""

import re
import sys
from pathlib import Path
from typing import Dict, Any, Optional


def validate_versioning(skill_dir: str, published_version: Optional[str] = None) -> Dict[str, Any]:
    """
    Validate skill versioning
    """
    skill_path = Path(skill_dir)
    skill_md = skill_path / "SKILL.md"

    if not skill_md.exists():
        return {
            "status": "failed",
            "severity": "critical",
            "message": "SKILL.md not found"
        }

    try:
        with open(skill_md, 'r', encoding='utf-8') as f:
            content = f.read()
    except Exception as e:
        return {
            "status": "failed",
            "severity": "critical",
            "message": f"Failed to read SKILL.md: {e}"
        }

    results = {
        "status": "passed",
        "checks": {}
    }

    # Extract version from frontmatter
    current_version = extract_version(content)

    if not current_version:
        return {
            "status": "failed",
            "severity": "high",
            "message": "No version found in SKILL.md frontmatter",
            "fix": "Add version field to frontmatter: version: 1.0.0"
        }

    # Check semantic versioning format
    results["checks"]["semver_format"] = check_semver_format(current_version)

    # Check version bump if published version provided
    if published_version:
        results["checks"]["version_bump"] = check_version_bump(current_version, published_version)

    # Check for changelog
    results["checks"]["changelog"] = check_changelog(content, current_version)

    # Determine overall status
    issues = []
    for check_name, check_result in results["checks"].items():
        if check_result.get("status") in ["failed", "warning"]:
            issues.append(check_result)

    if any(issue.get("status") == "failed" for issue in issues):
        results["status"] = "failed"
    elif issues:
        results["status"] = "warning"

    results["current_version"] = current_version
    results["published_version"] = published_version
    results["issues"] = issues

    return results


def extract_version(content: str) -> Optional[str]:
    """Extract version from frontmatter"""
    frontmatter_match = re.search(r'^---\n(.*?)\n---', content, re.DOTALL | re.MULTILINE)

    if frontmatter_match:
        frontmatter = frontmatter_match.group(1)
        version_match = re.search(r'version:\s*([0-9]+\.[0-9]+\.[0-9]+)', frontmatter)
        if version_match:
            return version_match.group(1)

    return None


def check_semver_format(version: str) -> Dict[str, Any]:
    """Check if version follows semantic versioning"""
    semver_pattern = r'^([0-9]+)\.([0-9]+)\.([0-9]+)$'

    if re.match(semver_pattern, version):
        return {
            "status": "passed",
            "message": f"Version {version} follows semantic versioning format"
        }

    return {
        "status": "failed",
        "severity": "high",
        "message": f"Version {version} does not follow semantic versioning (MAJOR.MINOR.PATCH)",
        "fix": "Use format: MAJOR.MINOR.PATCH (e.g., 1.0.0, 2.1.3)"
    }


def check_version_bump(current: str, published: str) -> Dict[str, Any]:
    """Check if version was properly bumped"""
    try:
        current_parts = [int(x) for x in current.split('.')]
        published_parts = [int(x) for x in published.split('.')]

        # Compare versions
        if current_parts > published_parts:
            return {
                "status": "passed",
                "message": f"Version properly bumped from {published} to {current}"
            }
        elif current_parts == published_parts:
            return {
                "status": "failed",
                "severity": "high",
                "message": f"Version not bumped (still {current})",
                "fix": "Increment version number for new release"
            }
        else:
            return {
                "status": "warning",
                "severity": "medium",
                "message": f"Version decreased from {published} to {current}",
                "fix": "Version should only increase, not decrease"
            }

    except Exception as e:
        return {
            "status": "warning",
            "severity": "low",
            "message": f"Could not compare versions: {e}"
        }


def check_changelog(content: str, version: str) -> Dict[str, Any]:
    """Check for changelog or version history"""
    # Look for changelog section
    has_changelog = bool(re.search(r'##\s*(Version History|Changelog)', content, re.IGNORECASE))

    # Look for version mention
    has_version_mention = version in content

    if has_changelog and has_version_mention:
        return {
            "status": "passed",
            "message": "Changelog section found with current version documented"
        }

    if has_changelog:
        return {
            "status": "warning",
            "severity": "low",
            "message": f"Changelog found but version {version} not documented",
            "fix": f"Add version {version} to changelog"
        }

    return {
        "status": "warning",
        "severity": "medium",
        "message": "No changelog or version history found",
        "fix": "Add '## Version History' section documenting changes"
    }


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 version_checker.py <skill_directory> [published_version]")
        sys.exit(1)

    import json

    skill_dir = sys.argv[1]
    published_version = sys.argv[2] if len(sys.argv) > 2 else None

    result = validate_versioning(skill_dir, published_version)
    print(json.dumps(result, indent=2))
