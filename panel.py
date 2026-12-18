#!/usr/bin/env python3
"""VARDO — fact-graph expedition console.

Original UI for the Cairn engine: angular double-line panels, route map,
live fact stream, ember/indigo palette (not the Revenant cyan/yellow look).
The engine, sandbox, approval gate and worker stay exactly the same.
"""
import json
import os
import re
import subprocess
import sys
import textwrap
import threading
import time
import urllib.request

CONFIG_PATH = "/opt/Cairn/brand.conf"
WORK = "/opt/Cairn/work"
RESULT_PATH = os.path.join(WORK, "last-result.json")
PROGRESS_PATH = os.path.join(WORK, "progress.json")
CAIRN_CMD = "/usr/local/bin/cairn"
DEMO_ORIGIN = "http://127.0.0.1:8099/"
SERVER_URL = "http://127.0.0.1:8000"

TTY = sys.stdout.isatty()
NO_COLOR = bool(os.environ.get("NO_COLOR"))
try:
    WIDTH = min(max(int(os.environ.get("VARDO_WIDTH", "78")), 56), 96)
except Exception:
    WIDTH = 78

# VARDO "night expedition" palette (256-color)
P = {
    "indigo": "\033[38;5;111m",
    "ember": "\033[38;5;215m",
    "jade": "\033[38;5;114m",
    "sand": "\033[38;5;221m",
    "crimson": "\033[38;5;203m",
    "lavender": "\033[38;5;183m",
    "bone": "\033[38;5;255m",
    "slate": "\033[38;5;245m",
    "dim": "\033[2m",
    "bold": "\033[1m",
    "reset": "\033[0m",
}


def cc(name, text):
    if NO_COLOR or not TTY:
        return str(text)
    return f"{P.get(name, '')}{text}{P['reset']}"


def app_name():
    name = os.environ.get("CAIRN_APP_NAME", "")
    if not name and os.path.exists(CONFIG_PATH):
        try:
            for line in open(CONFIG_PATH, encoding="utf-8"):
                if line.strip().startswith("APP_NAME="):
                    name = line.split("=", 1)[1].strip().strip('"').strip("'")
        except Exception:
            pass
    return name or "VARDO"


APP = app_name()


def clear():
    if TTY:
        sys.stdout.write("\033[2J\033[H")
        sys.stdout.flush()


def panel(title, lines, accent="indigo", glyph="◆"):
    """Angular double-line panel with a notched title."""
    w = WIDTH
    title_txt = f" {glyph} {title} "
    if len(title_txt) > w - 6:
        title_txt = title_txt[: w - 6]
    top = "╔═" + title_txt + "═" * max(0, w - 3 - len(title_txt)) + "╗"
    bot = "╚" + "═" * (w - 2) + "╝"
    out = [cc(accent, top)]
    inner = w - 4
    for line in lines:
        plain = re.sub(r"\033\[[0-9;]*m", "", str(line))
        if len(plain) <= inner:
            chunks = [str(line)]
        else:
            chunks = textwrap.wrap(plain, width=inner, replace_whitespace=False) or [""]
        for chunk in chunks:
            visible = re.sub(r"\033\[[0-9;]*m", "", chunk)
            pad = max(0, inner - len(visible))
            out.append(cc(accent, "║") + " " + chunk + " " * pad + " " + cc(accent, "║"))
    out.append(cc(accent, bot))
    return "\n".join(out)


def brand_header(subtitle="fact-graph expedition console"):
    spaced = "  ".join(APP.upper())
    line1 = f"{cc('bold', cc('ember', spaced))}   {cc('slate', '◈')}   {cc('bone', subtitle)}"
    line2 = cc("slate", "route map for authorised targets  ·  local sandboxed engine  ·  y/N before launch")
    print()
    print(panel("LAUNCH DECK", [line1, line2], "ember", "✦"))


def rail(step, labels=("SCOPE", "OBJECTIVE", "APPROVAL", "RUN", "DISCOVERY")):
    parts = []
    for idx, label in enumerate(labels):
        n = idx + 1
        if n < step:
            dot, txt = cc("indigo", "◉"), cc("slate", label)
        elif n == step:
            dot, txt = cc("bold", cc("ember", "◉")), cc("bold", cc("sand", label))
        else:
            dot, txt = cc("slate", "○"), cc("slate", label)
        parts.append(f"{dot} {txt}")
        if idx < len(labels) - 1:
            parts.append(cc("slate", "━━"))
    return "  " + "  ".join(parts)


