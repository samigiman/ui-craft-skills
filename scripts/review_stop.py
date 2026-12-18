"""Opt-in Stop adapter for authorized edits to existing skill documentation (POSIX)."""
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shlex
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
SKILL = re.compile(r"skills/[a-z0-9-]+/SKILL\.md")
ACTION = {"decision": "block", "reason": (
    "The local structure check failed. Make one reversible Markdown or frontmatter "
    "correction within the originally authorized skill document only. Preserve its "
    "identity and purpose. Do not change the tests, checker, access settings or hooks. "
    "Do not perform external actions. If the cause or permission is unclear, stop "
    "and report the failure. The next check will verify the change.")}
OMIT = {".git", ".venv", "__pycache__", ".pytest_cache", ".DS_Store"}


def require(condition):
    if not condition:
        raise ValueError("incomplete")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_json(path):
    require(not path.is_symlink() and path.stat().st_size <= 262144)
    return json.loads(path.read_bytes())


def write_json(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", delete=False) as temp:
        json.dump(data, temp, sort_keys=True)
    os.replace(temp.name, path)


def overview(root, copy_to=None):
    # Only known, small, regular project files enter the test copy.
    inventory = {}
    size = 0
    for top, dirs, names in os.walk(root, onerror=raise_io):
        dirs[:] = [name for name in dirs if name not in OMIT]
        require(all(not (Path(top) / name).is_symlink() for name in dirs))
        for name in dirs:
            require(len(inventory) < 256)
            relative = (Path(top) / name).relative_to(root).as_posix()
            inventory[relative + "/"] = "directory"
            if copy_to is not None:
                (copy_to / relative).mkdir(parents=True, exist_ok=True)
        for name in names:
            if name in OMIT or name.endswith((".pyc", ".pyo")):
                continue
            p = Path(top) / name
            relative = p.relative_to(root).as_posix()
            require(not name.startswith(".env") and not p.is_symlink() and p.is_file())
            require(p.stat().st_nlink == 1 and p.stat().st_size <= 2_000_000)
            require(p.suffix in (".md", ".py", ".yaml", ".yml", ".svg", ".json", ".toml")
                    or relative in ("requirements-dev.txt", "LICENSE", ".gitignore", ".github/CODEOWNERS"))
            data = p.read_bytes()
            size += len(data)
            require(size <= 8_000_000 and len(inventory) < 256)
            inventory[relative] = digest(data)
            if copy_to is not None:
                out = copy_to / relative
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(data)
    return inventory


def raise_io(error):
    raise error


def verify(root, expected):
    with tempfile.TemporaryDirectory(prefix="review-check-") as tmp:
        sample = Path(tmp) / "project"
        require(root not in sample.parents and overview(root, sample) == expected)
        run = subprocess.run(
            [sys.executable, "-I", "-B", "scripts/check.py"], cwd=sample,
            env={"HOME": tmp, "TMPDIR": tmp, "LANG": "C.UTF-8"},
            stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            stdout=subprocess.PIPE, timeout=25, check=False,
        )
        require(overview(root) == expected)
        result = json.loads(run.stdout)
        if run.returncode == 0 and result == {"status": "pass", "code": "ok"}:
            return "ok"
        if run.returncode == 1 and result == {"status": "fail", "code": "validation"}:
            return "validation"
        return "incomplete"


def prepare(destination, preview=False):
    root = Path.cwd().resolve()
    target = Path(destination)
    require(HERE == root / "scripts" and target.is_absolute() and target.resolve() == target)
    require(root not in target.parents and root != target and os.name == "posix")
    adapter = target / "review_stop.py"
    command = shlex.join([sys.executable, "-I", "-B", str(adapter), "stop"])
    snippet = {"hooks": {"Stop": [{"hooks": [{"type": "command", "command": command, "timeout": 35}]}]}}
    if preview:
        return snippet
    baseline = overview(root)
    require(verify(root, baseline) == "ok")
    target.mkdir(mode=0o700, exist_ok=False)
    adapter.write_bytes(Path(__file__).read_bytes())
    write_json(target / "baseline.json", {"root": str(root), "files": baseline})
    return snippet


def arm(path, config, root):
    require(SKILL.fullmatch(path) and path in config["files"])
    require(overview(root) == config["files"])
    task = secrets.token_hex(16)
    directory = HERE / task
    directory.mkdir(mode=0o700)
    write_json(directory / "state.json", {
        "file": path, "session": None, "started": int(time.time()),
        "retries": 0, "status": "pending", "code": "not_run", "events": []})
    return {"task": task}


def handle(event, state, config, root):
    require(event["hook_event_name"] == "Stop" and event["cwd"] == str(root))
    require(type(event["stop_hook_active"]) is bool)
    session = event["session_id"]
    require(isinstance(session, str) and 0 < len(session) <= 512)
    session_key = digest(session.encode())
    require(state["session"] in (None, session_key))
    state["session"] = session_key
    require(0 <= time.time() - state["started"] < 3600)
    current = overview(root)
    path = state["file"]
    original = config["files"]
    require(path in current and (current | {path: original[path]}) == original)
    changed = current[path]
    if changed == original[path]:
        if state["events"]:
            state.update(status="fail", code="reverted")
        return {}
    if any(item["sha256"] == changed for item in state["events"]):
        state.update(status="fail", code="no_progress")
        return {}
    code = verify(root, current)
    state["events"].append({"sha256": changed, "code": code, "time": int(time.time())})
    if code == "ok":
        state.update(status="pass", code=code)
    elif code == "validation":
        if state["retries"] >= 3:
            state.update(status="fail", code="limit")
        else:
            state.update(status="pending", code=code, retries=state["retries"] + 1)
            return ACTION
    else:
        state.update(status="incomplete", code="check_unavailable")
    return {}


def main(args):
    if len(args) == 2 and args[0] in ("prepare", "snippet"):
        return prepare(args[1], preview=args[0] == "snippet"), 0
    require(HERE.stat().st_uid == os.getuid() and HERE.stat().st_mode & 0o077 == 0)
    config = read_json(HERE / "baseline.json")
    root = Path(config["root"])
    require(root == Path.cwd().resolve())
    if args == ["ready"]:
        require(overview(root) == config["files"])
        return {"status": "ready"}, 0
    if len(args) == 2 and args[0] == "arm":
        return arm(args[1], config, root), 0
    require(args in (["status"], ["stop"]))
    task = os.environ.get("UI_REVIEW_TASK", "")
    require(re.fullmatch("[0-9a-f]{32}", task))
    directory = HERE / task
    require(not directory.is_symlink())
    file = directory / "state.json"
    # Serialize calls across the same task. A crash leaves pending evidence only.
    import fcntl
    with (directory / "lock").open("ab") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        state = read_json(file)
        if args == ["status"]:
            if state["status"] == "pass":
                last = state["events"][-1]
                expected = config["files"] | {state["file"]: last["sha256"]}
                if last["code"] != "ok" or overview(root) != expected:
                    state.update(status="incomplete", code="stale")
            return state, {"pass": 0, "fail": 1}.get(state["status"], 2)
        if state["status"] != "pending":
            return {}, 0
        try:
            payload = sys.stdin.buffer.read(1_048_577)
            require(len(payload) <= 1_048_576)
            event = json.loads(payload)
            decision = handle(event, state, config, root)
        except (ValueError, KeyError, TypeError, OSError, subprocess.TimeoutExpired, RecursionError):
            state.update(status="incomplete", code="scope_or_evidence")
            decision = {}
        write_json(file, state)
        return decision, 0


if __name__ == "__main__":
    args = sys.argv[1:]
    try:
        response, rc = main(args)
    except (ValueError, OSError, KeyError, TypeError, RecursionError, subprocess.TimeoutExpired):
        response, rc = ({}, 0) if args == ["stop"] else ({"status": "incomplete", "code": "unavailable"}, 2)
    print(json.dumps(response))
    raise SystemExit(rc)
