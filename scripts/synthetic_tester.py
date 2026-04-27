#!/usr/bin/env python3
"""
Synthetic Tester for Skill Evaluator

Dual-source test generation:
1. Documentation-based: From SKILL.md examples
2. Code-based: From AST analysis of actual scripts
3. Cross-validation: Compare docs vs code to detect drift
"""

import ast
import re
import sys
from pathlib import Path
from typing import Dict, Any, List, Set, Tuple


def generate_synthetic_tests(skill_md_path: str, script_paths: List[str]) -> Tuple[List[Dict], List[Dict]]:
    """
    Generate comprehensive test suite from both documentation and code

    Returns:
        Tuple of (test_cases, validation_issues)
    """
    # Parse documentation
    doc_capabilities = extract_from_documentation(skill_md_path)

    # Analyze code
    code_capabilities = extract_from_scripts(script_paths)

    # Cross-validate
    validation_issues = cross_validate(doc_capabilities, code_capabilities)

    # Generate test cases
    test_cases = []

    # Layer 1: Documentation-based tests
    for example in doc_capabilities.get("examples", []):
        test_cases.append({
            "name": f"Doc example: {example['name']}",
            "source": "documentation",
            "type": "example",
            "command": example.get("command", ""),
            "description": example.get("description", "")
        })

    # Layer 2: Code-based tests
    for param in code_capabilities.get("params", set()):
        test_cases.append({
            "name": f"Test parameter: {param}",
            "source": "code_analysis",
            "type": "parameter",
            "parameter": param
        })

    # Layer 3: Error condition tests
    for error_type in code_capabilities.get("error_types", set()):
        test_cases.append({
            "name": f"Error handling: {error_type}",
            "source": "code_analysis",
            "type": "error_condition",
            "error": error_type
        })

    return test_cases, validation_issues


def extract_from_documentation(skill_md_path: str) -> Dict[str, Any]:
    """
    Extract capabilities documented in SKILL.md
    """
    skill_md = Path(skill_md_path)

    if not skill_md.exists():
        return {}

    try:
        with open(skill_md, 'r', encoding='utf-8') as f:
            content = f.read()
    except:
        return {}

    capabilities = {
        "params": set(),
        "examples": [],
        "error_types": set(),
        "features": []
    }

    # Extract examples - match heading line then capture content until next heading
    example_sections = re.findall(r'###?\s*Example[^\n]*\n(.*?)(?=\n###?\s+|$)', content, re.DOTALL | re.IGNORECASE)
    for i, example in enumerate(example_sections):
        # Extract code blocks
        code_blocks = re.findall(r'```(?:bash|shell|python)?\n(.*?)```', example, re.DOTALL)
        if code_blocks:
            capabilities["examples"].append({
                "name": f"Example {i+1}",
                "command": code_blocks[0].strip(),
                "description": example[:100].strip()
            })

    # Extract documented parameters from Run Instructions or Parameters section
    # Match until next level-2 heading (##) but allow level-3 headings (###) within
    params_section = re.search(r'##\s*Parameters(.*?)(?=\n##\s+[A-Z]|$)', content, re.DOTALL | re.IGNORECASE)
    if params_section:
        section_content = params_section.group(1)
        # Look for CLI parameter names like --param (but not table separators like ----)
        # Only match --word-word, not --------
        cli_params = re.findall(r'--([a-z][a-z0-9-]*[a-z0-9])', section_content)
        for cli_param in cli_params:
            capabilities["params"].add(f"--{cli_param}")

        # Environment variables are NOT CLI parameters, so we don't add them to params
        # They're documented but aren't argparse arguments

    # Extract error types from Error Handling section (separate from parameters)
    error_section = re.search(r'##\s*Error\s+Handling(.*?)(?=\n##\s+[A-Z]|$)', content, re.DOTALL | re.IGNORECASE)
    if error_section:
        section_content = error_section.group(1)
        # Look for documented error types like `Exception`, `FileNotFoundError`, etc.
        error_types = re.findall(r'\*\*([A-Z][a-zA-Z]*(?:Error|Exception))\*\*|`([A-Z][a-zA-Z]*(?:Error|Exception))`', section_content)
        for match in error_types:
            # match is a tuple, get the non-empty group
            error_type = match[0] or match[1]
            if error_type:
                capabilities["error_types"].add(error_type)

    return capabilities


