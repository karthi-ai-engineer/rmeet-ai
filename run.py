"""
One command for everything (standard library only, so it works before anything is installed).

  python run.py setup       create .venv and install requirements.txt (only when it changed)
  python run.py test        all offline tests (free, no keys needed): 4 test processes at low priority on 4 CPUs
                            --workers N: N processes (1 = one process); one file or test: one process
                            more arguments go to pytest, e.g. `python run.py test tests/unit/test_sync.py -x`
  python run.py check       live check with the real AI settings (costs a fraction of a cent)
  python run.py settings    show the AI provider, models and every limit in use (keys hidden)
  python run.py dashboard   AI usage dashboard on http://localhost:8600
  python run.py start       start the simulated Teams + Max in the background (builds the screens if needed)
  python run.py stop        stop them
  python run.py e2e         end-to-end tests (starts its own copies on free ports; slower; one process, low priority)
                            e.g. `python run.py e2e tests/e2e/test_hello_e2e.py`
  python run.py world       check Thirdwave's simulated world for today (facts proven / pending / problems)
  python run.py world-write write the full world's everyday messages with the AI model (--plan: just show the plan)
  python run.py models      download the models once: file reading (Docling, ~730 MB) + calls (voice, ~350 MB)
  python run.py search-quality   is the right piece in Max's top 8 for every planted fact? (needs `start`)
  python run.py memory-quality   does Max remember the planted memory scenarios right? (needs `start`; 3 runs)
  python run.py long-quality     long tasks with the checklist + notes, scored by code (needs `start`; on|off|both)
  python run.py plan-quality     decisions and plans: right tasks, owners, dates, reversals, privacy (needs `start`)
  python run.py mail-quality     email: right people and facts on the card, nothing outside or private (needs `start`)
  python run.py meeting-quality  meetings: right people / length / days, times by code, privacy (needs `start`)
  python run.py brief-quality    meeting briefs: skips, timing, must / never items, sources, agenda, caps (needs `start`)
  python run.py quality          the full R1 round with the real AI (Step 11): its own simulator + Max on free ports with
                                 a fresh copy of the read world, every set one by one, one report in data/quality/
                                 (~60 min, ~$1.75 of the weekly test budget; stops at [quality] round_budget_usd)
                                 e.g. `python run.py quality answers F230 F231` (one set, these items)
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import urllib.request
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV = ROOT / ".venv"
PY = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
REQS = ROOT / "requirements.txt"
STAMP = VENV / ".requirements.sha256"

TEST_WORKERS = 4    # `run.py test` runs this many test processes (--workers N)
TEST_CPUS = 4       # tests and quality runs use at most this many CPUs, at below-normal priority
THREAD_VARS = ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS",
               "VECLIB_MAXIMUM_THREADS")   # OCR, Docling (ONNX Runtime, PyTorch) and NumPy: one thread each


def say(msg: str) -> None:
    print(f"[run] {msg}", flush=True)


def child_env() -> dict:
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"   # Windows consoles otherwise choke on non-ASCII
    env["PYTHONUTF8"] = "1"
    return env


def setup() -> None:
    if sys.version_info < (3, 12):
        sys.exit(f"Python 3.12+ needed, this is {sys.version.split()[0]}")
    if not PY.exists():
        say("creating .venv ...")
        venv.create(VENV, with_pip=True)
    want = hashlib.sha256(REQS.read_bytes()).hexdigest()
    have = STAMP.read_text().strip() if STAMP.exists() else ""
    if want != have:
        say("installing requirements.txt ...")
        subprocess.run([str(PY), "-m", "pip", "install", "-q", "--disable-pip-version-check", "-r", str(REQS)],
                       check=True, cwd=ROOT)
        STAMP.write_text(want)
    else:
        say("libraries up to date")
    env_file = ROOT / ".env"
    if not env_file.exists():
        say("no .env yet: copy .env.example to .env and paste your AI key")


def run_py(*args: str, env: dict | None = None) -> int:
    return subprocess.run([str(PY), *args], cwd=ROOT, env={**child_env(), **(env or {})}).returncode


# ---------------------------------------------------------------- tests: light on the PC

def limit_this_process(cpus: int = TEST_CPUS) -> None:
    """Tests share the PC with your own apps (a full run once froze the laptop): below-normal priority, at most
    `cpus` CPUs (the last ones; Windows does most of its own work on the first), one thread per maths library.
    Every child process (pytest workers, Edge, Max, the simulator) inherits all three."""
    for name in THREAD_VARS:
        os.environ[name] = "1"
    try:
        if os.name == "nt":
            import ctypes

            k32 = ctypes.WinDLL("kernel32", use_last_error=True)
            k32.GetCurrentProcess.restype = ctypes.c_void_p
            me = ctypes.c_void_p(k32.GetCurrentProcess())
            if not k32.SetPriorityClass(me, 0x4000):                       # BELOW_NORMAL_PRIORITY_CLASS
                say(f"could not lower the tests' priority (Windows error {ctypes.get_last_error()})")
            own, system = ctypes.c_size_t(), ctypes.c_size_t()
            if k32.GetProcessAffinityMask(me, ctypes.byref(own), ctypes.byref(system)):
                bits = [i for i in range(64) if own.value >> i & 1]
                mask = sum(1 << i for i in bits[-cpus:])
                if not k32.SetProcessAffinityMask(me, ctypes.c_size_t(mask)):
                    say(f"could not limit the tests to {cpus} CPUs (Windows error {ctypes.get_last_error()})")
        else:
            os.nice(10)
            if hasattr(os, "sched_setaffinity"):
                os.sched_setaffinity(0, set(sorted(os.sched_getaffinity(0))[-cpus:]))
    except (OSError, AttributeError) as e:
        say(f"could not limit the tests ({e}): they may use more of the PC")


def _is_target(arg: str) -> bool:
    """A test file, folder or single test given on the command line (not an option or an option's value)."""
    a = arg.replace("\\", "/")
    head = a.split("::", 1)[0]      # "file.py::test" is a test; "ignore::DeprecationWarning" (a -W value) is not
    return not a.startswith("-") and (head.endswith(".py") or head.rstrip("/").startswith("tests"))


def pytest_args(kind: str, args: list[str]) -> list[str]:
    """The pytest command for `run.py test` ("unit") or `run.py e2e` ("e2e"). Unit: -n 4 --dist loadfile (one test
    file stays on one worker: its shared world is set up once, its tests keep their order); --workers N changes the
    4, 1 = one process; a single file or test runs in one process. E2E: always one process. Other arguments go to
    pytest as they are."""
    rest, workers, i = [], TEST_WORKERS, 0
    while i < len(args):
        a = args[i]
        if a == "--workers" or a.startswith("--workers="):
            value = a.split("=", 1)[1] if "=" in a else (args[i + 1] if i + 1 < len(args) else "")
            i += 1 if "=" in a else 2
            if not value.isdigit() or int(value) < 1:
                sys.exit(f"--workers needs a number of test processes (1 or more), not {value!r}")
            workers = int(value)
            continue
        rest.append(a)
        i += 1
    targets = [a for a in rest if _is_target(a)]
    if kind == "e2e":
        return ["-m", "pytest", *([] if targets else ["tests/e2e"]), *rest]
    single = len(targets) == 1 and ("::" in targets[0] or (ROOT / targets[0]).is_file())
    own_n = any(a == "-n" or a.startswith(("-n=", "--numprocesses")) for a in rest)
    split = [] if workers == 1 or single or own_n else ["-n", str(workers), "--dist", "loadfile"]
    return ["-m", "pytest", *split, *rest]


def run_tests(kind: str, args: list[str]) -> int:
    """Unit or e2e tests. Their temp files (TEMP/TMP of every child) go to data/test-tmp/<kind>/, emptied first
    (a file still locked is skipped); unit and e2e have their own, so one never wipes a running other."""
    from tests.sandbox import tmp_for

    tmp = tmp_for(kind)
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True, exist_ok=True)
    return run_py(*pytest_args(kind, args), env={"TEMP": str(tmp), "TMP": str(tmp)})


