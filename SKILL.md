---
name: skill-evaluator
version: 1.0.0
description: >
  Comprehensive validation framework for agent skills before publishing to CSMs.
  Validates Python scripts, UI files, security, metadata, versioning, and runs
  synthetic tests with documentation drift detection.
---

# Skill Evaluator

## Path Resolution
`SKILL_DIR` resolves to the skill-evaluator directory:
`/Users/ribhu/Documents/Work/Ribhu's Computer/skills-repo/skills/skill-evaluator`

## Description
Skill Evaluator is a comprehensive validation framework that ensures skills are production-ready before publishing to CSMs (Customer Success Managers). It validates Python scripts, UI files, security vulnerabilities, metadata completeness, versioning, and generates synthetic tests from both documentation AND code analysis to detect documentation drift.

**Key Innovation**: Dual-source test generation with cross-validation catches when code changes but documentation doesn't update, preventing outdated examples and missing parameters.

## When to Use
- **Before publishing**: Validate any skill before releasing to CSMs
- **After code changes**: Re-validate after modifying scripts or UI to catch documentation drift
- **Continuous Integration**: Integrate into CI/CD pipeline for automated validation
- **Quality Assurance**: Ensure consistent quality and security across all skills
- **Documentation Review**: Detect when SKILL.md becomes outdated relative to actual code

## Validation Categories

### 1. Python Script Validation
Analyzes Python scripts for:
- ✓ Python version compatibility checks
- ✓ Stdlib-only imports or graceful dependency handling
- ✓ JSON error format compliance: `{"error": true, "message": "..."}`
- ✓ Security: No hardcoded credentials (API keys, tokens, passwords)
- ✓ Error handling: Try/except with meaningful messages
- ✓ Rate limiting and retry logic patterns
- ✓ Docstrings coverage (target: >80%)
- ✓ Cyclomatic complexity (McCabe < 10)
- ✓ Environment variable usage (not CLI args for secrets)

### 2. UI Validation (Twenty UX Design System)
Validates HTML/CSS/JS files for:
- ✓ **Design token usage**: All colors use `var(--color-*)`, spacing uses `var(--space-*)`
- ✓ **Typography tokens**: Font sizes use `var(--font-size-*)` tokens
- ✓ **Computer Shell integration**: `window.COMPUTER_APP = { name: ..., id: ... }`
- ✓ **Body layout**: `display: flex; flex-direction: column; min-height: 100vh;`
- ✓ **Component classes**: `.btn-primary`, `.input`, `.card`, `.table`, etc.
- ✓ **Self-contained**: No external CDN dependencies (except Google Fonts)
- ✓ **Accessibility**: Alt text, semantic HTML, form labels
- ✓ **XSS protection**: No unsafe innerHTML, document.write, eval()

### 3. Security Audit
Comprehensive security scanning:
- ✓ **Credential leak detection**: API keys, tokens, passwords, private keys, DevRev PATs
- ✓ **SQL injection**: Unsafe query construction with string formatting
- ✓ **Command injection**: `subprocess` with `shell=True`, `os.system()`, `os.popen()`
- ✓ **Path traversal**: Unsafe file path concatenation
- ✓ **XSS vulnerabilities**: Unsafe innerHTML, document.write, eval()
- ✓ **Dangerous functions**: eval(), exec(), compile() with user input
- ✓ **Insecure deserialization**: pickle.load() with untrusted data
- ✓ **File permissions**: Secure vault storage (700/600)

### 4. Metadata Validation
Validates SKILL.md completeness:
- ✓ **YAML frontmatter**: name, version, description
- ✓ **Required sections**: Path Resolution, Description, When to Use, Run Instructions, Examples
- ✓ **Semantic versioning**: MAJOR.MINOR.PATCH format
- ✓ **Example coverage**: At least 2 code examples
- ✓ **Documentation clarity**: Readability and completeness

### 5. Versioning Check
Ensures proper version management:
- ✓ **Version format**: Semantic versioning (e.g., 1.2.3)
- ✓ **Version bump**: Validates version increased from published version
- ✓ **Changelog**: Version history section with current version documented
- ✓ **Breaking changes**: Detects when MAJOR version bump needed

### 6. Synthetic Testing & Cross-Validation (KEY FEATURE)

**Dual-Source Test Generation:**

1. **Documentation-Based Tests**: Generated from SKILL.md examples and parameters
2. **Code-Based Tests**: Extracted from actual Python scripts using AST analysis
   - CLI arguments (argparse)
   - Environment variables (os.getenv)
   - Error handlers (try/except branches)
   - API endpoints (string literals)

3. **Cross-Validation** (Solves Documentation Drift):
   - **Undocumented parameters**: Script accepts params not in SKILL.md
   - **Phantom parameters**: SKILL.md documents params that don't exist
   - **Undocumented errors**: Script handles errors not documented
   - **Insufficient examples**: Too few examples for feature count

**Why This Matters:** If you update a script and add new parameters but forget to update SKILL.md, the evaluator will flag it as HIGH severity "documentation drift" and generate tests for the undocumented functionality anyway.

## Run Instructions

### Command Line Parameters

```bash
python3 evaluator.py skill_dir [--published-version VERSION] [--output PATH]
```

**Parameters:**
- `skill_dir` (required): Path to the skill directory to validate
- `--published-version` (optional): Version to compare against for version bump validation
- `--output` (optional): Custom path for evaluation_results.json output file

**Error Handling:**
- Raises `SyntaxError` if SKILL.md has invalid YAML frontmatter
- Raises `Exception` for file system errors or invalid paths

### Basic Usage
```bash
cd /Users/ribhu/Documents/Work/Ribhu's\ Computer/skills-repo/skills/skill-evaluator/scripts
python3 evaluator.py /path/to/skill-to-validate
```

