#!/usr/bin/env python3
"""Spring Boot task evaluator (stdlib only).

evaluate(task_dir, model_files, timeout=240) -> dict
extract_files(model_text) -> {path: content}
python3 runner.py --verify [--task ID] [--jobs N]
"""
import argparse, glob, json, os, posixpath, re, shutil, signal, subprocess, sys, tempfile, time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(HERE, "template")
MVN = os.environ.get("MVN") or shutil.which("mvn") or "mvn"
ALLOWED_PREFIXES = ("src/main/java/", "src/main/resources/")
FILE_RE = re.compile(r"^\s*(?://|#|/\*)\s*File:\s*(\S+?)\s*(?:\*/)?\s*$")


def _safe_path(p):
    p = p.strip().strip("`'\"").replace("\\", "/")
    if not p or p.startswith("/") or ".." in p.split("/"):
        return None
    p = posixpath.normpath(p)
    if not p.startswith(ALLOWED_PREFIXES):
        return None
    return p


def extract_files(model_text):
    """Parse `// File: path` blocks. Tolerates fences/no fences/prose; unsafe paths ignored."""
    files, cur, buf = {}, None, []

    def flush():
        nonlocal cur, buf
        if cur is not None:
            content = "\n".join(buf).strip("\n")
            if content.strip():
                files[cur] = content + "\n"
        cur, buf = None, []

    for line in (model_text or "").replace("\r\n", "\n").split("\n"):
        m = FILE_RE.match(line)
        if m:
            flush()
            cur = _safe_path(m.group(1)) or "\0ignored"
            if cur == "\0ignored":
                cur = None
                buf = []
                # keep swallowing until next marker, but into a dummy sink
                cur = "\0sink"
            continue
        if line.strip().startswith("```"):
            if cur is not None:
                flush()
            continue
        if cur is not None:
            buf.append(line)
    flush()
    return {p: c for p, c in files.items() if not p.startswith("\0")}


def _write(root, files):
    for rel, content in files.items():
        dst = os.path.join(root, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, "w", encoding="utf-8") as f:
            f.write(content)


def _parse_reports(root):
    run = failed = 0
    found = False
    for x in glob.glob(os.path.join(root, "target", "surefire-reports", "TEST-*.xml")):
        try:
            r = ET.parse(x).getroot()
        except ET.ParseError:
            continue
        found = True
        run += int(r.get("tests", 0))
        failed += int(r.get("failures", 0)) + int(r.get("errors", 0))
    return found, run, failed


def evaluate(task_dir, model_files, timeout=240, allow_empty=False):
    t0 = time.time()
    with open(os.path.join(task_dir, "task.json"), encoding="utf-8") as f:
        task = json.load(f)
    res = {"compiled": False, "tests_run": 0, "tests_failed": 0, "passed": False, "score": 0.0,
           "seconds": 0.0, "log_tail": "", "error_kind": "none"}
    model_files = {k: v for k, v in (model_files or {}).items() if _safe_path(k)}
    if not model_files and not allow_empty:
        res["error_kind"] = "no_files"
        res["seconds"] = round(time.time() - t0, 2)
        return res
    tmp = tempfile.mkdtemp(prefix="springeval_")
    try:
        root = os.path.join(tmp, "p")
        shutil.copytree(TEMPLATE, root, ignore=shutil.ignore_patterns("target"))
        _write(root, task.get("given_files", {}))
        _write(root, {_safe_path(k): v for k, v in model_files.items()})
        _write(root, task["hidden_tests"])
        cmd = [MVN, "-o", "-B", "-q", "test", f"-Dtest={task['test_class']}",
               "-DfailIfNoTests=false", "-Dsurefire.failIfNoSpecifiedTests=false"]
        p = subprocess.Popen(cmd, cwd=root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             text=True, errors="replace", start_new_session=True)
        timed_out = False
        try:
            out, _ = p.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            out, _ = p.communicate()
        res["log_tail"] = "\n".join((out or "").splitlines()[-40:])
        found, run, failed = _parse_reports(root)
        res["tests_run"], res["tests_failed"] = run, failed
        compile_err = ("COMPILATION ERROR" in out or "Compilation failure" in out
                       or "Fatal error compiling" in out)
        if timed_out:
            res["error_kind"] = "timeout"
            res["compiled"] = os.path.isdir(os.path.join(root, "target", "test-classes"))
        elif compile_err:
            res["error_kind"] = "compile"
        else:
            res["compiled"] = True
            if p.returncode != 0 or failed > 0 or run == 0:
                res["error_kind"] = "test"
            res["passed"] = p.returncode == 0 and run > 0 and failed == 0
            if run:
                res["score"] = round((run - failed) / run, 4)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        res["seconds"] = round(time.time() - t0, 2)
    return res


def _verify_one(tid):
    d = os.path.join(HERE, "tasks", tid)
    task = json.load(open(os.path.join(d, "task.json")))
    ref = evaluate(d, task["reference_files"])
    emp = evaluate(d, {}, allow_empty=True)
    return tid, task["difficulty"], ref, emp


def verify(only=None, jobs=1):
    ids = sorted(os.listdir(os.path.join(HERE, "tasks")))
    if only:
        ids = [i for i in ids if i in only]
    with ThreadPoolExecutor(max_workers=jobs) as ex:
        results = list(ex.map(_verify_one, ids))
    ok_all = True
    print(f"{'task':24} {'diff':4} {'ref(run/fail/s)':18} {'ref':5} {'empty':14} {'empty_kind':10} OK")
    for tid, diff, ref, emp in results:
        ok = ref["passed"] and not emp["passed"]
        ok_all &= ok
        print(f"{tid:24} {diff:<4} {ref['tests_run']:>3}/{ref['tests_failed']:<3}/{ref['seconds']:<8} "
              f"{'PASS' if ref['passed'] else 'FAIL':5} "
              f"{emp['tests_run']:>3}/{emp['tests_failed']:<3}/{emp['seconds']:<5} {emp['error_kind']:10} {'ok' if ok else 'BAD'}")
        if not ref["passed"]:
            print("---- reference log tail ----\n" + ref["log_tail"])
        if emp["passed"]:
            print("---- empty-run unexpectedly passed ----\n" + emp["log_tail"])
    secs = [r[2]["seconds"] for r in results] + [r[3]["seconds"] for r in results]
    print(f"avg mvn seconds per run: {sum(secs)/len(secs):.1f}  (ref avg {sum(r[2]['seconds'] for r in results)/len(results):.1f})")
    print("ALL GREEN" if ok_all else "VERIFY FAILED")
    return 0 if ok_all else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--task", action="append")
    ap.add_argument("--jobs", type=int, default=1)
    a = ap.parse_args()
    if a.verify:
        sys.exit(verify(a.task, a.jobs))
    ap.print_help()