# ---------------------------------------------------------------- start / stop
SIM_PORT, BOT_PORT, VOICE_PORT = 5100, 3978, 8400
WEB = ROOT / "teams_sim" / "web"


def free_port() -> int:
    """A free local TCP port (the e2e tests and the quality round start their own copies on such ports)."""
    import socket

    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def is_up(url: str) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=1) as r:
            return r.status < 500
    except Exception:
        return False


def build_screens() -> None:
    """Build the Teams screens when the source is newer than the last build."""
    dist = WEB / "dist" / "index.html"
    newest = max(p.stat().st_mtime for p in [*(WEB / "src").rglob("*"), WEB / "index.html", WEB / "package.json"])
    if dist.exists() and dist.stat().st_mtime >= newest:
        return
    npm = "npm.cmd" if os.name == "nt" else "npm"
    if not (WEB / "node_modules").exists():
        say("installing the screens' libraries (npm ci) ...")
        subprocess.run([npm, "ci", "--silent"], cwd=WEB, check=True)
    say("building the screens ...")
    subprocess.run([npm, "run", "build", "--silent"], cwd=WEB, check=True, stdout=subprocess.DEVNULL)


OUR_MODULES = ("teams_sim.server", "max.app", "voice.server")

# Model files for calls (Step 12): not in git. Kokoro (Max's voice) and Silero (is someone talking?), with their
# sha256 so a broken or changed download is refused. On a PC that has the prototype, Kokoro is copied from there.
VOICE_MODELS = ROOT / "voice" / "models"
VOICE_FILES = {
    "kokoro-v1.0.onnx": ("https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx",
                         "7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5"),
    "voices-v1.0.bin": ("https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin",
                        "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d"),
    "silero_vad.onnx": ("https://raw.githubusercontent.com/snakers4/silero-vad/master/src/silero_vad/data/silero_vad.onnx",
                        "f6f4407b41e05e277e7f5cfd9b9ae957b1dfe763c6076a934734c0b448e09b31"),   # 7 Dec 2026
}
PROTOTYPE_MODELS = ROOT.parent / "max-demo" / "local_tts" / "models"