def ask(prompt, default=None):
    suffix = cc("slate", f" [{default}]") if default is not None else ""
    try:
        raw = input(f"{cc('ember', '▸')} {cc('bold', prompt)}{suffix}: ").strip()
    except (EOFError, KeyboardInterrupt):
        print()
        return None
    return raw if raw != "" else default


def wrap_plain(text, width):
    return textwrap.wrap(str(text), width=width, replace_whitespace=False) or [""]


SAMPLE_GOALS = [
    ("flag capture", "Flag capture",
     "Find the flag value hosted by the target web app and record it as a Complete fact with the exact FLAG{...} value."),
    ("surface map", "Surface map",
     "Map the web application's pages, forms and hidden endpoints; record each discovered URL and HTTP status as a fact."),
    ("admin finder", "Admin panel",
     "Identify the admin area for this web app and record the exact admin URL path plus the required HTTP method as a Complete fact."),
    ("weak login", "Weak login",
     "Test the login form for weak or default credentials and record any valid account found together with the exact login URL."),
    ("exposed files", "Exposed files",
     "Discover exposed configuration or backup files (for example .env, config.json, backups) and record each exposed URL and response status."),
    ("tech stack", "Tech stack",
     "Enumerate the web server, framework and client technology stack; record the evidence with HTTP headers and version strings."),
    ("API inventory", "API inventory",
     "Inspect the web application's API surface: discover endpoints, HTTP methods, authentication requirements and response codes; record each endpoint as a fact with the required headers or tokens."),
    ("open redirect / SSRF", "Open redirect / SSRF",
     "Test URL, path and redirect parameters for open redirects or server-side request forgery; record the exact request, parameter and response proof for any confirmed issue."),
]


def choose_target():
    clear()
    brand_header("step 01 — target")
    print()
    print(rail(1))
    print()
    options = [
        f"{cc('ember', '01')}  {cc('bold', 'Local web demo')}   {cc('slate', DEMO_ORIGIN + '  (built-in page)')}",
        f"{cc('ember', '02')}  {cc('bold', 'Enter a URL')}      {cc('slate', 'authorised http:// or https:// target')}",
        f"{cc('slate', '03')}  {cc('slate', 'Back')}",
    ]
    print(panel("TARGET", options, "indigo", "◎"))
    print()
    choice = ask("Select target", "1")
    if choice is None or choice in ("3", "03", "b", "back"):
        return None
    if choice in ("1", "01"):
        return DEMO_ORIGIN
    if choice in ("2", "02"):
        url = ask("Target URL")
        if not url or not re.match(r"^https?://", url, re.I):
            print(f"  {cc('crimson', '✖')} URL must start with http:// or https://")
            return None
        return url
    print(f"  {cc('crimson', '✖')} Unknown choice")
    return None


def choose_goal():
    clear()
    brand_header("step 02 — objective")
    print()
    print(rail(2))
    print()
    lines = []
    custom_no = len(SAMPLE_GOALS) + 1
    preview_no = len(SAMPLE_GOALS) + 2
    back_no = len(SAMPLE_GOALS) + 3
    for idx, (_key, label, _goal) in enumerate(SAMPLE_GOALS, 1):
        lines.append(f"{cc('ember', f'{idx:02d}')}  {cc('bold', label.ljust(15))} {cc('slate', 'sample objective')}")
    lines.append(f"{cc('ember', f'{custom_no:02d}')}  {cc('bold', 'Custom'.ljust(15))} {cc('slate', 'write your own objective')}")
    lines.append(f"{cc('slate', f'{preview_no:02d}')}  {cc('slate', 'Preview all sample objectives')}")
    lines.append(f"{cc('slate', f'{back_no:02d}')}  {cc('slate', 'Back')}")
    print(panel("OBJECTIVE", lines, "lavender", "◈"))
    print()
    custom_no = len(SAMPLE_GOALS) + 1
    preview_no = len(SAMPLE_GOALS) + 2
    back_no = len(SAMPLE_GOALS) + 3
    back_choices = {str(back_no), f"0{back_no}", "b", "back"}
    preview_choices = {str(preview_no), f"0{preview_no}"}
    custom_choices = {str(custom_no), f"0{custom_no}"}
    choice = ask("Select objective", "1")
    if choice is None or choice in back_choices:
        return None
    if choice in preview_choices:
        clear()
        brand_header("sample objectives")
        print()
        for idx, (_key, label, goal) in enumerate(SAMPLE_GOALS, 1):
            print(f"  {cc('ember', f'0{idx}')}  {cc('bold', label)}")
            for line in wrap_plain(goal, WIDTH - 10):
                print(f"      {cc('slate', line)}")
            print()
        choice = ask("Select objective", "1")
        if choice is None or choice in back_choices:
            return None
    if choice and choice.isdigit() and 1 <= int(choice) <= len(SAMPLE_GOALS):
        return SAMPLE_GOALS[int(choice) - 1][2]
    if choice in custom_choices:
        goal = ask("Your objective")
        if not goal:
            print(f"  {cc('crimson', '✖')} Objective cannot be empty")
            return None
        return goal
    print(f"  {cc('crimson', '✖')} Unknown choice")
    return None


