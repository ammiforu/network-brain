#!/usr/bin/env python3
"""
Network Brain - Syntax and structure tests
Run with: python3 tests.py
"""

import ast
import os

def check_syntax(filepath):
    """Check if a Python file has valid syntax."""
    try:
        with open(filepath) as f:
            ast.parse(f.read())
        return True
    except SyntaxError as e:
        print(f"  ✗ Syntax error in {filepath}: {e}")
        return False

def test_all_modules():
    """Test all Python modules have valid syntax."""
    src_dir = os.path.join(os.path.dirname(__file__), "src")
    
    modules = [
        "models.py",
        "db.py",
        "discovery.py",
        "monitor.py",
        "analyzer.py",
        "llm.py",
        "cli.py",
        "web.py",
        "__init__.py",
        "__main__.py"
    ]
    
    all_ok = True
    print("Checking Python syntax...")
    
    for module in modules:
        filepath = os.path.join(src_dir, module)
        if os.path.exists(filepath):
            if check_syntax(filepath):
                print(f"  ✓ {module}")
            else:
                all_ok = False
        else:
            print(f"  - {module} (not found)")
    
    return all_ok

def test_templates():
    """Check templates exist."""
    template_dir = os.path.join(os.path.dirname(__file__), "templates")
    templates = ["index.html", "devices.html", "events.html", "stats.html", "query.html"]
    
    print("\nChecking templates...")
    for template in templates:
        filepath = os.path.join(template_dir, template)
        if os.path.exists(filepath):
            print(f"  ✓ {template}")
        else:
            print(f"  ✗ {template} (missing)")
            return False
    return True

def test_static():
    """Check static files exist."""
    static_dir = os.path.join(os.path.dirname(__file__), "static")
    static_files = ["style.css"]
    
    print("\nChecking static files...")
    for static_file in static_files:
        filepath = os.path.join(static_dir, static_file)
        if os.path.exists(filepath):
            print(f"  ✓ {static_file}")
        else:
            print(f"  ✗ {static_file} (missing)")
            return False
    return True

def main():
    """Run all tests."""
    print("=" * 50)
    print("Network Brain - Build Verification")
    print("=" * 50 + "\n")
    
    results = []
    results.append(test_all_modules())
    results.append(test_templates())
    results.append(test_static())
    
    print("\n" + "=" * 50)
    if all(results):
        print("✓ All checks passed!")
        print("\nTo run Network Brain:")
        print("  1. Install dependencies: pip install -r requirements.txt")
        print("  2. Install Ollama (optional for NLP): curl -fsSL https://ollama.com/install.sh | sh")
        print("  3. Run CLI: python3 -m src")
        print("  4. Run web: python3 -m src web")
    else:
        print("✗ Some checks failed")
    print("=" * 50)

if __name__ == "__main__":
    main()
