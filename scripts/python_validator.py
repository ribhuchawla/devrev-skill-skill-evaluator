#!/usr/bin/env python3
"""
Python Script Validator for Skill Evaluator

Validates Python scripts for:
- Version compatibility checks
- Stdlib-only imports or graceful dependency handling
- JSON error output format
- Security (no hardcoded credentials)
- Error handling patterns
- Docstrings and complexity
"""

import ast
import re
import sys
from pathlib import Path
from typing import Dict, List, Any, Set


# Standard library modules (Python 3.8+)
STDLIB_MODULES = {
    "abc", "argparse", "ast", "asyncio", "base64", "bisect", "calendar",
    "collections", "contextlib", "copy", "csv", "datetime", "decimal",
    "difflib", "enum", "functools", "getpass", "glob", "hashlib", "heapq",
    "html", "http", "io", "itertools", "json", "logging", "math", "operator",
    "os", "pathlib", "pickle", "platform", "pprint", "queue", "random",
    "re", "secrets", "shutil", "socket", "ssl", "sqlite3", "statistics",
    "string", "subprocess", "sys", "tempfile", "textwrap", "threading",
    "time", "traceback", "typing", "unittest", "urllib", "uuid", "warnings",
    "webbrowser", "xml", "zipfile"
}

# Credential patterns to detect
CREDENTIAL_PATTERNS = [
    (r"(?i)(api[_-]?key|apikey)\s*=\s*['\"][a-zA-Z0-9_-]{20,}['\"]", "API Key"),
    (r"(?i)(secret|password|passwd|pwd)\s*=\s*['\"][^'\"]{8,}['\"]", "Password/Secret"),
    (r"(?i)(token|auth[_-]?token)\s*=\s*['\"][a-zA-Z0-9._-]{20,}['\"]", "Auth Token"),
    (r"(?i)Bearer\s+[a-zA-Z0-9._-]{20,}", "Bearer Token"),
    (r"(?i)aws[_-]?(access[_-]?key[_-]?id|secret[_-]?access[_-]?key)\s*=\s*['\"][A-Z0-9]{20,}['\"]", "AWS Key"),
    (r"(?i)(private[_-]?key|priv[_-]?key)\s*=\s*['\"]-----BEGIN", "Private Key"),
]


def validate_python_script(script_path: str) -> Dict[str, Any]:
    """
    Main validation function for Python scripts

    Returns:
        Dictionary with validation results for all checks
    """
    script_path = Path(script_path)

    if not script_path.exists():
        return {"error": f"Script not found: {script_path}"}

    try:
        with open(script_path, 'r', encoding='utf-8') as f:
            source_code = f.read()

        tree = ast.parse(source_code, filename=str(script_path))
    except SyntaxError as e:
        return {"error": f"Syntax error in script: {e}"}
    except Exception as e:
        return {"error": f"Failed to parse script: {e}"}

    results = {
        "script": str(script_path.name),
        "path": str(script_path),
        "checks": {}
    }

    # Run all validation checks
    results["checks"]["version_compatibility"] = check_version_compatibility(tree, source_code)
    results["checks"]["imports"] = validate_imports(tree)
    results["checks"]["error_handling"] = check_error_handling(tree, source_code)
    results["checks"]["credentials"] = scan_for_credentials(source_code)
    results["checks"]["env_vars"] = check_env_var_usage(tree)
    results["checks"]["docstrings"] = check_docstrings(tree)
    results["checks"]["complexity"] = analyze_complexity(tree)

    # Determine overall status
    issues = []
    for check_name, check_result in results["checks"].items():
        if check_result.get("status") == "failed":
            issues.append({
                "check": check_name,
                "severity": check_result.get("severity", "medium"),
                "message": check_result.get("message", "Check failed")
            })

    results["status"] = "passed" if not issues else "failed"
    results["issues"] = issues

    return results