def approval(origin, goal):
    clear()
    brand_header("step 03 — launch control")
    print()
    print(rail(3))
    print()
    lines = [
        f"{cc('slate', 'TARGET    ')} {cc('bone', origin)}",
        f"{cc('slate', 'OBJECTIVE ')} {cc('bone', goal)}",
        f"{cc('slate', 'ENGINE    ')} Cairn fact-graph server + dispatcher + local-claude-deepseek worker",
        f"{cc('slate', 'SANDBOX   ')} read-only system binds · writable workspace · unprivileged uid",
        f"{cc('slate', 'ROUTE     ')} engine up → bootstrap fact → intent exploration → goal reached",
        "",
        f"{cc('ember', '▲')} {cc('bold', 'Nothing has run yet.')} {cc('slate', 'Approval arms the engine; deny sends nothing.')}",
    ]
    print(panel("CHECKLIST", lines, "ember", "▲"))
    print()
    answer = ask("Arm VARDO? [y/N]")
    return bool(answer and answer.lower() in ("y", "yes"))


def api_project(pid):
    try:
        with urllib.request.urlopen(f"{SERVER_URL}/projects/{pid}", timeout=2) as resp:
            return json.loads(resp.read().decode())
    except Exception:
        return None


def read_json(path):
    try:
        return json.load(open(path, encoding="utf-8"))
    except Exception:
        return None


def render_route(detail):
    facts = detail.get("facts", []) if detail else []
    intents = detail.get("intents", []) if detail else []
    edges = []
    for intent in intents:
        src = intent.get("from", [])
        dst = intent.get("to")
        state = "done" if intent.get("concluded_at") else ("working" if intent.get("worker") else "queued")
        edges.append((src, dst, state, intent.get("description", "")))
    nodes = []
    for f in facts:
        if f["id"] not in nodes:
            nodes.append(f["id"])
    chain = []
    for idx, nid in enumerate(nodes):
        glyph = "◉" if nid == "origin" else "★" if nid == "goal" else "✦"
        col = "indigo" if nid == "origin" else "lavender" if nid == "goal" else "jade"
        chain.append(f"{cc(col, glyph)} {cc('bone', nid)}")
        if idx < len(nodes) - 1:
            link = "━━▶"
            for src, dst, state, _d in edges:
                if dst == nodes[idx + 1] and (nid in src or not src):
                    link = "━━▶" if state == "done" else "┄┄▶"
                    break
            chain.append(cc("slate", link))
    active = [e for e in edges if e[2] == "working"]
    if active:
        chain.append(cc("ember", "┄┄▶"))
        chain.append(cc("bold", cc("ember", "◌ exploring")))
    return " ".join(chain), active


