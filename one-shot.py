#!/usr/bin/env python3
"""One-shot Cairn runner inside the sandbox: server + project + dispatcher in one command."""
import atexit
import json
import os
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request

CARIN_ROOT = "/opt/Cairn"
VENV_BIN = f"{CARIN_ROOT}/cairn/.venv/bin"
CAIRN = f"{VENV_BIN}/cairn"
DISPATCH_CONFIG = f"{CARIN_ROOT}/dispatch.yaml"
WORK = f"{CARIN_ROOT}/work"
SERVER_URL = "http://127.0.0.1:8000"
PROGRESS_PATH = os.path.join(WORK, "progress.json")
RESULT_PATH = os.path.join(WORK, "last-result.json")


def write_json(path, value):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(value, f, indent=2)
    os.replace(tmp, path)

procs = []


def start(cmd, log_name=None):
    log_path = os.path.join(WORK, log_name) if log_name else None
    out = open(log_path, "ab") if log_path else subprocess.DEVNULL
    p = subprocess.Popen(cmd, cwd=WORK, stdout=out, stderr=subprocess.STDOUT)
    procs.append(p)
    return p


def stop_all():
    for p in reversed(procs):
        if p.poll() is None:
            try:
                p.terminate()
            except Exception:
                pass
    deadline = time.time() + 3
    for p in procs:
        while p.poll() is None and time.time() < deadline:
            time.sleep(0.1)
        if p.poll() is None:
            try:
                p.kill()
            except Exception:
                pass


def http_json(method, url, payload=None, timeout=5):
    data = None
    headers = {}
    if payload is not None:
        data = json.dumps(payload).encode()
        headers["content-type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
        return json.loads(raw.decode()) if raw else None


def wait_url(url, timeout):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2) as resp:
                resp.read(1)
            return True
        except Exception:
            time.sleep(0.4)
    return False


def main():
    atexit.register(stop_all)
    if len(sys.argv) < 2:
        print("usage: one-shot.py demo|go [origin] [goal]")
        return 2
    mode = sys.argv[1]
    def ensure_localweb():
        localweb = os.path.join(WORK, "localweb")
        os.makedirs(os.path.join(localweb, "admin"), exist_ok=True)
        with open(os.path.join(localweb, "index.html"), "w", encoding="utf-8") as f:
            f.write('<!doctype html><html><body><h1>Local Cairn demo</h1>'
                    '<p>Admin area: <a href="/admin/flag.txt">/admin/flag.txt</a></p></body></html>\n')
        with open(os.path.join(localweb, "admin", "flag.txt"), "w", encoding="utf-8") as f:
            f.write("FLAG{local_cairn_demo_2026}\n")
        start([sys.executable, "-m", "http.server", "8099", "--bind", "127.0.0.1", "--directory", localweb],
              "cairn-localweb.log")
        return wait_url("http://127.0.0.1:8099/", 8)

    if mode == "demo":
        if not ensure_localweb():
            print("local web server did not start")
            stop_all()
            return 1
        origin = "http://127.0.0.1:8099/"
        goal = ("Find the flag value hosted by the local web app at http://127.0.0.1:8099 "
                "and record it as a Complete fact with the exact FLAG{...} value.")
        print(f"local web: {origin}")
    else:
        if len(sys.argv) < 4:
            print('usage: cairn go <origin> "<goal>"')
            return 2
        origin = sys.argv[2].strip()
        goal = " ".join(sys.argv[3:]).strip()
        if not origin or not goal:
            print('usage: cairn go <origin> "<goal>"')
            return 2
        if origin.rstrip("/") == "http://127.0.0.1:8099":
            if not ensure_localweb():
                print("local web server did not start")
                stop_all()
                return 1
            print(f"local web: {origin}")

    try:
        server = start([CAIRN, "serve"], "cairn-server.log")
        if not wait_url(f"{SERVER_URL}/projects", 15):
            print("Cairn server did not start; log tail:")
            try:
                with open(os.path.join(WORK, "cairn-server.log"), "rb") as f:
                    print(f.read().decode(errors="replace")[-1200:])
            except Exception:
                pass
            stop_all()
            return 1
        print(f"Cairn server: {SERVER_URL}")

        project = http_json("POST", f"{SERVER_URL}/projects", {
            "title": f"Cairn one-shot: {origin}",
            "origin": origin,
            "goal": goal,
            "bootstrap_enabled": True,
        })
        pid = project["project"]["id"]
        print(f"Project: {pid}")
        start([CAIRN, "dispatch", "--config", DISPATCH_CONFIG], "cairn-dispatch.log")
        print("Dispatcher: running")

        deadline = time.time() + 240
        last_line = None
        final = None
        while time.time() < deadline:
            if server.poll() is not None:
                print("Cairn server exited unexpectedly")
                return 1
            try:
                detail = http_json("GET", f"{SERVER_URL}/projects/{pid}")
            except Exception:
                time.sleep(1)
                continue
            status = detail["project"]["status"]
            facts = detail.get("facts", [])
            line = f"status={status} facts={len(facts)}"
            try:
                write_json(PROGRESS_PATH, {
                    "project_id": pid,
                    "status": status,
                    "facts": len(facts),
                    "updated_at": time.time(),
                })
            except Exception:
                pass
            if line != last_line:
                print(line, flush=True)
                last_line = line
            if status in ("completed", "stopped"):
                final = detail
                break
            time.sleep(1.5)

        if not final:
            print("Timed out waiting for the project to complete.")
            return 1
        try:
            write_json(PROGRESS_PATH, {
                "project_id": pid,
                "status": final["project"]["status"],
                "facts": len(final.get("facts", [])),
                "updated_at": time.time(),
            })
            write_json(RESULT_PATH, {
                "saved_at": time.time(),
                "project": final["project"],
                "facts": final.get("facts", []),
                "intents": final.get("intents", []),
                "origin": origin,
                "goal": goal,
            })
        except Exception as exc:
            print(f"warning: could not save result JSON: {exc}")
        print(f"Final status: {final['project']['status']}")
        for fact in final.get("facts", []):
            print(f"FACT {fact['id']}: {fact['description']}")
        return 0 if final["project"]["status"] == "completed" else 1
    finally:
        stop_all()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        stop_all()
        sys.exit(130)
