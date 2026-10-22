#!/usr/bin/env python3
"""Generate split OpenAPI 3.1 specs from the R8-obfuscated jadx dump.

Inputs:
  work/endpoints-raw.json      - parsed Retrofit methods (tooling/parse_endpoints.py)
  work/jadx/sources/...        - DTO/request/response classes

Outputs:
  openapi/paths/<domain>.yaml
  openapi/components/schemas.yaml
  openapi/openapi.yaml
  inventory/endpoints.csv
  inventory/domain-map.csv
"""
import csv
import json
import os
import re
import sys
from collections import OrderedDict, defaultdict

import yaml

yaml.add_representer(
    OrderedDict,
    lambda dumper, data: dumper.represent_dict(data.items()),
    Dumper=yaml.SafeDumper,
)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "work/jadx/sources")
DTO_ROOTS = [
    "com/dafturn/mypertamina/data/request",
    "com/dafturn/mypertamina/data/response",
    "com/dafturn/mypertamina/domain/entity",
]

HTTP = {"f": "get", "o": "post", "p": "put", "b": "delete"}
PRIMITIVE = {
    "String": {"type": "string"},
    "CharSequence": {"type": "string"},
    "char": {"type": "string", "minLength": 1, "maxLength": 1},
    "Character": {"type": "string", "minLength": 1, "maxLength": 1},
    "int": {"type": "integer", "format": "int32"},
    "Integer": {"type": "integer", "format": "int32"},
    "long": {"type": "integer", "format": "int64"},
    "Long": {"type": "integer", "format": "int64"},
    "short": {"type": "integer", "format": "int32"},
    "Short": {"type": "integer", "format": "int32"},
    "byte": {"type": "integer", "format": "int32"},
    "Byte": {"type": "integer", "format": "int32"},
    "float": {"type": "number", "format": "float"},
    "Float": {"type": "number", "format": "float"},
    "double": {"type": "number", "format": "double"},
    "Double": {"type": "number", "format": "double"},
    "boolean": {"type": "boolean"},
    "Boolean": {"type": "boolean"},
    "BigDecimal": {"type": "string", "x-java-type": "java.math.BigDecimal"},
    "BigInteger": {"type": "string", "x-java-type": "java.math.BigInteger"},
    "Object": {},
    "Any": {},
    "Unit": {},
    "Void": {},
    "void": {},
}
NON_NULL = {"int", "long", "short", "byte", "float", "double", "boolean", "char"}


# ---------------------------------------------------------------- class parsing
class Klass:
    def __init__(self, fqcn, simple, kind, body, parent=None):
        self.fqcn = fqcn
        self.simple = simple
        self.kind = kind          # class | enum | interface
        self.body = body
        self.parent = parent      # enclosing Klass
        self.fields = []          # (json_name, java_type, java_name, non_null)
        self.enum_values = []
        self.nested = {}
        self.extends = None
        self.imports = {}


def brace_body(text, start):
    i = text.index("{", start)
    depth = 0
    for j in range(i, len(text)):
        if text[j] == "{":
            depth += 1
        elif text[j] == "}":
            depth -= 1
            if depth == 0:
                return text[i + 1:j], j
    return text[i + 1:], len(text)


def extract_fields(own):
    """Line-based field extraction: handles literal and constant @SerialName values."""
    out = []
    pending = None
    for ln in own.splitlines():
        s = ln.strip()
        m = re.match(r"@i\(name = (.+)\)$", s)
        if m:
            pending = m.group(1)
            continue
        m = re.match(r"(?:private|public) final ([\w$.<>?,\[\]\s]+?) (\w+);$", s)
        if m:
            jtype = " ".join(m.group(1).split())
            fname = m.group(2)
            if fname.startswith("$") or fname in ("Companion", "CREATOR", "serialVersionUID"):
                pending = None
                continue
            if pending is not None:
                raw = pending.strip()
                jname = raw[1:-1] if raw.startswith('"') and raw.endswith('"') else fname
            else:
                jname = fname
            out.append((jname, jtype, fname, jtype in NON_NULL))
            pending = None
            continue
        if s and not s.startswith(("//", "/*", "*")):
            pending = None
    return out


NESTED_AT = re.compile(r'public (?:static )?(?:final )?(class|enum|interface) (\w+)')