def check_version_compatibility(tree: ast.AST, source_code: str) -> Dict[str, Any]:
    """
    Check if script validates Python version at startup
    """
    has_version_check = False

    # Look for sys.version_info checks
    for node in ast.walk(tree):
        if isinstance(node, ast.Compare):
            # Check if comparing sys.version_info
            if isinstance(node.left, ast.Attribute):
                if (hasattr(node.left.value, 'id') and
                    node.left.value.id == 'sys' and
                    node.left.attr == 'version_info'):
                    has_version_check = True
                    break

    if has_version_check:
        return {
            "status": "passed",
            "message": "Python version compatibility check found"
        }
    else:
        return {
            "status": "warning",
            "severity": "low",
            "message": "No Python version check found. Consider adding: if sys.version_info < (3, 8): raise RuntimeError('Python 3.8+ required')"
        }


def validate_imports(tree: ast.AST) -> Dict[str, Any]:
    """
    Validate that imports are stdlib-only or have graceful fallbacks
    """
    imports = []
    non_stdlib_imports = []
    graceful_imports = []

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                module_name = alias.name.split('.')[0]
                imports.append(module_name)

                if module_name not in STDLIB_MODULES:
                    non_stdlib_imports.append(module_name)

        elif isinstance(node, ast.ImportFrom):
            if node.module:
                module_name = node.module.split('.')[0]
                imports.append(module_name)

                if module_name not in STDLIB_MODULES:
                    non_stdlib_imports.append(module_name)

        # Check for try/except around imports
        elif isinstance(node, ast.Try):
            for child in ast.walk(node):
                if isinstance(child, ast.Import) or isinstance(child, ast.ImportFrom):
                    # This import has error handling
                    if isinstance(child, ast.Import):
                        for alias in child.names:
                            graceful_imports.append(alias.name)
                    elif child.module:
                        graceful_imports.append(child.module)

    # Check if non-stdlib imports have graceful fallbacks
    problematic_imports = [
        imp for imp in non_stdlib_imports
        if imp not in graceful_imports
    ]

    if problematic_imports:
        return {
            "status": "failed",
            "severity": "medium",
            "message": f"Non-stdlib imports without graceful fallback: {', '.join(set(problematic_imports))}",
            "fix": "Wrap imports in try/except and provide fallback or helpful error message"
        }
    elif non_stdlib_imports:
        return {
            "status": "passed",
            "message": f"Non-stdlib imports have graceful error handling: {', '.join(set(non_stdlib_imports))}"
        }
    else:
        return {
            "status": "passed",
            "message": "All imports are from standard library"
        }


def check_error_handling(tree: ast.AST, source_code: str) -> Dict[str, Any]:
    """
    Check for proper error handling patterns
    """
    has_try_except = False
    json_error_format_found = False

    # Look for try/except blocks
    for node in ast.walk(tree):
        if isinstance(node, ast.Try):
            has_try_except = True

    # Look for JSON error output pattern
    if re.search(r'\{["\']error["\']\s*:\s*True', source_code):
        json_error_format_found = True
    elif re.search(r'json\.dumps\([^)]*error[^)]*\)', source_code):
        json_error_format_found = True

    if not has_try_except:
        return {
            "status": "warning",
            "severity": "medium",
            "message": "No try/except blocks found. Consider adding error handling"
        }

    if has_try_except and not json_error_format_found:
        return {
            "status": "warning",
            "severity": "low",
            "message": "Error handling found but no JSON error format detected. Consider: {'error': True, 'message': '...'}"
        }

    return {
        "status": "passed",
        "message": "Proper error handling with JSON format"
    }


def scan_for_credentials(source_code: str) -> Dict[str, Any]:
    """
    Scan for hardcoded credentials, API keys, tokens
    """
    findings = []

    for pattern, cred_type in CREDENTIAL_PATTERNS:
        matches = re.finditer(pattern, source_code)
        for match in matches:
            line_num = source_code[:match.start()].count('\n') + 1
            findings.append({
                "type": cred_type,
                "line": line_num,
                "snippet": match.group(0)[:50] + "..."
            })

    if findings:
        return {
            "status": "failed",
            "severity": "critical",
            "message": f"Found {len(findings)} potential hardcoded credentials",
            "details": findings,
            "fix": "Use environment variables: os.getenv('API_KEY')"
        }

    return {
        "status": "passed",
        "message": "No hardcoded credentials detected"
    }


