#!/usr/bin/env python3
"""
Metadata Validator for Skill Evaluator

Validates SKILL.md for:
- YAML frontmatter (name, version, description)
- Required sections
- Documentation completeness
"""

import re
import sys
from pathlib import Path
from typing import Dict, Any, List


REQUIRED_SECTIONS = [
    "Path Resolution",
    "Description",
    "When to Use",
    "Run Instructions",
    "Examples"
]


def validate_skill_metadata(skill_md_path: str) -> Dict[str, Any]:
    """
    Validate SKILL.md metadata and documentation
    """
    skill_md = Path(skill_md_path)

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

    # Check frontmatter
    results["checks"]["frontmatter"] = check_frontmatter(content)

    # Check required sections
    results["checks"]["sections"] = check_required_sections(content)

    # Check for examples
    results["checks"]["examples"] = check_examples(content)

    # Determine overall status
    issues = []
    for check_name, check_result in results["checks"].items():
        if check_result.get("status") == "failed":
            issues.append(check_result)

    if issues:
        results["status"] = "failed"
        results["issues"] = issues

    return results


def check_frontmatter(content: str) -> Dict[str, Any]:
    """Check for YAML frontmatter with required fields"""
    # Look for YAML frontmatter between ---
    frontmatter_match = re.search(r'^---\n(.*?)\n---', content, re.DOTALL | re.MULTILINE)

    if not frontmatter_match:
        return {
            "status": "failed",
            "severity": "high",
            "message": "No YAML frontmatter found",
            "fix": "Add frontmatter:\n---\nname: skill-name\nversion: 1.0.0\ndescription: >\n  Description here\n---"
        }

    frontmatter = frontmatter_match.group(1)

    # Check for required fields
    has_name = re.search(r'name:\s*\S+', frontmatter)
    has_version = re.search(r'version:\s*\d+\.\d+\.\d+', frontmatter)
    has_description = re.search(r'description:\s*[>\|]?\s*\S+', frontmatter)

    missing_fields = []
    if not has_name:
        missing_fields.append("name")
    if not has_version:
        missing_fields.append("version")
    if not has_description:
        missing_fields.append("description")

    if missing_fields:
        return {
            "status": "failed",
            "severity": "high",
            "message": f"Missing required frontmatter fields: {', '.join(missing_fields)}",
            "fix": "Add all required fields: name, version, description"
        }

    return {
        "status": "passed",
        "message": "Frontmatter complete with name, version, description"
    }


def check_required_sections(content: str) -> Dict[str, Any]:
    """Check for required documentation sections"""
    missing_sections = []

    for section in REQUIRED_SECTIONS:
        # Look for section heading
        pattern = rf'^##\s+{re.escape(section)}'
        if not re.search(pattern, content, re.MULTILINE):
            missing_sections.append(section)

    if missing_sections:
        return {
            "status": "failed",
            "severity": "medium",
            "message": f"Missing required sections: {', '.join(missing_sections)}",
            "fix": f"Add sections: {', '.join(missing_sections)}"
        }

    return {
        "status": "passed",
        "message": f"All {len(REQUIRED_SECTIONS)} required sections present"
    }


def check_examples(content: str) -> Dict[str, Any]:
    """Check for usage examples"""
    # Look for example sections or code blocks
    example_sections = len(re.findall(r'##.*Example', content, re.IGNORECASE))
    code_blocks = len(re.findall(r'```', content))

    if example_sections == 0:
        return {
            "status": "warning",
            "severity": "medium",
            "message": "No example sections found",
            "fix": "Add at least 2 usage examples"
        }

    if code_blocks < 2:
        return {
            "status": "warning",
            "severity": "low",
            "message": f"Only {code_blocks // 2} code blocks found",
            "fix": "Add more usage examples with code blocks"
        }

    return {
        "status": "passed",
        "message": f"Found {example_sections} example sections with {code_blocks // 2} code blocks"
    }


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 metadata_validator.py <path/to/SKILL.md>")
        sys.exit(1)

    import json

    result = validate_skill_metadata(sys.argv[1])
    print(json.dumps(result, indent=2))