def direct_nested(body):
    """Return [(kind, name, start, end, nested_body)] for direct children only."""
    out = []
    depth = 0
    i = 0
    while i < len(body):
        if depth == 0:
            m = NESTED_AT.match(body, i)
            if m:
                nb, end = brace_body(body, m.end())
                out.append((m.group(1), m.group(2), i, end, nb))
                i = end + 1
                continue
        c = body[i]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
        i += 1
    return out


def parse_type_body(body, fqcn, simple, kind, parent, registry):
    k = Klass(fqcn, simple, kind, body, parent)
    if kind == "enum":
        head = body.split(";")[0]
        for part in head.split(","):
            part = part.strip()
            if not part or part.startswith("//"):
                continue
            m = re.match(r'@i\(name = "([^"]+)"\)\s*(\w+)', part) or re.match(r'(\w+)', part)
            if m:
                if m.lastindex == 2:
                    k.enum_values.append(m.group(2))
                else:
                    k.enum_values.append(m.group(1))
        registry[fqcn] = k
        return k

    nested = direct_nested(body)
    own = body
    for _, _, start, end, _ in sorted(nested, key=lambda x: x[2], reverse=True):
        own = own[:start] + own[end + 1:]

    m = re.search(r"extends\s+([\w.]+)", own[: own.find("{")] if "{" in own else own)
    if m:
        k.extends = m.group(1)

    # serialized fields that belong to this class only
    k.fields.extend(extract_fields(own))

    for nkind, nname, _, _, nbody in nested:
        nfqcn = fqcn + "." + nname
        k.nested[nname] = parse_type_body(nbody, nfqcn, nname, nkind, k, registry)

    registry[fqcn] = k
    return k


def parse_imports(txt):
    out = {}
    for m in re.finditer(r"^import ([\w.]+);", txt, re.M):
        fq = m.group(1)
        out[fq.split(".")[-1]] = fq
    return out


def load_classes():
    registry = {}
    files = {}
    for root_rel in DTO_ROOTS:
        base = os.path.join(SRC, root_rel)
        for dirpath, _, names in os.walk(base):
            for n in names:
                if not n.endswith(".java"):
                    continue
                p = os.path.join(dirpath, n)
                txt = open(p, encoding="utf-8", errors="replace").read()
                pkg = re.search(r"^package ([\w.]+);", txt, re.M)
                top = re.search(r"\npublic (?:final |abstract )?(class|enum|interface) (\w+)", txt)
                if not pkg or not top:
                    continue
                fqcn = f"{pkg.group(1)}.{top.group(2)}"
                body, _ = brace_body(txt, top.start())
                parse_type_body(body, fqcn, top.group(2), top.group(1), None, registry)
                registry[fqcn].imports = parse_imports(txt)
                files[fqcn] = p
    return registry, files


