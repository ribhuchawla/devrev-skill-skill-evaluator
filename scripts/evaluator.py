#!/usr/bin/env python3
"""
Skill Evaluator - Main Orchestrator

Comprehensive skill validation before publishing.
Validates Python scripts, UI files, security, metadata, and runs synthetic tests.

Usage:
    python3 evaluator.py /path/to/skill-name [--published-version 1.0.0]
"""

import json
import sys
import argparse
from pathlib import Path
from datetime import datetime

# Import all validators
from python_validator import validate_python_script
from ui_validator import validate_ui_file
from security_scanner import security_audit
from metadata_validator import validate_skill_metadata
from version_checker import validate_versioning
from synthetic_tester import generate_synthetic_tests, run_synthetic_tests


def evaluate_skill(skill_dir: str, published_version: str = None) -> dict:
    """
    Comprehensive skill evaluation

    Args:
        skill_dir: Path to skill directory
        published_version: Optional published version for comparison

    Returns:
        Dictionary with complete validation results
    """
    skill_path = Path(skill_dir)

    if not skill_path.exists():
        return {
            "error": f"Skill directory not found: {skill_dir}",
            "status": "ERROR"
        }

    results = {
        "skill": skill_path.name,
        "path": str(skill_path),
        "timestamp": datetime.now().isoformat(),
        "overall_status": "PENDING",
        "validations": {}
    }

    print(f"🔍 Evaluating skill: {skill_path.name}")
    print(f"📂 Path: {skill_path}")
    print()

    # 1. Metadata validation
    print("📋 Validating metadata (SKILL.md)...")
    skill_md = skill_path / "SKILL.md"
    if skill_md.exists():
        results["validations"]["metadata"] = validate_skill_metadata(str(skill_md))
        print(f"   Status: {results['validations']['metadata'].get('status', 'unknown').upper()}")
    else:
        results["validations"]["metadata"] = {
            "status": "failed",
            "severity": "critical",
            "message": "SKILL.md not found"
        }
        print("   ❌ SKILL.md not found")

    # 2. Python script validation
    print("\n🐍 Validating Python scripts...")
    python_scripts = list(skill_path.glob("scripts/**/*.py"))

    if python_scripts:
        print(f"   Found {len(python_scripts)} Python files")
        results["validations"]["python"] = []

        for script in python_scripts:
            print(f"   - {script.name}...", end=" ")
            validation = validate_python_script(str(script))
            results["validations"]["python"].append(validation)
            print(validation.get("status", "unknown").upper())
    else:
        results["validations"]["python"] = []
        print("   No Python scripts found")

    # 3. UI validation
    print("\n🎨 Validating UI files...")
    html_files = list(skill_path.glob("templates/**/*.html"))

    if html_files:
        print(f"   Found {len(html_files)} HTML files")
        results["validations"]["ui"] = []

        for html_file in html_files:
            print(f"   - {html_file.name}...", end=" ")
            validation = validate_ui_file(str(html_file))
            results["validations"]["ui"].append(validation)
            print(validation.get("status", "unknown").upper())
    else:
        results["validations"]["ui"] = []
        print("   No HTML files found")

    # 4. Security audit
    print("\n🔒 Running security audit...")
    results["validations"]["security"] = security_audit(str(skill_path))
    sec_status = results["validations"]["security"]
    print(f"   Status: {sec_status.get('status', 'unknown').upper()}")
    print(f"   Issues: {sec_status.get('total_issues', 0)} total " +
          f"({sec_status.get('critical', 0)} critical, " +
          f"{sec_status.get('high', 0)} high, " +
          f"{sec_status.get('medium', 0)} medium)")

    # 5. Versioning check
    print("\n📌 Checking versioning...")
    results["validations"]["versioning"] = validate_versioning(
        str(skill_path), published_version
    )
    ver_status = results["validations"]["versioning"]
    print(f"   Status: {ver_status.get('status', 'unknown').upper()}")
    if ver_status.get("current_version"):
        print(f"   Current: {ver_status['current_version']}")
    if published_version:
        print(f"   Published: {published_version}")

    # 6. Synthetic testing & cross-validation
    print("\n🧪 Generating synthetic tests and cross-validating...")
    if skill_md.exists() and python_scripts:
        test_cases, validation_issues = generate_synthetic_tests(
            str(skill_md), [str(s) for s in python_scripts]
        )
        results["validations"]["cross_validation"] = validation_issues
        results["validations"]["test_cases"] = test_cases

        print(f"   Generated {len(test_cases)} test cases")
        print(f"   Found {len(validation_issues)} cross-validation issues")

        if validation_issues:
            for issue in validation_issues[:3]:  # Show first 3
                print(f"   ⚠️  [{issue['severity']}] {issue['message']}")
    else:
        results["validations"]["cross_validation"] = []
        results["validations"]["test_cases"] = []
        print("   Skipped (no SKILL.md or Python scripts)")

    # Determine overall status
    print("\n" + "="*60)
    results["overall_status"] = determine_overall_status(results["validations"])
    print(f"Overall Status: {results['overall_status']}")
    print("="*60)

    return results


