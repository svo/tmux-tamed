import re
import shutil
import subprocess
from collections.abc import Sequence

EXTENDED_REGEX_SPECIALS = re.compile(r"[.\[\\()*+?{|^$]")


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


def children_of(parent: int) -> list[int]:
    return [int(pid) for pid in output_of("pgrep", "-P", str(parent)).split()]


def literal(text: str) -> str:
    return EXTENDED_REGEX_SPECIALS.sub(lambda special: f"\\{special.group()}", text)


def pids_matching(pattern: str, parents: Sequence[int] = ()) -> list[int]:
    parent_filter = ("-P", ",".join(str(parent) for parent in parents)) if parents else ()
    return [int(pid) for pid in output_of("pgrep", *parent_filter, "-f", pattern).split()]
