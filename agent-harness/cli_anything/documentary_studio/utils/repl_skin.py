"""CLI-Anything unified REPL skin tailored for Documentary Studio AI."""
from __future__ import annotations

from pathlib import Path
from typing import Iterable, Mapping


class ReplSkin:
    """Clean branded terminal formatting + interactive prompt for Documentary Studio AI."""

    CYAN = "\033[96m"
    INDIGO = "\033[94m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    RED = "\033[91m"
    DIM = "\033[2m"
    BOLD = "\033[1m"
    RESET = "\033[0m"

    def __init__(self, software: str = "documentary-studio", version: str = "1.0.0") -> None:
        self.software = software
        self.version = version

    def skill_path(self) -> Path | None:
        # Prefer repo-root canonical skills/cli-anything-documentary-studio/SKILL.md per CLI-Anything v0.2+
        here = Path(__file__).resolve()
        for parent in here.parents:
            cand = parent / "skills" / f"cli-anything-{self.software}" / "SKILL.md"
            if cand.exists():
                return cand
        pkg_copy = here.parents[1] / "skills" / "SKILL.md"
        return pkg_copy if pkg_copy.exists() else None

    def print_banner(self) -> None:
        skill = self.skill_path()
        print(f"{self.CYAN}{self.BOLD}╭──────────────────────────────────────────────────────────────╮{self.RESET}")
        print(f"{self.CYAN}{self.BOLD}│  Documentary Studio AI — CLI-Anything Harness v{self.version:<14}│{self.RESET}")
        print(f"{self.CYAN}{self.BOLD}╰──────────────────────────────────────────────────────────────╯{self.RESET}")
        if skill:
            print(f"{self.DIM}  SKILL.md: {skill}{self.RESET}")
        print(f"{self.DIM}  Type 'help' for commands, '--json' on any subcommand, or 'exit' to quit.{self.RESET}\n")

    def prompt_text(self, project_name: str | None = None) -> str:
        ctx = f" [{project_name}]" if project_name else ""
        return f"dsai{ctx}> "

    def success(self, msg: str) -> None:
        print(f"{self.GREEN}✓{self.RESET} {msg}")

    def error(self, msg: str) -> None:
        print(f"{self.RED}✗{self.RESET} {msg}")

    def warning(self, msg: str) -> None:
        print(f"{self.YELLOW}⚠{self.RESET} {msg}")

    def info(self, msg: str) -> None:
        print(f"{self.CYAN}●{self.RESET} {msg}")

    def status(self, key: str, value: object) -> None:
        print(f"  {self.DIM}{key}:{self.RESET} {value}")

    def table(self, headers: list[str], rows: Iterable[list[object]]) -> None:
        rows_list = [[str(cell) for cell in r] for r in rows]
        widths = [len(h) for h in headers]
        for r in rows_list:
            for i, cell in enumerate(r[: len(widths)]):
                widths[i] = max(widths[i], min(54, len(cell)))
        fmt = "  " + "  ".join(f"{{:<{w}}}" for w in widths)
        print(self.BOLD + fmt.format(*headers) + self.RESET)
        print("  " + "  ".join("─" * w for w in widths))
        for r in rows_list:
            clipped = [c[:51] + "..." if len(c) > 54 else c for c in r[: len(widths)]]
            print(fmt.format(*clipped))

    def help(self, commands: Mapping[str, str]) -> None:
        print(f"\n{self.BOLD}Available Commands:{self.RESET}")
        for cmd, desc in commands.items():
            print(f"  {self.CYAN}{cmd:<34}{self.RESET} {desc}")
        print()

    def print_goodbye(self) -> None:
        print(f"{self.DIM}Session closed. Original media & SQLite WAL state preserved.{self.RESET}")