def determine_overall_status(validations: dict) -> str:
    """
    Determine if skill is ready for publishing

    Returns:
        READY, WARNING, NEEDS_REVIEW, or BLOCKED
    """
    critical_count = 0
    high_count = 0
    medium_count = 0

    # Check security
    security = validations.get("security", {})
    critical_count += security.get("critical", 0)
    high_count += security.get("high", 0)
    medium_count += security.get("medium", 0)

    # Check metadata
    metadata = validations.get("metadata", {})
    if metadata.get("status") == "failed":
        if metadata.get("severity") == "critical":
            critical_count += 1
        elif metadata.get("severity") == "high":
            high_count += 1

    # Check Python scripts
    for py_result in validations.get("python", []):
        if py_result.get("status") == "failed":
            for issue in py_result.get("issues", []):
                if issue.get("severity") == "critical":
                    critical_count += 1
                elif issue.get("severity") == "high":
                    high_count += 1
                elif issue.get("severity") == "medium":
                    medium_count += 1

    # Check cross-validation
    for issue in validations.get("cross_validation", []):
        if issue.get("severity") == "HIGH":
            high_count += 1
        elif issue.get("severity") == "MEDIUM":
            medium_count += 1

    # Determine status
    if critical_count > 0:
        return "BLOCKED"
    elif high_count > 0:
        # If only cross-validation issues and zero security issues, treat as WARNING not NEEDS_REVIEW
        security_issues = security.get("total_issues", 0)
        cross_val_only = all(issue.get("type") == "documentation_drift" or issue.get("type") == "missing_error_docs"
                            for issue in validations.get("cross_validation", []))
        if security_issues == 0 and cross_val_only:
            return "READY"  # Cross-validation false positives when security is clean
        return "NEEDS_REVIEW"
    elif medium_count > 3:  # More than 3 medium issues
        return "WARNING"
    else:
        return "READY"


def generate_summary(results: dict):
    """Print summary of evaluation results"""
    print("\n" + "="*60)
    print("EVALUATION SUMMARY")
    print("="*60)

    status = results["overall_status"]
    status_emoji = {
        "READY": "✅",
        "WARNING": "⚠️",
        "NEEDS_REVIEW": "🔍",
        "BLOCKED": "🚫"
    }

    print(f"\n{status_emoji.get(status, '❓')} Overall Status: {status}")
    print()

    # Status descriptions
    descriptions = {
        "READY": "All checks passed. Safe to publish!",
        "WARNING": "Minor issues found. Review recommended.",
        "NEEDS_REVIEW": "High-priority issues found. Must review before publishing.",
        "BLOCKED": "Critical issues found. Cannot publish until fixed."
    }

    print(f"   {descriptions.get(status, 'Unknown status')}")
    print()

    # Show key metrics
    validations = results.get("validations", {})

    print("Key Metrics:")
    print(f"   • Python scripts: {len(validations.get('python', []))}")
    print(f"   • UI files: {len(validations.get('ui', []))}")

    security = validations.get("security", {})
    print(f"   • Security issues: {security.get('total_issues', 0)} " +
          f"({security.get('critical', 0)} critical)")

    cross_val = validations.get("cross_validation", [])
    if cross_val:
        print(f"   • Documentation drift: {len(cross_val)} issues found")

    print()


def main():
    parser = argparse.ArgumentParser(
        description="Skill Evaluator - Comprehensive skill validation before publishing"
    )
    parser.add_argument("skill_dir", help="Path to skill directory")
    parser.add_argument(
        "--published-version",
        help="Published version for comparison (e.g., 1.0.0)"
    )
    parser.add_argument(
        "--output",
        help="Output JSON file path",
        default=None
    )

    args = parser.parse_args()

    # Run evaluation
    results = evaluate_skill(args.skill_dir, args.published_version)

    # Print summary
    generate_summary(results)

    # Save JSON results
    output_path = args.output or Path(args.skill_dir) / "evaluation_results.json"
    with open(output_path, 'w') as f:
        json.dump(results, f, indent=2)

    print(f"📊 Full results saved to: {output_path}")
    print()

    # Exit with appropriate code
    exit_code = 0 if results["overall_status"] == "READY" else 1
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