def sha256_of(path: Path) -> str:
    import hashlib

    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def voice_models() -> int:
    """Puts the call model files in voice/models/ (copy from the prototype when it has them, else download)."""
    VOICE_MODELS.mkdir(parents=True, exist_ok=True)
    bad = 0
    for name, (url, sha) in VOICE_FILES.items():
        dest = VOICE_MODELS / name
        if dest.exists() and (not sha or sha256_of(dest) == sha):
            say(f"{name}: ok")
            continue
        local = PROTOTYPE_MODELS / name
        tmp = dest.with_suffix(dest.suffix + ".part")
        if local.exists():
            say(f"{name}: copying from the prototype ...")
            shutil.copyfile(local, tmp)
        else:
            say(f"{name}: downloading {url} ...")
            urllib.request.urlretrieve(url, tmp)
        got = sha256_of(tmp)
        if sha and got != sha:
            tmp.unlink(missing_ok=True)
            say(f"{name}: wrong file (sha256 {got}); not kept")
            bad += 1
            continue
        tmp.replace(dest)
        say(f"{name}: ok" + ("" if sha else f" (sha256 {got}: add it to VOICE_FILES)"))
    return 1 if bad else 0


def models() -> int:
    from max.knowledge.extract import prepare_models

    print("models in", prepare_models())
    return voice_models()


