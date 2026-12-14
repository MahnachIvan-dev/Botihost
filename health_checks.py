"""Read-only, bounded preflight checks for uploaded Python projects."""

from __future__ import annotations

import ast
import os
from pathlib import Path


_EXCLUDED_DIRS = {
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
}
_DEFAULT_MAX_SOURCE_BYTES = 2 * 1024 * 1024


def _project_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for current, dirs, names in os.walk(root, followlinks=False):
        base = Path(current)
        dirs[:] = [
            name for name in dirs
            if name not in _EXCLUDED_DIRS and not (base / name).is_symlink()
        ]
        for name in names:
            path = base / name
            try:
                if not path.is_symlink() and path.is_file():
                    files.append(path)
            except OSError:
                continue
    return files


def inspect_project(
    project_dir: str | Path,
    entry_point: str,
    project_size_bytes: int,
    max_project_bytes: int,
    max_source_bytes: int = _DEFAULT_MAX_SOURCE_BYTES,
) -> list[tuple[str, str]]:
    """Return ``(level, message)`` checks without executing uploaded code.

    Syntax parsing is capped to a small source file to keep the check responsive.
    Levels are ``ok``, ``info``, ``warn`` and ``error`` for presentation by the bot.
    """
    root = Path(project_dir)
    if root.is_symlink():
        return [("error", "Папка проекта не должна быть символической ссылкой.")]
    if not root.is_dir():
        return [("error", "Папка проекта не найдена.")]

    root_resolved = root.resolve()
    files = _project_files(root)
    python_files = [path for path in files if path.suffix.lower() == ".py"]
    requirement_files = [
        path for path in files
        if path.name.lower().startswith("requirements") and path.name.lower().endswith(".txt")
    ]
    checks: list[tuple[str, str]] = []

    if python_files:
        checks.append(("ok", f"Python-файлов найдено: {len(python_files)}."))
    else:
        checks.append(("error", "В проекте нет Python-файлов (.py)."))

    relative_entry = str(entry_point or "").strip().replace("\\", "/")
    rel_path = Path(relative_entry) if relative_entry else None
    if (
        rel_path is None
        or rel_path.is_absolute()
        or ".." in rel_path.parts
        or rel_path.suffix.lower() != ".py"
    ):
        checks.append(("error", "Точка входа не задана или указывает за пределы проекта."))
    else:
        candidate = root / rel_path
        resolved = candidate.resolve()
        try:
            resolved.relative_to(root_resolved)
            inside_project = True
        except ValueError:
            inside_project = False

        cursor = root
        traverses_symlink = False
        for part in rel_path.parts:
            cursor = cursor / part
            if cursor.is_symlink():
                traverses_symlink = True
                break

        if not inside_project or traverses_symlink:
            checks.append(("error", "Точка входа проходит через небезопасную ссылку."))
        elif not candidate.is_file():
            checks.append(("error", f"Файл точки входа «{relative_entry}» не найден."))
        else:
            checks.append(("ok", f"Точка входа «{relative_entry}» найдена."))
            try:
                source_size = candidate.stat().st_size
                if source_size > max_source_bytes:
                    checks.append(("warn", "Синтаксис не проверен: файл точки входа больше 2 МиБ."))
                else:
                    source = candidate.read_text(encoding="utf-8-sig")
                    ast.parse(source, filename=relative_entry)
                    checks.append(("ok", "Синтаксис точки входа корректен."))
            except SyntaxError as exc:
                line = f", строка {exc.lineno}" if exc.lineno else ""
                checks.append(("error", f"Синтаксическая ошибка{line}: {exc.msg[:120]}."))
            except (OSError, UnicodeError) as exc:
                checks.append(("error", f"Не удалось прочитать точку входа: {type(exc).__name__}."))

    project_size_bytes = max(0, int(project_size_bytes))
    max_project_bytes = max(1, int(max_project_bytes))
    if project_size_bytes > max_project_bytes:
        checks.append(("error", "Проект превышает установленный лимит размера."))
    else:
        used_mb = project_size_bytes / (1024 * 1024)
        limit_mb = max_project_bytes / (1024 * 1024)
        checks.append(("ok", f"Размер проекта: {used_mb:.1f} / {limit_mb:.0f} МиБ."))

    if requirement_files:
        checks.append(("info", f"Файлов зависимостей найдено: {len(requirement_files)}."))
    else:
        checks.append(("warn", "requirements*.txt не найден. Если нужны сторонние библиотеки, добавь файл зависимостей."))

    venv_dir = root / ".venv"
    if venv_dir.is_dir() and not venv_dir.is_symlink():
        checks.append(("ok", "Изолированное Python-окружение уже создано."))
    else:
        checks.append(("info", "Окружение подготовится автоматически при первом запуске."))

    return checks
