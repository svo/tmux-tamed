import shutil
import subprocess


def executable(name: str) -> str:
    found = shutil.which(name)
    if found is None:
        raise FileNotFoundError(f"{name} is not on PATH")
    return found


def output_of(command: str, *arguments: str) -> str:
    completed = subprocess.run([executable(command), *arguments], check=False, capture_output=True, encoding="utf-8")
    return completed.stdout


def command_of(pid: int) -> str:
    return output_of("ps", "-ww", "-o", "args=", "-p", str(pid)).strip()


def state_of(pid: int) -> str:
    return output_of("ps", "-o", "stat=", "-p", str(pid)).strip()


def pids_matching(pattern: str) -> list[int]:
    return [int(pid) for pid in output_of("pgrep", "-f", pattern).split()]