def listeners(port: int) -> set[int]:
    """Process ids listening on this local TCP port (IPv4 and IPv6; works in any Windows language)."""
    if os.name == "nt":
        out = subprocess.run(["netstat", "-ano"], capture_output=True, text=True, errors="replace").stdout
        found = set()
        for p in (line.split() for line in out.splitlines()):
            # TCP  <local>  <remote>  <state>  <pid>; a listening socket has no remote address ("...:0")
            if len(p) == 5 and p[0] == "TCP" and p[2].endswith(":0") and p[1].rsplit(":", 1)[-1] == str(port):
                found.add(int(p[4]))
        return found
    out = subprocess.run(["lsof", "-t", f"-iTCP:{port}", "-sTCP:LISTEN"], capture_output=True, text=True).stdout
    return {int(x) for x in out.split()}


def is_ours(pid: int) -> bool:
    """True only for our own programs (python -m teams_sim.server / max.app / voice.server), never another app."""
    if os.name == "nt":
        cmd = ["powershell", "-NoProfile", "-Command",
               f"(Get-CimInstance Win32_Process -Filter 'ProcessId={pid}').CommandLine"]
    else:
        cmd = ["ps", "-p", str(pid), "-o", "args="]
    line = subprocess.run(cmd, capture_output=True, text=True, errors="replace").stdout
    return any(m in line for m in OUR_MODULES)


def start() -> int:
    sim_up = is_up(f"http://127.0.0.1:{SIM_PORT}/api/state?as=prince")
    max_up = is_up(f"http://127.0.0.1:{BOT_PORT}/health")
    if sim_up and max_up:
        say(f"already running: http://localhost:{SIM_PORT}")
        return 0
    busy = [port for port in (SIM_PORT, BOT_PORT) if listeners(port)]
    if busy:
        say(f"port {', '.join(map(str, busy))} is in use (half running, or another program). "
            "Run `python run.py stop` or free the port, then start again.")
        return 1
    build_screens()
    logs = ROOT / "data" / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    from teams_sim.cloud.bot_connector import guid

    env = {**child_env(), "TEAMS_SIM_PORT": str(SIM_PORT), "BOT_PORT": str(BOT_PORT),
           "MAX_BOT_URL": f"http://127.0.0.1:{BOT_PORT}/api/messages", "VOICE_PORT": str(VOICE_PORT)}
    # the simulated Teams: Max's home team is Product Planning (Prince sets Max up), Karthi is an extra admin;
    # your own .env wins (a set environment variable would override it, so only when .env has none)
    own = (ROOT / ".env").read_text(encoding="utf-8") if (ROOT / ".env").exists() else ""
    import secrets

    for name, value in (("MAX_HOME_TEAM", guid("team", "planning")), ("MAX_SETUP_ADMINS", guid("user", "karthi")),
                        ("CALL_SOCKET_KEY", secrets.token_urlsafe(24)),        # Step 12: new each start
                        ("VOICE_URL", f"http://127.0.0.1:{VOICE_PORT}")):
        if not re.search(rf"^\s*{name}\s*=\s*\S", own, re.M):      # a real value (not the commented example)
            env.setdefault(name, value)
    # Step 12: the call side and Max must share these; only Max reads .env itself, so a value set there is passed on
    for name in ("CALL_SOCKET_KEY", "VOICE_URL", "VOICE_NAME"):
        found = re.search(rf"^\s*{name}\s*=\s*(\S.*?)\s*$", own, re.M)
        if found:
            env[name] = found.group(1).strip().strip('"').strip("'")
    flags = (subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS) if os.name == "nt" else 0
    for name, module in (("teams_sim", "teams_sim.server"), ("max", "max.app")):
        out = open(logs / f"{name}.out", "a", encoding="utf-8")
        subprocess.Popen([str(PY), "-m", module], cwd=ROOT, env=env, stdout=out, stderr=subprocess.STDOUT,
                         creationflags=flags, start_new_session=os.name != "nt")
    for name, url in (("simulated Teams", f"http://127.0.0.1:{SIM_PORT}/api/state?as=prince"),
                      ("Max", f"http://127.0.0.1:{BOT_PORT}/health")):
        for _ in range(100):
            if is_up(url):
                break
            time.sleep(0.2)
        else:
            say(f"{name} did not start: see data/logs/ (teams_sim.out, max.out)")
            stop()
            return 1
    start_voice(env, logs, flags)
    say(f"running. Open http://localhost:{SIM_PORT}   (stop: python run.py stop)")
    return 0


