#!/usr/bin/env python3
"""
Security Scanner for Skill Evaluator

Scans for common security vulnerabilities:
- Hardcoded credentials (API keys, tokens, passwords)
- SQL injection vulnerabilities
- Command injection (unsafe subprocess calls)
- Path traversal attacks
- XSS in HTML/JS files
- Insecure deserialization (pickle with untrusted data)
- Unsafe eval/exec usage
"""

import re
import ast
import sys
from pathlib import Path
from typing import Dict, List, Any, Tuple


class SecurityScanner:
    """Comprehensive security scanner for skills"""

    # Credential detection patterns
    CREDENTIAL_PATTERNS = [
        (r"(?i)api[_-]?key\s*[=:]\s*['\"][a-zA-Z0-9_-]{20,}['\"]", "API Key", "critical"),
        (r"(?i)secret[_-]?key\s*[=:]\s*['\"][a-zA-Z0-9_-]{20,}['\"]", "Secret Key", "critical"),
        (r"(?i)(password|passwd|pwd)\s*[=:]\s*['\"][^'\"]{6,}['\"]", "Password", "critical"),
        (r"(?i)(token|auth[_-]?token)\s*[=:]\s*['\"][a-zA-Z0-9._-]{20,}['\"]", "Auth Token", "critical"),
        (r"Bearer\s+[a-zA-Z0-9._-]{20,}", "Bearer Token", "critical"),
        (r"(?i)aws[_-]?access[_-]?key[_-]?id\s*[=:]\s*['\"]AKI[A-Z0-9]{16}['\"]", "AWS Access Key", "critical"),
        (r"(?i)aws[_-]?secret[_-]?access[_-]?key\s*[=:]\s*['\"][a-zA-Z0-9/+]{40}['\"]", "AWS Secret", "critical"),
        (r"-----BEGIN (RSA |DSA )?PRIVATE KEY-----", "Private Key", "critical"),
        (r"(?i)devrev[_-]?pat\s*[=:]\s*['\"]don:identity:[^'\"]+['\"]", "DevRev PAT", "critical"),
    ]

    # Dangerous function patterns
    DANGEROUS_PATTERNS = [
        (r"\beval\s*\(", "eval() usage", "high", "Avoid eval() - can execute arbitrary code"),
        (r"\bexec\s*\(", "exec() usage", "high", "Avoid exec() - can execute arbitrary code"),
        (r"__import__\s*\(", "Dynamic import", "medium", "Dynamic imports can be dangerous"),
        (r"compile\s*\([^)]*input", "Compile with user input", "high", "Compiling user input is unsafe"),
    ]

    # SQL injection patterns
    SQL_INJECTION_PATTERNS = [
        (r'(execute|executemany)\s*\([^)]*%\s*[^)]*\)', "String formatting in SQL", "high"),
        (r'(execute|executemany)\s*\([^)]*\+\s*[^)]*\)', "String concatenation in SQL", "high"),
        (r'(execute|executemany)\s*\([^)]*f["\']', "f-string in SQL query", "high"),
    ]

    # Command injection patterns
    COMMAND_INJECTION_PATTERNS = [
        (r'subprocess\.(call|run|Popen)\([^)]*shell\s*=\s*True', "shell=True in subprocess", "high"),
        (r'os\.system\s*\(', "os.system() usage", "high"),
        (r'os\.popen\s*\(', "os.popen() usage", "high"),
    ]

    # Path traversal patterns
    PATH_TRAVERSAL_PATTERNS = [
        (r'open\s*\([^)]*\+\s*[^)]*\)', "Path concatenation with +", "medium"),
        (r'Path\s*\([^)]*\+\s*[^)]*\)', "Path concatenation", "medium"),
    ]

    # XSS patterns (for HTML/JS)
    XSS_PATTERNS = [
        (r'\.innerHTML\s*=\s*[^"\';]*(?!["\';\s])', "Unsafe innerHTML assignment", "high"),
        (r'document\.write\s*\([^)]*\+', "document.write with concatenation", "high"),
        (r'eval\s*\([^)]*\+', "eval with user input", "critical"),
        (r'\$\{[^}]*\}["\']?\s*\+', "Template literal concatenation", "medium"),
    ]

    def __init__(self):
        self.findings = []

    def scan_directory(self, skill_dir: str) -> Dict[str, Any]:
        """Scan entire skill directory for security issues"""
        skill_path = Path(skill_dir)
        self.findings = []

        # Scan all Python files (skip security_scanner.py to avoid false positives from pattern definitions)
        for py_file in skill_path.rglob("*.py"):
            if py_file.name != "security_scanner.py":
                self._scan_python_file(py_file)

        # Scan all HTML/JS files
        for html_file in skill_path.rglob("*.html"):
            self._scan_html_file(html_file)

        for js_file in skill_path.rglob("*.js"):
            self._scan_js_file(js_file)

        # Categorize by severity
        critical_issues = [f for f in self.findings if f["severity"] == "critical"]
        high_issues = [f for f in self.findings if f["severity"] == "high"]
        medium_issues = [f for f in self.findings if f["severity"] == "medium"]
        low_issues = [f for f in self.findings if f["severity"] == "low"]

        return {
            "total_issues": len(self.findings),
            "critical": len(critical_issues),
            "high": len(high_issues),
            "medium": len(medium_issues),
            "low": len(low_issues),
            "findings": self.findings,
            "status": self._determine_status(critical_issues, high_issues, medium_issues)
        }

    def _determine_status(self, critical, high, medium) -> str:
        """Determine overall security status"""
        if critical:
            return "BLOCKED"
        elif high:
            return "NEEDS_REVIEW"
        elif medium:
            return "WARNING"
        return "PASSED"

    def _scan_python_file(self, file_path: Path):
        """Scan Python file for security issues"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()

            # Scan for credentials
            self._scan_credentials(file_path, content)

            # Scan for dangerous functions
            self._scan_dangerous_functions(file_path, content)

            # Scan for SQL injection
            self._scan_sql_injection(file_path, content)

            # Scan for command injection
            self._scan_command_injection(file_path, content)

            # Scan for path traversal
            self._scan_path_traversal(file_path, content)

            # Scan for pickle usage
            self._scan_pickle_usage(file_path, content)

            # AST-based scans
            try:
                tree = ast.parse(content, filename=str(file_path))
                self._scan_ast_security(file_path, tree)
            except SyntaxError:
                pass  # Already reported by Python validator

        except Exception as e:
            self.findings.append({
                "file": str(file_path),
                "severity": "low",
                "type": "scan_error",
                "message": f"Failed to scan file: {e}"
            })

    def _scan_html_file(self, file_path: Path):
        """Scan HTML file for XSS vulnerabilities"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()

            self._scan_xss(file_path, content)

        except Exception as e:
            pass

    def _scan_js_file(self, file_path: Path):
        """Scan JavaScript file for security issues"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()

            self._scan_xss(file_path, content)
            self._scan_dangerous_js(file_path, content)

        except Exception as e:
            pass

    def _scan_credentials(self, file_path: Path, content: str):
        """Scan for hardcoded credentials"""
        for pattern, cred_type, severity in self.CREDENTIAL_PATTERNS:
            for match in re.finditer(pattern, content):
                line_num = content[:match.start()].count('\n') + 1
                self.findings.append({
                    "file": str(file_path),
                    "line": line_num,
                    "severity": severity,
                    "type": "hardcoded_credential",
                    "credential_type": cred_type,
                    "message": f"Hardcoded {cred_type} detected",
                    "snippet": match.group(0)[:60] + "...",
                    "fix": "Use environment variables: os.getenv('VAR_NAME')"
                })

    def _scan_dangerous_functions(self, file_path: Path, content: str):
        """Scan for dangerous function usage"""
        for pattern, desc, severity, fix in self.DANGEROUS_PATTERNS:
            for match in re.finditer(pattern, content):
                line_num = content[:match.start()].count('\n') + 1
                self.findings.append({
                    "file": str(file_path),
                    "line": line_num,
                    "severity": severity,
                    "type": "dangerous_function",
                    "message": f"{desc} - {fix}",
                    "snippet": self._get_line_context(content, match.start())
                })

    def _scan_sql_injection(self, file_path: Path, content: str):
        """Scan for SQL injection vulnerabilities"""
        for pattern, desc, severity in self.SQL_INJECTION_PATTERNS:
            for match in re.finditer(pattern, content):
                line_num = content[:match.start()].count('\n') + 1
                self.findings.append({
                    "file": str(file_path),
                    "line": line_num,
                    "severity": severity,
                    "type": "sql_injection",
                    "message": f"{desc} - use parameterized queries",
                    "snippet": self._get_line_context(content, match.start()),
                    "fix": "Use parameterized queries: cursor.execute('SELECT * FROM users WHERE id=?', (user_id,))"
                })

    def _scan_command_injection(self, file_path: Path, content: str):
        """Scan for command injection vulnerabilities"""
        for pattern, desc, severity in self.COMMAND_INJECTION_PATTERNS:
            for match in re.finditer(pattern, content):
                line_num = content[:match.start()].count('\n') + 1
                self.findings.append({
                    "file": str(file_path),
                    "line": line_num,
                    "severity": severity,
                    "type": "command_injection",
                    "message": f"{desc} - avoid shell=True or validate inputs carefully",
                    "snippet": self._get_line_context(content, match.start()),
                    "fix": "Use subprocess with list arguments and shell=False, or use shlex.quote() for user input"
                })

    def _scan_path_traversal(self, file_path: Path, content: str):
        """Scan for path traversal vulnerabilities"""
        for pattern, desc, severity in self.PATH_TRAVERSAL_PATTERNS:
            for match in re.finditer(pattern, content):
                line_num = content[:match.start()].count('\n') + 1
                self.findings.append({
                    "file": str(file_path),
                    "line": line_num,
                    "severity": severity,
                    "type": "path_traversal",
                    "message": f"{desc} - use Path.joinpath() or validate paths",
                    "snippet": self._get_line_context(content, match.start()),
                    "fix": "Use Path.joinpath() and validate with path.resolve().is_relative_to(base_path)"
                })

    def _scan_pickle_usage(self, file_path: Path, content: str):
        """Scan for insecure pickle usage"""
        if 'pickle.load' in content or 'pickle.loads' in content:
            # Check if it's loading from untrusted source
            if any(word in content for word in ['input(', 'request.', 'sys.stdin', 'open(']):
                lines = content.split('\n')
                for i, line in enumerate(lines):
                    if 'pickle.load' in line:
                        self.findings.append({
                            "file": str(file_path),
                            "line": i + 1,
                            "severity": "high",
                            "type": "insecure_deserialization",
                            "message": "pickle.load() with potentially untrusted data",
                            "snippet": line.strip(),
                            "fix": "Use JSON instead of pickle for untrusted data"
                        })

    def _scan_xss(self, file_path: Path, content: str):
        """Scan for XSS vulnerabilities in HTML/JS"""
        for pattern, desc, severity in self.XSS_PATTERNS:
            for match in re.finditer(pattern, content):
                line_num = content[:match.start()].count('\n') + 1
                self.findings.append({
                    "file": str(file_path),
                    "line": line_num,
                    "severity": severity,
                    "type": "xss",
                    "message": f"{desc} - sanitize user input",
                    "snippet": self._get_line_context(content, match.start()),
                    "fix": "Use textContent instead of innerHTML, or sanitize HTML with DOMPurify"
                })

    def _scan_dangerous_js(self, file_path: Path, content: str):
        """Scan for dangerous JavaScript patterns"""
        if 'eval(' in content:
            lines = content.split('\n')
            for i, line in enumerate(lines):
                if 'eval(' in line:
                    self.findings.append({
                        "file": str(file_path),
                        "line": i + 1,
                        "severity": "high",
                        "type": "dangerous_function",
                        "message": "eval() usage in JavaScript - can execute arbitrary code",
                        "snippet": line.strip()[:60] + "...",
                        "fix": "Avoid eval() - use safer alternatives like JSON.parse()"
                    })

    def _scan_ast_security(self, file_path: Path, tree: ast.AST):
        """AST-based security scanning"""
        # Check for subprocess with user input
        for node in ast.walk(tree):
            # Look for subprocess calls with shell=True
            if isinstance(node, ast.Call):
                if hasattr(node.func, 'attr'):
                    # subprocess.call/run/Popen
                    if node.func.attr in ['call', 'run', 'Popen']:
                        # Check for shell=True in keywords
                        for keyword in node.keywords:
                            if keyword.arg == 'shell':
                                if isinstance(keyword.value, ast.Constant) and keyword.value.value == True:
                                    self.findings.append({
                                        "file": str(file_path),
                                        "line": node.lineno,
                                        "severity": "high",
                                        "type": "command_injection",
                                        "message": "subprocess with shell=True detected",
                                        "fix": "Set shell=False and pass command as list"
                                    })

    def _get_line_context(self, content: str, pos: int, context_lines: int = 0) -> str:
        """Get the line containing position with optional context"""
        lines = content[:pos].split('\n')
        line_num = len(lines)
        all_lines = content.split('\n')

        start = max(0, line_num - 1 - context_lines)
        end = min(len(all_lines), line_num + context_lines)

        return '\n'.join(all_lines[start:end]).strip()[:100] + "..."


def security_audit(skill_dir: str) -> Dict[str, Any]:
    """
    Main entry point for security auditing

    Args:
        skill_dir: Path to skill directory to audit

    Returns:
        Dictionary with security audit results
    """
    scanner = SecurityScanner()
    return scanner.scan_directory(skill_dir)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 security_scanner.py <skill_directory>")
        sys.exit(1)

    import json

    result = security_audit(sys.argv[1])
    print(json.dumps(result, indent=2))
