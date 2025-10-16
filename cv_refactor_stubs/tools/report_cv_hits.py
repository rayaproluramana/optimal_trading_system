
import ast, pathlib, json
BANNED = {"cross_val_score","KFold","StratifiedKFold","GroupKFold","TimeSeriesSplit","train_test_split"}
def find_hits(path: pathlib.Path):
    try:
        src = path.read_text(encoding="utf-8", errors="ignore")
        tree = ast.parse(src)
    except Exception:
        return []
    hits = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and node.id in BANNED:
            hits.append((node.lineno, node.id))
        if isinstance(node, ast.Attribute) and node.attr in BANNED:
            hits.append((node.lineno, node.attr))
        if isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            for n in node.names:
                if n.name in BANNED:
                    hits.append((node.lineno, f"from {mod} import {n.name}"))
    return hits
def main():
    report = {}
    for p in pathlib.Path('.').rglob('*.py'):
        if any(part in {'.git','venv','.venv','site-packages','build','dist'} for part in p.parts):
            continue
        hits = find_hits(p)
        if hits:
            report[str(p)] = hits
    print(json.dumps(report, indent=2))
if __name__ == "__main__":
    main()