def start_voice(env: dict, logs: Path, flags: int) -> None:
    """Max's local voice (Step 12). Never fatal: without it Max answers in the chat only."""
    url = f"http://127.0.0.1:{VOICE_PORT}/health"
    if is_up(url):
        return
    if listeners(VOICE_PORT):
        say(f"voice: port {VOICE_PORT} is used by another program; Max answers calls in the chat only")
        return
    out = open(logs / "voice.out", "a", encoding="utf-8")
    subprocess.Popen([str(PY), "-m", "voice.server"], cwd=ROOT, env=env, stdout=out, stderr=subprocess.STDOUT,
                     creationflags=flags, start_new_session=os.name != "nt")
    for _ in range(100):
        if is_up(url):
            try:
                with urllib.request.urlopen(url, timeout=2) as r:
                    if not json.loads(r.read()).get("model"):
                        say("voice: no model files (python run.py models); Max answers calls in the chat only")
            except Exception:
                pass
            return
        time.sleep(0.2)
    say("voice: did not start (see data/logs/voice.out); Max answers calls in the chat only")


def stop() -> int:
    """Stops our programs (found by their port, checked by their command line; never anything else)."""
    stopped = 0
    for name, port in (("simulated Teams", SIM_PORT), ("Max", BOT_PORT), ("voice", VOICE_PORT)):
        for pid in listeners(port):
            if not is_ours(pid):
                say(f"port {port} is used by another program (pid {pid}): left alone")
                continue
            try:
                os.kill(pid, signal.SIGTERM)
                stopped += 1
                say(f"stopped {name}")
            except OSError:
                pass
    if not stopped:
        say("nothing running")
    return 0


def e2e() -> int:
    build_screens()  # the browser tests must test the current screens
    return run_tests("e2e", sys.argv[2:])


COMMANDS = {
    "setup": lambda: 0,
    "test": lambda: run_tests("unit", sys.argv[2:]),
    "check": lambda: run_py("-m", "max.llm.check"),
    "settings": lambda: run_py("-m", "max.config"),
    "dashboard": lambda: run_py("-m", "ai_usage.dashboard"),
    "start": start,
    "stop": stop,
    "e2e": e2e,
    "world": lambda: run_py("-m", "world.check"),
    "world-write": lambda: run_py("-m", "world.make.write_messages", *sys.argv[2:]),
    "search-quality": lambda: run_py("-m", "tests.search_quality", *sys.argv[2:]),
    "answer-quality": lambda: run_py("-m", "tests.answer_quality", *sys.argv[2:]),
    "followup-quality": lambda: run_py("-m", "tests.followup_quality"),
    "memory-quality": lambda: run_py("-m", "tests.memory_quality", *sys.argv[2:]),
    "long-quality": lambda: run_py("-m", "tests.long_task_quality", *sys.argv[2:]),
    "plan-quality": lambda: run_py("-m", "tests.plan_quality"),
    "mail-quality": lambda: run_py("-m", "tests.mail_quality"),          # Step 9c
    "meeting-quality": lambda: run_py("-m", "tests.meeting_quality"),      # Step 9d
    "brief-quality": lambda: run_py("-m", "tests.brief_quality"),          # Step 9e
    "quality": lambda: run_py("-m", "tests.quality_round", *sys.argv[2:]),  # Step 11: the full R1 round
    "models": models,                                                      # Docling + call models (Step 12)
}


def main() -> None:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "help"
    if cmd not in COMMANDS:
        print(__doc__)
        sys.exit(0 if cmd in ("help", "-h", "--help") else 2)
    setup()
    if cmd in ("test", "e2e", "quality") or cmd.endswith("-quality"):
        limit_this_process()
    try:
        sys.exit(COMMANDS[cmd]())
    except KeyboardInterrupt:
        say("stopped")


if __name__ == "__main__":
    main()