# ---------------------------------------------------------------- schema build
class SchemaBuilder:
    def __init__(self, registry):
        self.registry = registry
        self.by_simple = defaultdict(list)
        for fqcn in registry:
            self.by_simple[fqcn.split(".")[-1]].append(fqcn)
        self.names = {}      # fqcn -> component name
        self.out = OrderedDict()
        self.unresolved = set()
        self.building = set()
        self.built = set()
        # deterministic component names independent of build order
        for fqcn in sorted(registry):
            self.name_for(fqcn)

    def name_for(self, fqcn):
        if fqcn in self.names:
            return self.names[fqcn]
        simple = fqcn.split(".")[-1]
        if len(self.by_simple[simple]) == 1:
            name = simple
        else:
            parts = fqcn.split(".")
            name = "_".join(parts[-2:])
            i = 2
            while name in self.names.values():
                name = "_".join(parts[-2 - i:])
                i += 1
        self.names[fqcn] = name
        return name

    def resolve(self, jtype, ctx):
        jtype = " ".join(jtype.split())
        if jtype in PRIMITIVE:
            return dict(PRIMITIVE[jtype]), None
        m = re.match(r"(?:List|ArrayList|Collection|Set|MutableList)<(.+)>$", jtype)
        if m:
            inner, ref = self.resolve(m.group(1), ctx)
            sch = {"type": "array", "items": inner}
            return sch, ref
        m = re.match(r"(?:Map|HashMap|LinkedHashMap)<\s*[\w.]+\s*,\s*(.+)>$", jtype)
        if m:
            inner, ref = self.resolve(m.group(1), ctx)
            return {"type": "object", "additionalProperties": inner}, ref
        if jtype.endswith("[]"):
            inner, ref = self.resolve(jtype[:-2], ctx)
            return {"type": "array", "items": inner}, ref
        base = jtype.split(".")[-1]
        # explicit import in the declaring file wins (nearest scope first)
        imps = {}
        cur = ctx
        while cur:
            for k2, v2 in cur.imports.items():
                imps.setdefault(k2, v2)
            cur = cur.parent
        if base in imps and imps[base] in self.registry:
            hit = imps[base]
            return {"$ref": f"#/components/schemas/{self.name_for(hit)}"}, hit
        # same package, then enclosing packages
        if ctx is not None:
            parts = ctx.fqcn.split(".")
            for cut in range(len(parts) - 1, 2, -1):
                cand = ".".join(parts[:cut]) + "." + base
                if cand in self.registry:
                    return {"$ref": f"#/components/schemas/{self.name_for(cand)}"}, cand
        # enclosing nested type
        cur = ctx
        while cur:
            cand = cur.fqcn + "." + base
            if cand in self.registry:
                return {"$ref": f"#/components/schemas/{self.name_for(cand)}"}, cand
            cur = cur.parent
        cands = self.by_simple.get(base, [])
        if len(cands) == 1:
            return {"$ref": f"#/components/schemas/{self.name_for(cands[0])}"}, cands[0]
        if len(cands) > 1:
            pick = sorted(cands)[0]
            self.unresolved.add(f"ambiguous type {base} in {ctx.fqcn if ctx else '?'}: {cands} -> {pick}")
            return {"$ref": f"#/components/schemas/{self.name_for(pick)}"}, pick
        self.unresolved.add(f"unknown type {jtype} in {ctx.fqcn if ctx else '?'}")
        return {"type": "object", "x-java-type": jtype, "additionalProperties": True}, None

    def build(self, fqcn):
        if fqcn in self.built or fqcn in self.building:
            return
        k = self.registry[fqcn]
        name = self.name_for(fqcn)
        if k.kind == "enum":
            self.out[name] = {"type": "string", "enum": k.enum_values or [name]}
            self.built.add(fqcn)
            return
        props = OrderedDict()
        required = []
        self.building.add(fqcn)
        self.out[name] = None  # reserve before recursion
        for jname, jtype, fname, non_null in k.fields:
            sch, ref = self.resolve(jtype, k)
            props[jname] = sch
            if non_null:
                required.append(jname)
            if ref:
                self.build(ref)
        schema = {"type": "object", "properties": props}
        if required:
            schema["required"] = required
        if k.extends:
            sch, ref = self.resolve(k.extends, k.parent)
            if ref:
                self.build(ref)
                merged = OrderedDict()
                parent = self.out.get(self.name_for(ref)) or {}
                merged.update(parent.get("properties") or {})
                merged.update(props)
                schema["properties"] = merged
        self.out[name] = schema
        self.building.discard(fqcn)
        self.built.add(fqcn)


# ---------------------------------------------------------------- domains
# Ordered rules: first match wins. `area` is the first segment after /api|/vN,
# `prefix` is the service root (user-orchestrator, customer, ...).
DOMAIN_RULES = [
    ("auth", lambda p, a, x: "/auth/" in p or p.endswith("/auth/logout")
        or p.endswith("/user/logout")
        or "/registration" in p or "forget-pin" in p or "reset-pin" in p
        or "otp" in p or "login" in p or "relogin" in p or "sso" in p
        or "change-password" in p or "reset-password" in p),
    ("identity", lambda p, a, x: "biometric" in p or "digital-passport" in p
        or p.endswith("/transaction/token")),
    ("profile", lambda p, a, x: "/profile" in p or "/email" in p
        or "download-profile" in p or "/delete" in p or "customers/auth/pin" in p
        or "contact/address" in p or "complete-profile" in p or "link-profile" in p
        or "tnc-confirm" in p or "fcm-token" in p),
    ("payment", lambda p, a, x: x in {"payment-orchestrator", "finserv-payment",
                                      "qr-payment-orchestrator", "partner"}
        or a in {"payment", "balance", "binding", "payment-method", "payment"}
        or "/binding/" in p or p.endswith("/tokenization")),
    ("loyalty", lambda p, a, x: x == "loyalty-orchestrator" or "loyalty" in p or "voucher" in p),
    ("delivery", lambda p, a, x: x in {"delivery", "customer", "catalogue"}
        or "delivery-order" in p or "/addresses" in p or "locations/places" in p
        or "/ratings/" in p or "rating-tags" in p or "cancelation" in p
        or p.endswith("/app-version") or "onboarding-status" in p),
    ("vehicle", lambda p, a, x: "vehicle" in p or "/driver/" in p or "/wheels" in p
        or "license-area" in p or "/region/" in p or "dispute" in p
        or "qr-dynamic" in p or "default-qr" in p or a in {"product", "driver"}),
    ("station", lambda p, a, x: x == "spklu-orchestrator"
        or "fuel-station" in p or "/spbu/" in p or "spklu" in p or "nearby" in p
        or "by-agent-number" in p),
    ("transaction", lambda p, a, x: x == "transaction-orchestrator"
        or p.endswith("/order") or "/order/" in p or p.endswith("/transaction/list")
        or "/transaction/" in p or "pending" in p),
    ("content", lambda p, a, x: a in {"banner", "consent", "custom-value", "media"}
        or "banner" in p or "consent" in p or "custom-value" in p
        or "media/upload" in p or x == "microsite"),
    ("notification", lambda p, a, x: "notification" in p),
    ("chat", lambda p, a, x: x == "chat-service" or "chat" in p),
    ("user-legacy", lambda p, a, x: x == "user"),
]