def render_live(detail, pid, started, spinner, status_override=None):
    clear()
    elapsed = int(time.time() - started)
    status = status_override or (detail.get("project", {}).get("status") if detail else "starting")
    status_color = "jade" if status == "completed" else "crimson" if status == "stopped" else "ember"
    facts = detail.get("facts", []) if detail else []
    intents = detail.get("intents", []) if detail else []
    brand_header("live expedition")
    print()
    print(rail(4))
    print()
    glyph = spinner[int(time.time() * 6) % len(spinner)]
    strip = [
        f"{cc('indigo', 'PROJECT')} {cc('bold', pid)}   {cc('indigo', 'STATUS')} {cc('bold', cc(status_color, status.upper()))}   "
        f"{cc('indigo', 'ELAPSED')} {elapsed:02d}s   {cc('ember', glyph)} "
        f"{cc('slate', 'engine active') if status != 'completed' else cc('jade', 'goal reached')}",
        f"{cc('slate', 'facts')} {len(facts)}   {cc('slate', 'intents')} {len(intents)}   {cc('slate', 'worker')} local-claude-deepseek",
    ]
    print(panel("TELEMETRY", strip, "slate", "◈"))
    print()
    route, active = render_route(detail)
    rlines = [route]
    if active:
        for src, dst, _state, desc in active[:2]:
            rlines.append(f"{cc('ember', '◌')} exploring {cc('bold', ', '.join(src) or '?')} → {cc('bold', dst or '?')}: {cc('slate', desc[:WIDTH - 24])}")
    else:
        rlines.append(cc("slate", "waiting for next intent ...") if status != "completed" else cc("jade", "route complete"))
    print(panel("ROUTE MAP", rlines, "indigo", "✦"))
    print()
    flines = []
    shown = facts[-5:]
    if not shown:
        flines = [cc("slate", "no facts yet — worker is reading the origin")]
    for fact in shown:
        fid = fact.get("id", "?")
        col = "indigo" if fid == "origin" else "lavender" if fid == "goal" else "jade"
        desc = str(fact.get("description", ""))
        desc = re.sub(r"(FLAG\{[^}]+\})", lambda m: cc("bold", cc("ember", m.group(1))), desc)
        wrapped = wrap_plain(desc, WIDTH - 16)
        first = True
        for line in wrapped:
            if first:
                flines.append(f"{cc(col, '◆')} {cc(col, fid.ljust(6))} {line}")
                first = False
            else:
                flines.append(" " * 9 + line)
    print(panel("FACT STREAM", flines, "jade", "◆"))
    print()
    print(cc("dim", "  Ctrl-C aborts the run · engine cleans up server, worker and mounts"))


def render_final(data, elapsed=0):
    clear()
    brand_header("expedition complete")
    print()
    print(rail(5))
    print()
    proj = data.get("project", {})
    status = proj.get("status", "unknown")
    facts = data.get("facts", [])
    color = "jade" if status == "completed" else "crimson"
    head = [
        f"{cc('indigo', 'MISSION')} {cc('bold', proj.get('id', '?'))}   {cc('indigo', 'VERDICT')} "
        f"{cc('bold', cc(color, 'GOAL REACHED' if status == 'completed' else status.upper()))}",
        f"{cc('slate', 'TARGET   ')} {cc('bone', data.get('origin', ''))}",
        f"{cc('slate', 'OBJECTIVE')} {cc('bone', data.get('goal', ''))}",
        f"{cc('slate', 'NODES    ')} {len(facts)} fact(s)   {cc('slate', 'TIME')} {int(elapsed)}s",
    ]
    print(panel("RESULT", head, color, "★" if status == "completed" else "×"))
    print()
    flines = []
    for fact in facts:
        fid = fact.get("id", "?")
        col = "indigo" if fid == "origin" else "lavender" if fid == "goal" else "jade"
        desc = str(fact.get("description", ""))
        desc = re.sub(r"(FLAG\{[^}]+\})", lambda m: cc("bold", cc("ember", m.group(1))), desc)
        wrapped = wrap_plain(desc, WIDTH - 16)
        first = True
        for line in wrapped:
            if first:
                flines.append(f"{cc(col, '◆')} {cc(col, fid.ljust(6))} {line}")
                first = False
            else:
                flines.append(" " * 9 + line)
    if not flines:
        flines = [cc("slate", "no facts")]
    print(panel(f"FACT GRAPH · {len(facts)} node(s)", flines, "jade", "◆"))
    print()


def view_last():
    data = read_json(RESULT_PATH)
    if not data:
        print(f"\n  {cc('sand', 'No saved expedition yet.')}\n")
        return
    render_final(data, 0)
    if TTY:
        ask("Press Enter to return")