def check_env_var_usage(tree: ast.AST) -> Dict[str, Any]:
    """
    Check that secrets use environment variables, not CLI arguments
    """
    env_vars_used = []
    cli_args_for_secrets = []

    # Find all environment variable accesses
    for node in ast.walk(tree):
        # os.getenv() or os.environ[]
        if isinstance(node, ast.Call):
            if hasattr(node.func, 'attr') and node.func.attr in ['getenv', 'environ']:
                if node.args:
                    try:
                        var_name = ast.literal_eval(node.args[0])
                        env_vars_used.append(var_name)
                    except:
                        pass

        # Check argparse arguments that might be secrets
        if isinstance(node, ast.Call):
            if hasattr(node.func, 'attr') and node.func.attr == 'add_argument':
                if node.args:
                    try:
                        arg_name = ast.literal_eval(node.args[0])
                        # Check if argument name suggests it's a secret
                        if any(secret in arg_name.lower() for secret in
                               ['key', 'token', 'password', 'secret', 'pat', 'auth']):
                            cli_args_for_secrets.append(arg_name)
                    except:
                        pass

    if cli_args_for_secrets:
        return {
            "status": "failed",
            "severity": "high",
            "message": f"Sensitive data accepted as CLI arguments: {', '.join(cli_args_for_secrets)}",
            "fix": "Use environment variables instead of CLI args for secrets"
        }

    if env_vars_used:
        return {
            "status": "passed",
            "message": f"Properly using environment variables: {', '.join(env_vars_used[:3])}"
        }

    return {
        "status": "passed",
        "message": "No credential handling detected"
    }


def check_docstrings(tree: ast.AST) -> Dict[str, Any]:
    """
    Check for function docstrings
    """
    functions = []
    functions_with_docs = []

    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            functions.append(node.name)

            # Check if function has docstring
            if (ast.get_docstring(node)):
                functions_with_docs.append(node.name)

    if not functions:
        return {
            "status": "passed",
            "message": "No functions to document"
        }

    coverage = len(functions_with_docs) / len(functions) * 100 if functions else 100

    if coverage < 50:
        return {
            "status": "warning",
            "severity": "medium",
            "message": f"Only {coverage:.0f}% of functions have docstrings ({len(functions_with_docs)}/{len(functions)})",
            "fix": "Add docstrings to all functions describing purpose, args, returns, raises"
        }
    elif coverage < 100:
        return {
            "status": "warning",
            "severity": "low",
            "message": f"{coverage:.0f}% of functions documented ({len(functions_with_docs)}/{len(functions)})"
        }

    return {
        "status": "passed",
        "message": f"All {len(functions)} functions have docstrings"
    }


def analyze_complexity(tree: ast.AST) -> Dict[str, Any]:
    """
    Analyze cyclomatic complexity of functions
    """
    complex_functions = []

    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            complexity = calculate_complexity(node)

            if complexity > 10:  # McCabe threshold
                complex_functions.append({
                    "function": node.name,
                    "complexity": complexity
                })

    if complex_functions:
        return {
            "status": "warning",
            "severity": "medium",
            "message": f"Found {len(complex_functions)} functions with high complexity (>10)",
            "details": complex_functions[:5],  # Show top 5
            "fix": "Consider refactoring complex functions into smaller, simpler ones"
        }

    return {
        "status": "passed",
        "message": "All functions have acceptable complexity (≤10)"
    }


def calculate_complexity(node: ast.FunctionDef) -> int:
    """
    Calculate McCabe cyclomatic complexity
    """
    complexity = 1  # Base complexity

    for child in ast.walk(node):
        # Each decision point adds complexity
        if isinstance(child, (ast.If, ast.While, ast.For, ast.AsyncFor)):
            complexity += 1
        elif isinstance(child, ast.ExceptHandler):
            complexity += 1
        elif isinstance(child, ast.With):
            complexity += 1
        elif isinstance(child, ast.Assert):
            complexity += 1
        elif isinstance(child, ast.BoolOp):
            complexity += len(child.values) - 1

    return complexity


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 python_validator.py <script_path>")
        sys.exit(1)

    import json

    result = validate_python_script(sys.argv[1])
    print(json.dumps(result, indent=2))
