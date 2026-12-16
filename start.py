"""Start backend, frontend, and maintenance scheduler in separate processes."""

import os
import signal
import subprocess
import sys


def main() -> None:
    commands = [
        [sys.executable, "-m", "uvicorn", "backend.main:app"],
        [sys.executable, "-m", "streamlit", "run", "frontend/app.py"],
        [sys.executable, "-m", "maintenance.main"],
    ]
    processes = [
        subprocess.Popen(command, env=os.environ.copy()) for command in commands
    ]
    try:
        for process in processes:
            code = process.wait()
            if code:
                raise SystemExit(code)
    except KeyboardInterrupt:
        pass
    finally:
        for process in processes:
            if process.poll() is None:
                process.terminate()
        for process in processes:
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()


if __name__ == "__main__":
    main()

