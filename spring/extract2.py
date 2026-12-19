"""Tolerant extractor: header inside block, header on the line before the fence, or inferred from package+type."""
import re
FENCE = re.compile(r"```[a-zA-Z]*[ \t]*\n(.*?)```", re.S)
HDR = re.compile(r"^\s*(?://|#|\*\*|`)?\s*(?:File|Path|Arquivo)\s*:\s*`?([^\s`*]+\.(?:java|properties|yml|yaml))`?\**\s*$", re.I)
PKG = re.compile(r"^\s*package\s+([\w.]+)\s*;", re.M)
TYPE = re.compile(r"^\s*(?:public\s+|final\s+|abstract\s+|sealed\s+)*(?:class|interface|record|enum|@interface)\s+(\w+)", re.M)
OK = ("src/main/java/", "src/main/resources/")

def _clean(p):
    p = p.strip().lstrip("./")
    return p if p.startswith(OK) and ".." not in p.split("/") and not p.startswith("/") else None

def extract_files(text):
    from runner import extract_files as _old
    files, last = dict(_old(text) or {}), 0
    for m in FENCE.finditer(text or ""):
        body, path = m.group(1), None
        lines = body.split("\n")
        h = HDR.match(lines[0]) if lines else None
        if h:
            path, body = _clean(h.group(1)), "\n".join(lines[1:])
        else:
            prev = [l for l in text[last:m.start()].split("\n") if l.strip()]
            h = HDR.match(prev[-1]) if prev else None
            if h: path = _clean(h.group(1))
        if not path and ("class " in body or "interface " in body or "record " in body or "enum " in body):
            pk, ty = PKG.search(body), TYPE.search(body)
            if pk and ty: path = _clean("src/main/java/" + pk.group(1).replace(".", "/") + "/" + ty.group(1) + ".java")
        last = m.end()
        if path and body.strip():
            files[path] = body.strip() + "\n"
    return files
