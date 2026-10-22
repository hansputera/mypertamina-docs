#!/usr/bin/env bash
# Lint + bundle the split OpenAPI spec, then assert inventory/spec parity.
set -euo pipefail
PROJECT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT"

SPEC="openapi/openapi.yaml"
RUN="npx -y @redocly/cli@latest"

if [[ ! -f "$SPEC" ]]; then
  echo "FAIL: $SPEC missing" >&2
  exit 1
fi

echo "== lint =="
$RUN lint "$SPEC" --format stylish

echo "== bundle =="
mkdir -p dist
$RUN bundle "$SPEC" -o dist/openapi.bundled.yaml
$RUN lint dist/openapi.bundled.yaml --format stylish

echo "== coverage assertions =="
python3 - <<'PY'
import csv, os, sys, glob
from collections import defaultdict

fails = []
ops = {}

def load_yaml(p):
    try:
        import yaml
    except ImportError:
        return None
    with open(p) as f:
        return yaml.safe_load(f)

# operationIds and provenance markers from the source specs
for p in sorted(glob.glob("openapi/openapi.yaml") + glob.glob("openapi/paths/*.yaml")):
    doc = load_yaml(p)
    if doc is None:
        sys.exit("PyYAML required for assertions: pip install pyyaml")

    def walk(node, path=""):
        if not isinstance(node, dict):
            return
        for method in ("get", "post", "put", "patch", "delete", "head", "options"):
            op = node.get(method)
            if isinstance(op, dict):
                oid = op.get("operationId")
                key = f"{p}:{path}:{method}"
                if not oid:
                    fails.append(f"{key}: missing operationId")
                else:
                    ops[oid] = (p, key, op)
        for k, v in node.items():
            if isinstance(v, dict):
                walk(v, path + "/" + str(k))

    walk(doc)

for oid, (p, key, op) in ops.items():
    if not op.get("x-evidence"):
        fails.append(f"{oid}: missing x-evidence")
    conf = op.get("x-confidence")
    if conf not in {"observed", "inferred", "unknown"}:
        fails.append(f"{oid}: x-confidence must be observed|inferred|unknown, got {conf!r}")

# inventory parity
rows = list(csv.DictReader(open("inventory/endpoints.csv"))) if os.path.exists("inventory/endpoints.csv") else []
src_index = defaultdict(list)
for oid, (_, _, op) in ops.items():
    src_index[op.get("x-source")].append(oid)
    for v in (op.get("x-variants") or []):
        src_index[v.get("x-source")].append(oid)

mapped = 0
for r in rows:
    if not r.get("domain"):
        continue
    src = f"{r['interface_fqcn'].replace('N5.', '')}#{r['java_method']}"
    hit = src_index.get(src, [])
    if len(hit) != 1:
        fails.append(f"inventory row {r['domain']} {r['method']} {r['path']}: {len(hit)} matching operations")
    else:
        mapped += 1

# host parity
unresolved = open("inventory/unresolved.md").read() if os.path.exists("inventory/unresolved.md") else ""
servers = ""
for p in glob.glob("openapi/*.yaml"):
    servers += open(p).read()
for r in (csv.DictReader(open("inventory/hosts.csv")) if os.path.exists("inventory/hosts.csv") else []):
    h = (r.get("host") or "").strip()
    if h and h not in servers and h not in unresolved:
        fails.append(f"host {h}: not in servers, paths, or unresolved.md")

print(f"operations: {len(ops)}, inventory rows mapped: {mapped}/{len(rows)}")
if fails:
    print("\nFAILURES:", file=sys.stderr)
    for f in fails:
        print(" -", f, file=sys.stderr)
    sys.exit(1)
print("coverage assertions: OK")
PY