def extract_from_scripts(script_paths: List[str]) -> Dict[str, Any]:
    """
    Use AST to extract actual script capabilities
    """
    capabilities = {
        "params": set(),
        "env_vars": set(),
        "error_types": set(),
        "api_endpoints": set(),
        "file_operations": []
    }

    for script_path in script_paths:
        try:
            with open(script_path, 'r', encoding='utf-8') as f:
                content = f.read()

            tree = ast.parse(content, filename=script_path)

            # Extract argparse arguments
            for node in ast.walk(tree):
                if isinstance(node, ast.Call):
                    # parser.add_argument() calls
                    if hasattr(node.func, 'attr') and node.func.attr == 'add_argument':
                        if node.args:
                            try:
                                arg_name = ast.literal_eval(node.args[0])
                                capabilities["params"].add(arg_name)
                            except:
                                pass

                    # os.getenv() or os.environ calls
                    if hasattr(node.func, 'attr') and node.func.attr in ['getenv']:
                        if node.args:
                            try:
                                env_var = ast.literal_eval(node.args[0])
                                capabilities["env_vars"].add(env_var)
                            except:
                                pass

                # Extract exception types from try/except
                if isinstance(node, ast.ExceptHandler):
                    if node.type:
                        if isinstance(node.type, ast.Name):
                            capabilities["error_types"].add(node.type.id)
                        elif isinstance(node.type, ast.Tuple):
                            for exc_type in node.type.elts:
                                if isinstance(exc_type, ast.Name):
                                    capabilities["error_types"].add(exc_type.id)

                # Extract API endpoints from string literals
                if isinstance(node, ast.Constant) and isinstance(node.value, str):
                    if 'api.devrev.ai' in node.value or '/api/' in node.value:
                        capabilities["api_endpoints"].add(node.value)

        except Exception as e:
            pass  # Skip files that can't be parsed

    return capabilities


def cross_validate(doc_capabilities: Dict, code_capabilities: Dict) -> List[Dict[str, Any]]:
    """
    Compare documented vs actual capabilities, flag mismatches
    """
    issues = []

    doc_params = doc_capabilities.get("params", set())
    code_params = code_capabilities.get("params", set())
    code_env_vars = code_capabilities.get("env_vars", set())

    # All code parameters (CLI + env vars)
    all_code_params = code_params | code_env_vars

    # Check for undocumented parameters
    undocumented = all_code_params - doc_params
    if undocumented:
        issues.append({
            "severity": "HIGH",
            "type": "documentation_drift",
            "category": "undocumented_parameters",
            "message": f"Script accepts {len(undocumented)} parameters not documented in SKILL.md",
            "details": list(undocumented)[:5],  # Show first 5
            "fix": "Update SKILL.md to document all parameters"
        })

    # Check for documented parameters that don't exist in code
    phantom = doc_params - all_code_params
    if phantom:
        issues.append({
            "severity": "HIGH",
            "type": "stale_documentation",
            "category": "phantom_parameters",
            "message": f"SKILL.md documents {len(phantom)} parameters that don't exist in code",
            "details": list(phantom)[:5],
            "fix": "Remove outdated parameters from SKILL.md or update code"
        })

    # Check for undocumented error handling
    code_errors = code_capabilities.get("error_types", set())
    if code_errors and not doc_capabilities.get("error_types"):
        issues.append({
            "severity": "MEDIUM",
            "type": "missing_error_docs",
            "category": "error_handling",
            "message": f"Script handles {len(code_errors)} error types not documented",
            "details": list(code_errors)[:5],
            "fix": "Document error handling in SKILL.md"
        })

    # Check if examples cover actual functionality
    doc_examples = len(doc_capabilities.get("examples", []))
    code_features = len(code_params) + len(code_env_vars)

    if doc_examples == 0 and code_features > 0:
        issues.append({
            "severity": "MEDIUM",
            "type": "insufficient_examples",
            "category": "documentation",
            "message": f"No examples found for skill with {code_features} parameters",
            "fix": "Add at least 2 usage examples to SKILL.md"
        })
    elif doc_examples < 2 and code_features > 3:
        issues.append({
            "severity": "LOW",
            "type": "insufficient_examples",
            "category": "documentation",
            "message": f"Only {doc_examples} examples for skill with {code_features} parameters",
            "fix": "Add more examples to cover different use cases"
        })

    return issues


def run_synthetic_tests(skill_dir: str, test_cases: List[Dict]) -> List[Dict]:
    """
    Execute generated test cases (placeholder for actual execution)
    """
    # This would actually run the tests
    # For now, return test definitions
    results = []

    for test in test_cases:
        results.append({
            "test": test["name"],
            "source": test["source"],
            "type": test["type"],
            "status": "pending",  # Would be "passed" or "failed" after execution
            "message": "Test defined but not executed"
        })

    return results


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python3 synthetic_tester.py <skill.md> <script1.py> [script2.py ...]")
        sys.exit(1)

    import json

    skill_md = sys.argv[1]
    script_paths = sys.argv[2:]

    test_cases, validation_issues = generate_synthetic_tests(skill_md, script_paths)

    result = {
        "test_cases": len(test_cases),
        "validation_issues": len(validation_issues),
        "tests": test_cases,
        "cross_validation": validation_issues
    }

    print(json.dumps(result, indent=2))
