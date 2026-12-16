"""Git storage wrapper using the standard library subprocess module."""

from __future__ import annotations

from pathlib import Path
import subprocess

from .models import CommitRecord


class GitStoreError(RuntimeError):
    """Raised when a Git CLI operation fails."""


class GitStore:
    """Manages Git initialization, commits, history, diffs, and point-in-time reads."""

    def __init__(self, root: Path) -> None:
        self.root = Path(root).resolve()

    def _run(self, args: list[str], *, check: bool = True) -> subprocess.CompletedProcess[str]:
        proc = subprocess.run(
            ["git", *args],
            cwd=str(self.root),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        if check and proc.returncode != 0:
            detail = (proc.stderr or proc.stdout).strip() or f"exit code {proc.returncode}"
            raise GitStoreError(f"git {' '.join(args)} failed: {detail}")
        return proc

    def is_repo(self) -> bool:
        return (self.root / ".git").exists()

    def ensure_identity(self) -> None:
        """Set repository-local Git identity if neither local nor global config provides one."""
        name_proc = self._run(["config", "user.name"], check=False)
        email_proc = self._run(["config", "user.email"], check=False)
        if not name_proc.stdout.strip():
            self._run(["config", "--local", "user.name", "Context Vault"])
        if not email_proc.stdout.strip():
            self._run(["config", "--local", "user.email", "vault@localhost"])

    def init(self, default_branch: str = "main") -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        if not self.is_repo():
            proc = self._run(["init", "-b", default_branch], check=False)
            if proc.returncode != 0:
                self._run(["init"])
                self._run(["checkout", "-b", default_branch], check=False)
        self.ensure_identity()

    def has_commits(self) -> bool:
        if not self.is_repo():
            return False
        proc = self._run(["rev-parse", "--verify", "HEAD"], check=False)
        return proc.returncode == 0

    def commit_paths(self, paths: list[str] | None, message: str) -> CommitRecord | None:
        """Stage paths (or all changes when None) and commit if anything changed."""
        if not self.is_repo():
            return None
        self.ensure_identity()
        if paths:
            self._run(["add", "-A", "--", *paths])
        else:
            self._run(["add", "-A"])

        diff_proc = self._run(["diff", "--cached", "--quiet"], check=False)
        if diff_proc.returncode == 0:
            return None

        self._run(["commit", "-m", message])
        records = self.log(limit=1)
        return records[0] if records else None

    def log(self, rel_path: str | None = None, limit: int = 20) -> list[CommitRecord]:
        if not self.has_commits():
            return []
        fmt = "%H%x1f%h%x1f%an%x1f%aI%x1f%s"
        args = ["log", f"-n{max(1, limit)}", f"--format={fmt}"]
        if rel_path:
            args.extend(["--", rel_path])
        proc = self._run(args)
        records: list[CommitRecord] = []
        for line in proc.stdout.splitlines():
            if not line.strip():
                continue
            parts = line.split("\x1f", 4)
            if len(parts) != 5:
                continue
            records.append(
                CommitRecord(
                    sha=parts[0],
                    short_sha=parts[1],
                    author=parts[2],
                    date=parts[3],
                    message=parts[4],
                )
            )
        return records

    def show_file(self, sha: str, rel_path: str) -> str:
        if not self.has_commits():
            raise GitStoreError("Repository has no commits yet.")
        normalized = rel_path.replace("\\", "/")
        proc = self._run(["show", f"{sha}:{normalized}"])
        return proc.stdout

    def diff(self, rel_path: str | None = None, base: str = "HEAD~1", target: str = "HEAD") -> str:
        if not self.has_commits():
            return ""
        args = ["diff", base, target]
        if rel_path:
            args.extend(["--", rel_path])
        proc = self._run(args, check=False)
        if proc.returncode != 0:
            return ""
        return proc.stdout

    def status_files(self) -> list[str]:
        if not self.is_repo():
            return []
        proc = self._run(["status", "--porcelain"])
        return [line[3:].strip() for line in proc.stdout.splitlines() if line.strip()]
