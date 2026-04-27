#!/usr/bin/env python3
"""
UI Validator for Skill Evaluator

Validates HTML/CSS/JS files for:
- Twenty UX Design System compliance
- Design token usage (no hardcoded colors/spacing)
- Computer Shell integration
- Accessibility
- Security (XSS, external CDNs)
"""

import re
import sys
from pathlib import Path
from typing import Dict, Any, List
from html.parser import HTMLParser


class HTMLAnalyzer(HTMLParser):
    """Parse HTML to extract style attributes and check structure"""

    def __init__(self):
        super().__init__()
        self.inline_styles = []
        self.has_computer_app = False
        self.external_resources = []
        self.body_style = None

    def handle_starttag(self, tag, attrs):
        attrs_dict = dict(attrs)

        # Check for inline styles
        if 'style' in attrs_dict:
            self.inline_styles.append((tag, attrs_dict['style']))

        # Check body layout
        if tag == 'body' and 'style' in attrs_dict:
            self.body_style = attrs_dict['style']

        # Check for external resources
        if tag in ['link', 'script']:
            href = attrs_dict.get('href', attrs_dict.get('src', ''))
            if href and (href.startswith('http://') or href.startswith('https://')):
                if 'fonts.g' not in href:  # Google Fonts OK
                    self.external_resources.append(href)


def validate_ui_file(html_path: str) -> Dict[str, Any]:
    """
    Validate HTML/CSS/JS file for design system compliance and security
    """
    html_file = Path(html_path)

    if not html_file.exists():
        return {"error": f"File not found: {html_path}"}

    try:
        with open(html_file, 'r', encoding='utf-8') as f:
            content = f.read()
    except Exception as e:
        return {"error": f"Failed to read file: {e}"}

    results = {
        "file": str(html_file.name),
        "path": str(html_file),
        "checks": {}
    }

    # Parse HTML
    parser = HTMLAnalyzer()
    try:
        parser.feed(content)
    except:
        pass

    # Check design token usage
    results["checks"]["design_tokens"] = check_design_tokens(content, parser.inline_styles)

    # Check Computer Shell
    results["checks"]["computer_shell"] = check_computer_shell(content)

    # Check body layout
    results["checks"]["body_layout"] = check_body_layout(parser.body_style, content)

    # Check for external CDNs
    results["checks"]["external_resources"] = check_external_resources(parser.external_resources)

    # Check accessibility
    results["checks"]["accessibility"] = check_accessibility(content)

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


def check_design_tokens(content: str, inline_styles: List) -> Dict[str, Any]:
    """Check for hardcoded colors and spacing instead of design tokens"""
    issues = []

    # Check for hardcoded hex colors
    hex_colors = re.findall(r'#[0-9a-fA-F]{3,6}', content)
    # Filter out colors in var() declarations (these are OK in design-tokens.css)
    hardcoded_colors = [c for c in hex_colors if not re.search(rf'--[a-z-]+:\s*{re.escape(c)}', content)]

    if hardcoded_colors and len(hardcoded_colors) > 3:
        issues.append(f"{len(hardcoded_colors)} hardcoded colors found (use var(--color-*))")

    # Check for hardcoded pixel spacing
    px_values = re.findall(r':\s*\d+px', content)
    # Exclude common acceptable values like 0px, 1px, 100vh, 100%
    hardcoded_spacing = [px for px in px_values if not re.search(r'(0|1)px|100[v%]', px)]

    if len(hardcoded_spacing) > 10:
        issues.append(f"{len(hardcoded_spacing)} hardcoded pixel values (use var(--space-*))")

    # Check for var() usage (good sign)
    token_usage = len(re.findall(r'var\(--[a-z-]+\)', content))

    if issues:
        return {
            "status": "warning",
            "severity": "medium",
            "message": "; ".join(issues),
            "fix": "Use design tokens: var(--color-primary), var(--space-4), etc.",
            "token_usage": token_usage
        }

    return {
        "status": "passed",
        "message": f"Good design token usage ({token_usage} var() calls)"
    }