def domain_for(path):
    segs = [x for x in path.strip("/").split("/") if x]
    prefix = segs[0] if segs else ""
    rest = [x for x in segs[1:] if not re.match(r"^(api|v\d+)$", x)]
    area = rest[0] if rest else ""
    for name, fn in DOMAIN_RULES:
        if fn(path, area, prefix):
            return name
    return "other"


# ---------------------------------------------------------------- emit
def param_schema(p, builder, ctx):
    t = p["type"]
    sch, ref = builder.resolve(t, ctx)
    return sch, ref


def main():
    registry, files = load_classes()
    methods = json.load(open(os.path.join(ROOT, "work/endpoints-raw.json")))
    builder = SchemaBuilder(registry)

    domains = defaultdict(OrderedDict)
    rows = []
    map_rows = []
    conflicts = []
    seen_ops = defaultdict(int)

    for m in methods:
        raw = m["path"]
        path = "/" + raw.strip("/")
        query_inline = {}
        if "?" in path:
            path, qs = path.split("?", 1)
            for kv in qs.split("&"):
                if "=" in kv:
                    k, v = kv.split("=", 1)
                    query_inline[k] = v
        verb = HTTP.get(m["verb_ann"])
        if not verb:
            continue
        domain = domain_for(path)
        iface_ctx = registry.get("N5." + m["interface"]) or Klass("N5." + m["interface"], m["interface"], "interface", "", None)
        src_file = m["file"] if os.path.isabs(m["file"]) else os.path.join(ROOT, m["file"])
        try:
            iface_ctx.imports = parse_imports(open(src_file, encoding="utf-8", errors="replace").read())
        except OSError:
            pass

        params = []
        body_schema = None
        header_params = []
        path_names = set(m["placeholders"])
        for p in m["params"]:
            sch, ref = param_schema(p, builder, iface_ctx)
            if ref:
                builder.build(ref)
            if p["ann"] == "a":
                body_schema = sch
            elif p["ann"] == "s":
                params.append({"name": p["name"], "in": "path", "required": True, "schema": sch})
            elif p["ann"] == "t":
                params.append({"name": p["name"], "in": "query", "required": False, "schema": sch})
            elif p["ann"] == "i":
                header_params.append({"name": p["name"], "in": "header", "required": False, "schema": sch})
        for name in sorted(path_names - {p["name"] for p in params if p["in"] == "path"}):
            params.append({"name": name, "in": "path", "required": True, "schema": {"type": "string"}})
        params.extend(header_params)
        for k, v in query_inline.items():
            params.append({"name": k, "in": "query", "required": False, "schema": {"type": "string", "example": v}})

        resp_ref = None
        if m["dto"]:
            cands = builder.by_simple.get(m["dto"], [])
            imp = iface_ctx.imports.get(m["dto"])
            if imp and imp in cands:
                cands = [imp]
            if len(cands) == 1:
                resp_ref = builder.name_for(cands[0])
                builder.build(cands[0])
            elif len(cands) > 1:
                builder.unresolved.add(f"ambiguous response {m['dto']}: {cands}")

        op_id = re.sub(r"[^A-Za-z0-9]+", "_", f"{verb}_{path.strip('/')}").strip("_")
        base_id, n = op_id, 2
        while op_id in seen_ops:
            op_id = f"{base_id}_{n}"
            n += 1
        seen_ops[op_id] += 1

        summary = f"{verb.upper()} {path}"
        op = OrderedDict()
        op["tags"] = [domain]
        op["summary"] = summary
        op["operationId"] = op_id
        op["description"] = (
            f"Reconstructed from `{m['interface']}.{m['method']}` "
            f"(`{m['file'].split('sources/')[-1]}`). See report.md and flows/ for the "
            f"surrounding behaviour."
        )
        if params:
            op["parameters"] = params
        if body_schema:
            op["requestBody"] = {
                "required": True,
                "content": {"application/json": {"schema": body_schema}},
            }
        responses = OrderedDict()
        if resp_ref:
            responses["200"] = {
                "description": "Decoded response body",
                "content": {"application/json": {"schema": {"$ref": f"#/components/schemas/{resp_ref}"}}},
            }
        else:
            responses["200"] = {"description": "Successful response (body not recoverable from the artifact)"}
        op["responses"] = responses

        has_auth_header = any(h["name"].lower() == "authorization" for h in header_params)
        if has_auth_header:
            op["security"] = []
        op["x-source"] = f"{m['interface']}#{m['method']}"
        op["x-evidence"] = f"jadx:{m['file'].split('sources/')[-1]}"
        op["x-confidence"] = "observed"
        if m["dto"] is None:
            op["x-body-status"] = "response type not present in decompiled signature"

        slot = domains[domain].setdefault(path, OrderedDict())
        if verb in slot:
            existing = slot[verb]
            existing.setdefault("x-variants", []).append({
                "x-source": f"{m['interface']}#{m['method']}",
                "x-evidence": f"jadx:{m['file'].split('sources/')[-1]}",
                "response": resp_ref,
                "request": body_schema,
            })
            new_schema = {"$ref": f"#/components/schemas/{resp_ref}"} if resp_ref else None
            if new_schema:
                r200 = existing["responses"]["200"]
                cur = ((r200.get("content") or {}).get("application/json") or {}).get("schema")
                if cur is None:
                    r200["content"] = {"application/json": {"schema": new_schema}}
                else:
                    if "$ref" in cur:
                        cur = {"anyOf": [cur]}
                    if new_schema not in cur["anyOf"]:
                        cur["anyOf"].append(new_schema)
                    r200["content"] = {"application/json": {"schema": cur}}
            if body_schema and "requestBody" not in existing:
                existing["requestBody"] = {
                    "required": True,
                    "content": {"application/json": {"schema": body_schema}},
                }
            conflicts.append((domain, path, verb, m["interface"], m["method"]))
        else:
            slot[verb] = op
        rows.append({
            "domain": domain, "method": verb.upper(), "path": path,
            "summary": summary, "interface_fqcn": "N5." + m["interface"],
            "java_method": m["method"], "dex_descriptor": "",
            "evidence_id": "", "confidence": "observed",
        })
        map_rows.append({"path": path, "method": verb.upper(), "domain": domain,
                         "interface": m["interface"], "java_method": m["method"],
                         "source_file": m["file"].split("sources/")[-1]})

    # ---- shared doc metadata
    INFO = {
        "title": "MyPertamina Android API (reconstructed)",
        "version": "4.8.5-326",
        "description": (
            "Static reconstruction of the HTTP surface used by the MyPertamina Android client "
            "(`com.dafturn.mypertamina`, versionCode 326). Derived from the shipped artifact with "
            "REA/JADX; not an official specification and not verified by execution. "
            "Endpoints include the app's own orchestrator services; third-party SDK traffic is "
            "documented separately in `third-party.yaml`."
        ),
        "x-artifact": {
            "apk_sha256": "01f8d88a6941f68715994d394dbd5c392156305667291a8f2ff7c0feaa5e7885",
            "package": "com.dafturn.mypertamina",
            "version_name": "4.8.5",
            "version_code": 326,
            "evidence_id": "ev_c5190faa34403bd83e308a71675624b8a3f54e934d1d15bd67c1a07057b848c3",
        },
    }
    SERVERS = [{"url": "https://api.mypertamina.id",
                "description": "Production (observed Retrofit base URL)"}]
    SEC = [{"bearerAuth": []}]
    sec_path = os.path.join(ROOT, "openapi/components/security.yaml")
    SEC_SCHEMES = yaml.safe_load(open(sec_path)) if os.path.exists(sec_path) else {"securitySchemes": {}}
    ERROR_RESPONSE = {
        "description": "Generic error envelope. The client decodes `success`, `code`, `errorType` "
                       "and `message`; per-endpoint error codes are not recoverable statically.",
        "content": {"application/json": {"schema": {"$ref": "#/components/schemas/BaseDto"}}},
    }

    def collect_refs(node, acc):
        if isinstance(node, dict):
            for k, v in node.items():
                if k == "$ref" and isinstance(v, str):
                    acc.add(v.rsplit("/", 1)[-1])
                else:
                    collect_refs(v, acc)
        elif isinstance(node, list):
            for x in node:
                collect_refs(x, acc)

    def closure(seeds):
        seen, todo = set(), list(seeds)
        while todo:
            n = todo.pop()
            if n in seen:
                continue
            seen.add(n)
            sch = builder.out.get(n)
            if sch:
                more = set()
                collect_refs(sch, more)
                todo.extend(more - seen)
        return seen

    # ---- per-domain standalone specs
    os.makedirs(os.path.join(ROOT, "openapi/paths"), exist_ok=True)
    keep = {f"{d}.yaml" for d in domains}
    for stale in os.listdir(os.path.join(ROOT, "openapi/paths")):
        if stale.endswith(".yaml") and stale not in keep:
            os.remove(os.path.join(ROOT, "openapi/paths", stale))
    for domain, pathmap in sorted(domains.items()):
        for path, item in pathmap.items():
            for verb, op in item.items():
                if isinstance(op, dict):
                    op["responses"].setdefault("4XX", ERROR_RESPONSE)
        refs = set()
        collect_refs(pathmap, refs)
        used = closure(refs)
        doc = OrderedDict()
        doc["openapi"] = "3.1.0"
        doc["info"] = OrderedDict([("title", f"{INFO['title']} — {domain}"),
                                   ("version", INFO["version"]),
                                   ("description", INFO["description"]),
                                   ("x-artifact", INFO["x-artifact"])])
        doc["servers"] = SERVERS
        doc["security"] = SEC
        doc["tags"] = [{"name": domain, "description": f"{domain} endpoints recovered from the client"}]
        doc["paths"] = pathmap
        doc["components"] = OrderedDict([
            ("schemas", OrderedDict((n, builder.out[n]) for n in sorted(used) if builder.out.get(n))),
            ("securitySchemes", SEC_SCHEMES["securitySchemes"]),
        ])
        with open(os.path.join(ROOT, f"openapi/paths/{domain}.yaml"), "w") as f:
            yaml.safe_dump(doc, f, sort_keys=False, width=120, allow_unicode=True)

    # ---- full schema catalogue (human reference; not referenced by the root spec)
    with open(os.path.join(ROOT, "openapi/components/schemas.yaml"), "w") as f:
        yaml.safe_dump({"schemas": OrderedDict((k, v) for k, v in sorted(builder.out.items()) if v)},
                       f, sort_keys=False, width=120, allow_unicode=True)

    # ---- root: references standalone domain path items
    root = OrderedDict()
    root["openapi"] = "3.1.0"
    root["info"] = INFO
    root["servers"] = SERVERS
    root["tags"] = [{"name": d, "description": f"{d} endpoints recovered from the client"} for d in sorted(domains)]
    root["security"] = SEC
    root["paths"] = OrderedDict()
    for domain, pathmap in sorted(domains.items()):
        for path in pathmap:
            escaped = path.replace("~", "~0").replace("/", "~1")
            root["paths"][path] = {"$ref": f"./paths/{domain}.yaml#/paths/{escaped}"}
    root["components"] = {"securitySchemes": SEC_SCHEMES["securitySchemes"]}
    with open(os.path.join(ROOT, "openapi/openapi.yaml"), "w") as f:
        yaml.safe_dump(root, f, sort_keys=False, width=120, allow_unicode=True)

    # ---- inventory
    with open(os.path.join(ROOT, "inventory/endpoints.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    with open(os.path.join(ROOT, "inventory/domain-map.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(map_rows[0]))
        w.writeheader()
        w.writerows(map_rows)

    print(f"endpoints: {len(rows)}  schemas: {len(builder.out)}  domains: {len(domains)}")
    for d, s in sorted(domains.items()):
        print(f"  {d}: {sum(len(v) for v in s.values())} operations")
    if builder.unresolved:
        print("\nunresolved:")
        for u in sorted(builder.unresolved):
            print("  -", u)
    if conflicts:
        print("\npath/method conflicts (kept first, dropped second):")
        for c in conflicts:
            print("  -", c)


if __name__ == "__main__":
    main()