### With Version Comparison
```bash
python3 evaluator.py /path/to/skill-name --published-version 1.0.0
```

### Custom Output Location
```bash
python3 evaluator.py /path/to/skill-name --output /path/to/results.json
```

## Status Levels

| Status | Meaning | Exit Code | Action |
|--------|---------|-----------|--------|
| **READY** | All checks passed, no critical/high issues | 0 | ✅ Safe to publish |
| **WARNING** | Minor/medium issues (≤3), low severity | 1 | ⚠️ Review recommended |
| **NEEDS_REVIEW** | High severity issues found | 1 | 🔍 Must review before publishing |
| **BLOCKED** | Critical security issues, missing SKILL.md | 1 | 🚫 Cannot publish until fixed |

## Examples

### Example 1: Validate PAT Manager
```bash
cd /Users/ribhu/Documents/Work/Ribhu's\ Computer/skills-repo/skills/skill-evaluator/scripts
python3 evaluator.py ../../pat-manager

# Output:
# 🔍 Evaluating skill: pat-manager
# 📂 Path: ../../pat-manager
#
# 📋 Validating metadata (SKILL.md)...
#    Status: FAILED
#
# 🐍 Validating Python scripts...
#    Found 3 Python files
#    - pat_manager.py... PASSED
#
# 🔒 Running security audit...
#    Status: NEEDS_REVIEW
#    Issues: 3 total (0 critical, 3 high, 0 medium)
#
# 🧪 Generating synthetic tests and cross-validating...
#    Generated 9 test cases
#    Found 3 cross-validation issues
#    ⚠️  [HIGH] Script accepts 6 parameters not documented in SKILL.md
#
# ============================================================
# Overall Status: NEEDS_REVIEW
# ============================================================
#
# 📊 Full results saved to: ../../pat-manager/evaluation_results.json
```

### Example 2: Validate with Version Check
```bash
python3 evaluator.py ../../agent-builder --published-version 1.0.0

# Validates that:
# - Current version (e.g., 1.1.0) is properly bumped
# - Changelog documents the new version
# - Breaking changes warrant MAJOR version bump
```

### Example 3: CI/CD Integration
```bash
#!/bin/bash
# In GitHub Actions or CI/CD pipeline

for skill in skills/*/; do
  echo "Validating $skill..."
  python3 skills/skill-evaluator/scripts/evaluator.py "$skill" || exit 1
done

echo "✅ All skills validated successfully"
```

## Output

### JSON Results (`evaluation_results.json`)
```json
{
  "skill": "pat-manager",
  "path": "/path/to/pat-manager",
  "timestamp": "2026-03-31T15:34:00.123Z",
  "overall_status": "NEEDS_REVIEW",
  "validations": {
    "metadata": { "status": "failed", "checks": {...} },
    "python": [...],
    "ui": [...],
    "security": { "total_issues": 3, "critical": 0, "high": 3, ... },
    "versioning": {...},
    "cross_validation": [
      {
        "severity": "HIGH",
        "type": "documentation_drift",
        "message": "Script accepts 6 parameters not documented in SKILL.md",
        "details": ["--org-slug", "--format", "--list", ...]
      }
    ],
    "test_cases": [...]
  }
}
```

### Console Output
- Colored status indicators (✅ ⚠️ 🔍 🚫)
- Progress updates for each validation stage
- Summary with key metrics
- Top 3 cross-validation issues highlighted
- Exit code: 0 (READY) or 1 (other statuses)

## Next Steps

After running the evaluator:

1. **READY Status**: ✅ Proceed with publishing to CSMs
2. **WARNING Status**:
   - Review findings in `evaluation_results.json`
   - Fix minor issues
   - Re-run evaluator
3. **NEEDS_REVIEW Status**:
   - Fix all HIGH severity issues:
     - Update SKILL.md for undocumented parameters
     - Document error handling
     - Add missing examples
     - Fix XSS vulnerabilities
   - Re-validate until READY
4. **BLOCKED Status**:
   - Fix CRITICAL issues immediately:
     - Remove hardcoded credentials
     - Fix SKILL.md (add frontmatter, version)
     - Fix security vulnerabilities
   - Cannot publish until READY

## Requirements

- **Python 3.8+**
- **Standard library only** (no external dependencies required)
- Skills must follow standard structure:
  ```
  skill-name/
  ├── SKILL.md               # Required
  ├── scripts/               # Python implementations
  │   └── *.py
  ├── templates/             # HTML UI (optional)
  │   └── *.html
  └── static/                # CSS/JS assets (optional)
      ├── design-tokens.css
      └── components.css
  ```

## Documentation Drift Detection Example

**Scenario**: You update `pat_manager.py` to add a new `--export` flag but forget to update SKILL.md.

**Without Skill Evaluator**: Users try to use the skill, miss the new feature, examples become outdated.

**With Skill Evaluator**:
```
🧪 Generating synthetic tests and cross-validating...
   Found 1 cross-validation issue
   ⚠️  [HIGH] Script accepts 1 parameter not documented: --export

Status: NEEDS_REVIEW
Fix: Update SKILL.md to document the --export parameter
```

Evaluator detects the drift, flags it, and generates tests for `--export` even though it's not documented.

## Version History

### v1.0.0 (2026-03-31)
- Initial release
- Python validation (security, quality, complexity)
- UI validation (Twenty UX Design System compliance)
- Security audit (credentials, injection, XSS)
- Metadata validation (SKILL.md completeness)
- Versioning checks (semantic versioning, changelog)
- **Synthetic test generation with dual-source approach**
- **Cross-validation for documentation drift detection**
- JSON output and console reporting
- Exit codes for CI/CD integration