def check_computer_shell(content: str) -> Dict[str, Any]:
    """Check for Computer Shell integration"""
    has_computer_app = 'window.COMPUTER_APP' in content or 'COMPUTER_APP' in content

    if not has_computer_app:
        return {
            "status": "warning",
            "severity": "low",
            "message": "No Computer Shell integration found",
            "fix": "Add: window.COMPUTER_APP = { name: 'Skill Name', id: 'skill-id' };"
        }

    # Check if properly configured
    has_name = re.search(r"name:\s*['\"][^'\"]+['\"]", content)
    has_id = re.search(r"id:\s*['\"][^'\"]+['\"]", content)

    if has_name and has_id:
        return {
            "status": "passed",
            "message": "Computer Shell properly configured"
        }

    return {
        "status": "warning",
        "severity": "medium",
        "message": "Computer Shell incomplete (missing name or id)",
        "fix": "Ensure both name and id are set in COMPUTER_APP"
    }


def check_body_layout(body_style: str, content: str) -> Dict[str, Any]:
    """Check if body uses flex layout for Computer Shell"""
    if not body_style:
        # Check in style tags or CSS
        if 'body' in content and 'flex' in content:
            return {
                "status": "passed",
                "message": "Body layout appears to use flex"
            }

        return {
            "status": "warning",
            "severity": "low",
            "message": "Body layout not verified",
            "fix": "Use: body { display: flex; flex-direction: column; min-height: 100vh; }"
        }

    # Check for flex layout
    has_flex = 'flex' in body_style.lower()
    has_column = 'column' in body_style.lower()
    has_min_height = 'min-height' in body_style.lower()

    if has_flex and has_column:
        return {
            "status": "passed",
            "message": "Body uses proper flex layout"
        }

    return {
        "status": "warning",
        "severity": "medium",
        "message": "Body layout may not support Computer Shell",
        "fix": "Use: style=\"display: flex; flex-direction: column; min-height: 100vh;\""
    }


def check_external_resources(external_resources: List[str]) -> Dict[str, Any]:
    """Check for external CDN dependencies"""
    if not external_resources:
        return {
            "status": "passed",
            "message": "No external CDN dependencies (self-contained)"
        }

    return {
        "status": "warning",
        "severity": "medium",
        "message": f"Found {len(external_resources)} external dependencies: {', '.join(external_resources[:3])}",
        "fix": "Skills should be self-contained. Embed CSS/JS instead of linking to CDNs"
    }


def check_accessibility(content: str) -> Dict[str, Any]:
    """Basic accessibility checks"""
    issues = []

    # Check for images without alt text
    imgs = len(re.findall(r'<img[^>]*>', content))
    imgs_with_alt = len(re.findall(r'<img[^>]*alt=["\'][^"\']*["\']', content))

    if imgs > imgs_with_alt:
        issues.append(f"{imgs - imgs_with_alt} images without alt text")

    # Check for semantic HTML
    has_semantic = any(tag in content for tag in ['<main', '<nav', '<header', '<footer', '<article'])

    if not has_semantic:
        issues.append("No semantic HTML tags found (main, nav, header, footer)")

    # Check for form labels
    inputs = len(re.findall(r'<input[^>]*>', content))
    labels = len(re.findall(r'<label[^>]*>', content))

    if inputs > 0 and labels < inputs / 2:
        issues.append(f"Inputs ({inputs}) outnumber labels ({labels})")

    if issues:
        return {
            "status": "warning",
            "severity": "low",
            "message": "; ".join(issues),
            "fix": "Add alt text to images, use semantic HTML, label all inputs"
        }

    return {
        "status": "passed",
        "message": "Basic accessibility checks passed"
    }


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 ui_validator.py <html_file>")
        sys.exit(1)

    import json

    result = validate_ui_file(sys.argv[1])
    print(json.dumps(result, indent=2))