def run_live(origin, goal):
    print()
    print(f"  {cc('ember', '▶')} {cc('bold', 'Arming VARDO')} {cc('slate', '— starting sandbox, engine server and dispatcher')}")
    started = time.time()
    proc = subprocess.Popen([CAIRN_CMD, "go", origin, goal], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
    lines = []

    def reader():
        try:
            for line in proc.stdout:
                lines.append(line.rstrip())
        except Exception:
            pass

    th = threading.Thread(target=reader, daemon=True)
    th.start()
    spinner = "◐◓◑◒"
    detail = None
    pid = None
    last_draw = 0
    while proc.poll() is None:
        prog = read_json(PROGRESS_PATH)
        if prog and prog.get("project_id"):
            pid = prog["project_id"]
            if TTY and time.time() - last_draw > 0.25:
                detail = api_project(pid) or detail
                render_live(detail, pid, started, spinner)
                last_draw = time.time()
        time.sleep(0.25)
    th.join(timeout=2)
    code = proc.wait()
    prog = read_json(PROGRESS_PATH)
    if prog and prog.get("project_id"):
        pid = prog["project_id"]
        detail = api_project(pid) or detail
    elapsed = int(time.time() - started)
    if not TTY:
        for line in lines:
            print(f"  {line}")
    data = read_json(RESULT_PATH)
    fresh = bool(data and data.get("saved_at", 0) >= started - 2)
    if fresh:
        render_final(data, elapsed)
        return code == 0
    if detail:
        render_live(detail, pid or "?", started, spinner, status_override=detail.get("project", {}).get("status"))
        return False
    print(f"  {cc('crimson', '✖')} Run failed (exit {code})")
    for line in lines[-6:]:
        print(f"  {cc('slate', line)}")
    return False


def start_operation():
    origin = choose_target()
    if not origin:
        return
    goal = choose_goal()
    if not goal:
        return
    if not approval(origin, goal):
        print()
        print(f"  {cc('sand', 'Launch cancelled.')} {cc('slate', 'Nothing was sent; the engine was not started.')}")
        print()
        return
    run_live(origin, goal)


def engine_view():
    clear()
    brand_header("sandbox & engine")
    print()
    lines = [
        f"{cc('slate', 'APP       ')} {cc('bold', APP)}",
        f"{cc('slate', 'ENGINE    ')} Cairn fact-graph engine (fastapi server + dispatcher + workers)",
        f"{cc('slate', 'WORKER    ')} local-claude-deepseek → Claude Code CLI → DeepSeek Anthropic endpoint",
        f"{cc('slate', 'SANDBOX   ')} bwrap preferred; chroot fallback on this Android kernel (read-only binds, uid 1000)",
        f"{cc('slate', 'WORKSPACE ')} /opt/Cairn/work",
        f"{cc('slate', 'CONFIG    ')} /opt/Cairn/dispatch.yaml {'✓ API key set' if os.path.exists('/opt/Cairn/dispatch.yaml') else '✗ missing'}",
        f"{cc('slate', 'RESULTS   ')} {RESULT_PATH if os.path.exists(RESULT_PATH) else 'none saved yet'}",
        f"{cc('slate', 'APPROVAL  ')} y/N plan preview before every launch; no auto-run",
    ]
    print(panel("SYSTEM", lines, "lavender", "◈"))
    print()
    if TTY:
        ask("Press Enter to return")


def main():
    while True:
        clear()
        brand_header()
        print()
        menu = [
            f"{cc('ember', '01')}  {cc('bold', 'New Expedition')}    {cc('slate', 'choose target + objective, approve, discover')}",
            f"{cc('ember', '02')}  {cc('bold', 'Last Discovery')}   {cc('slate', 'open the saved fact graph dashboard')}",
            f"{cc('ember', '03')}  {cc('bold', 'System')}           {cc('slate', 'engine, sandbox, worker and key status')}",
            f"{cc('slate', '04')}  {cc('slate', 'Exit')}",
        ]
        print(panel("MAIN", menu, "indigo", "✦"))
        print()
        choice = ask("Navigate", "1")
        if choice is None:
            print()
            return 0
        if choice in ("1", "01"):
            start_operation()
            if TTY:
                ask("Press Enter to return")
        elif choice in ("2", "02"):
            view_last()
        elif choice in ("3", "03"):
            engine_view()
        elif choice in ("4", "04", "q", "quit", "exit"):
            print(f"\n  {cc('slate', 'The road is yours.')}\n")
            return 0
        else:
            print(f"  {cc('crimson', '✖')} Unknown option")


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print()
        sys.exit(130)
