#!/usr/bin/env python3
"""
PIT Join Audit Tool
===================

Pure-Python static analysis to replace Windows grep dependency.
Disallows direct use of pandas.merge_asof and requires perform_pit_join with safe args.
"""

import pathlib
import ast
import sys

# Flags:
# - Disallow direct use of pandas.merge_asof
# - Require perform_pit_join(..., direction="backward", allow_exact_matches=False)

BANNED_CALLS = {("pandas", "merge_asof"), ("pd", "merge_asof"), (None, "merge_asof")}
OK_FN = "perform_pit_join"


def find_banned_calls(tree):
    """Find banned merge_asof calls."""
    hits = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            base = getattr(node.func.value, "id", None)
            if (base, node.func.attr) in BANNED_CALLS:
                hits.append((node.lineno, f"{base}.{node.func.attr}"))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if (None, node.func.id) in BANNED_CALLS:
                hits.append((node.lineno, node.func.id))
    return hits


def check_pit_calls(tree):
    """Check perform_pit_join calls for unsafe arguments."""
    problems = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and (
            (isinstance(node.func, ast.Name) and node.func.id == OK_FN) or
            (isinstance(node.func, ast.Attribute) and node.func.attr == OK_FN)
        ):
            kwargs = {getattr(k, "arg", None): v for k, v in zip(node.keywords, [kw.value for kw in node.keywords])}
            
            # direction must be "backward" and allow_exact_matches must be False (or absent, default False)
            dir_ok = (
                ("direction" in kwargs and getattr(kwargs["direction"], "value", None) == "backward") or 
                ("direction" not in kwargs)
            )
            aem = kwargs.get("allow_exact_matches")
            aem_ok = (aem is None) or (getattr(aem, "value", None) is False)
            
            if not (dir_ok and aem_ok):
                problems.append((node.lineno, "perform_pit_join with unsafe args"))
    return problems


def main():
    """Main entry point."""
    root = pathlib.Path(".")
    bad = []
    
    for p in root.rglob("*.py"):
        # Skip common directories and utility files
        if any(seg in p.parts for seg in (".git", "venv", ".venv", "build", "dist", "site-packages", "__pycache__")):
            continue
        
        # Skip the utility file itself
        if "pit_join_utility.py" in str(p):
            continue
            
        try:
            src = p.read_text(encoding="utf-8")
            tree = ast.parse(src)
        except Exception:
            continue
            
        # Check for banned calls
        bad += [(str(p), ln, msg) for ln, msg in find_banned_calls(tree)]
        bad += [(str(p), ln, msg) for ln, msg in check_pit_calls(tree)]
    
    if bad:
        print("PIT AUDIT FAIL:")
        for f, ln, msg in bad:
            print(f"  {f}:{ln}: {msg}")
        sys.exit(2)
    
    print("PIT AUDIT OK")


if __name__ == "__main__":
    main()
