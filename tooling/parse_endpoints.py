#!/usr/bin/env python3
"""Extract Retrofit endpoints from the obfuscated jadx dump.

Retrofit annotation classes are R8-renamed into package `Ok`:
  Ok.f = @GET, Ok.o = @POST, Ok.p = @PUT, Ok.a = @Body, Ok.s = @Path, Ok.t = @Query
The mapping is inferred from annotation element shapes and cross-checked by
placeholder/parameter correlation; see inventory/annotation-map.md.
"""
import json
import os
import re
import sys
from collections import Counter, defaultdict

SRC = sys.argv[1] if len(sys.argv) > 1 else "work/jadx/sources"

METHOD_RE = re.compile(
    r'@Ok\.(\w+)\("([^"]*)"\)\s*\n\s*(?://[^\n]*\n\s*)*Object\s+(\w+)\(([^;]*?)\);',
    re.S,
)
PARAM_RE = re.compile(r'@Ok\.(\w+)(?:\("([^"]*)"\))?\s+([^,]+?)\s+(\w+)\s*(?=,|$)')
CONT_RE = re.compile(r'Hj\.c<\?\s*super\s+([\w.]+)>')

files = []
for root, _, names in os.walk(SRC):
    for n in names:
        if n.endswith(".java"):
            p = os.path.join(root, n)
            with open(p, encoding="utf-8", errors="replace") as f:
                txt = f.read()
            if "@Ok." in txt:
                files.append((p, txt))

methods = []
ann_stats = defaultdict(Counter)
for path, txt in files:
    iface = re.search(r'public interface (\w+)', txt)
    iface = iface.group(1) if iface else os.path.basename(path)[:-5]
    for m in METHOD_RE.finditer(txt):
        verb_ann, literal, jname, params = m.groups()
        params = " ".join(params.split())
        cont = CONT_RE.search(params)
        dto = cont.group(1).split(".")[-1] if cont else None
        req_params = []
        for pm in PARAM_RE.finditer(params):
            pann, plit, ptype, pname = pm.groups()
            if "Hj.c<" in ptype:
                continue
            req_params.append({"ann": pann, "name": plit, "type": " ".join(ptype.split()), "var": pname})
            ann_stats[pann][ " ".join(ptype.split()) ] += 1
        ann_stats["method:" + verb_ann][literal] += 1
        # which path placeholders are satisfied by which param annotation
        placeholders = re.findall(r"\{([^}]+)\}", literal)
        methods.append({
            "interface": iface,
            "file": path,
            "method": jname,
            "verb_ann": verb_ann,
            "path": literal,
            "params": req_params,
            "dto": dto,
            "placeholders": placeholders,
        })

print(f"interfaces: {len({m['interface'] for m in methods})}")
print(f"methods: {len(methods)}")
print("\n== method annotations ==")
for k, v in sorted(ann_stats.items()):
    if k.startswith("method:"):
        print(f"  {k[7:]}: {len(v)} methods")
print("\n== parameter annotations (type samples) ==")
for k, v in sorted(ann_stats.items()):
    if not k.startswith("method:"):
        top = ", ".join(f"{t}x{c}" for t, c in v.most_common(4))
        print(f"  {k}: {sum(v.values())} params | {top}")

print("\n== placeholder satisfaction ==")
# for each param annotation, does its literal appear as a placeholder in the path?
for m in methods:
    for p in m["params"]:
        if p["name"] and p["name"] in m["placeholders"]:
            ann_stats["PLACEHOLDER:" + p["ann"]]["hit"] += 1
        elif p["ann"] in ("s",):
            ann_stats["PLACEHOLDER:" + p["ann"]]["miss"] += 1
for k, v in sorted(ann_stats.items()):
    if k.startswith("PLACEHOLDER:"):
        print(f"  {k[12:]}: {dict(v)}")

json.dump(methods, open("work/endpoints-raw.json", "w"), indent=1)
print("\nwrote work/endpoints-raw.json")
