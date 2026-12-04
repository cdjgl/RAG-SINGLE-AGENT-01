"""本地启动入口：拉起服务、打开浏览器，退出时清理子进程与端口。"""

from __future__ import annotations

import argparse
import atexit
import os
import subprocess
import sys
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def listening_pids(port: int) -> list[int]:
    """返回占用指定 TCP 端口的进程号。"""
    try:
        result = subprocess.run(
            ["netstat", "-ano", "-p", "TCP"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except OSError:
        return []

    pids: set[int] = set()
    for line in result.stdout.splitlines():
        parts = line.split()
        if len(parts) < 5 or parts[-2].upper() != "LISTENING":
            continue
        if parts[1].endswith(f":{port}") and parts[-1].isdigit():
            pids.add(int(parts[-1]))
    return sorted(pids)


def kill_pids(pids: list[int]) -> None:
    for pid in pids:
        if pid == os.getpid():
            continue
        subprocess.run(
            ["taskkill", "/PID", str(pid), "/F", "/T"],
            capture_output=True,
            check=False,
        )


def stop_port(port: int) -> None:
    pids = listening_pids(port)
    if not pids:
        print(f"端口 {port} 空闲。")
        return
    print(f"结束占用端口 {port} 的进程：{pids}")
    kill_pids(pids)


def _cleanup(proc: subprocess.Popen, port: int) -> None:
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
    pids = listening_pids(port)
    kill_pids([pid for pid in pids if pid != proc.pid])


def run_server(port: int, *, open_browser: bool = True, reload: bool = False) -> int:
    existing = listening_pids(port)
    if existing:
        print(f"端口 {port} 已被进程 {existing} 占用，请先运行 stop.bat。")
        return 1

    cmd = [sys.executable, "-m", "uvicorn", "app.api.server:app", "--host", "0.0.0.0", "--port", str(port)]
    if reload:
        cmd.append("--reload")
    proc = subprocess.Popen(cmd, cwd=ROOT)
    atexit.register(_cleanup, proc, port)

    if open_browser:
        time.sleep(1.5)
        webbrowser.open(f"http://127.0.0.1:{port}")

    try:
        return proc.wait()
    except KeyboardInterrupt:
        return 130
    finally:
        _cleanup(proc, port)


def run_cli() -> int:
    return subprocess.run([sys.executable, "-m", "app.cli"], cwd=ROOT, check=False).returncode


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="RAG 平台本地启动器")
    parser.add_argument("--mode", choices=["server", "cli", "stop"], default="server")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--reload", action="store_true")
    args = parser.parse_args(argv)

    if args.mode == "server":
        return run_server(args.port, open_browser=not args.no_browser, reload=args.reload)
    if args.mode == "cli":
        return run_cli()
    stop_port(args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
