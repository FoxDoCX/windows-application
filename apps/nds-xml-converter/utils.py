from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List, Optional, Sequence, Tuple


SUPPORTED_TARGET_VERSIONS: Tuple[str, ...] = ("5.11", "5.12", "5.13")
VERSION_SUFFIX_MAP = {"5.11": "_511", "5.12": "_512", "5.13": "_513"}
SKIP_SUFFIXES = ("_511", "_512", "_513")


@dataclass(frozen=True)
class Summary:
    success: int
    skipped: int
    failed: int


def is_xml_file(path: str | os.PathLike[str]) -> bool:
    p = Path(path)
    return p.is_file() and p.suffix.lower() == ".xml"


def normalize_paths(paths: Iterable[str]) -> List[str]:
    seen: set[str] = set()
    out: List[str] = []
    for raw in paths:
        if not raw:
            continue
        p = str(Path(raw).resolve())
        if p not in seen:
            seen.add(p)
            out.append(p)
    return out


def collect_xml_from_folder(folder: str) -> List[str]:
    p = Path(folder)
    if not p.exists() or not p.is_dir():
        return []
    items = [str(x.resolve()) for x in p.iterdir() if x.is_file() and x.suffix.lower() == ".xml"]
    return sorted(items, key=lambda s: s.lower())


def has_generated_suffix(path: str | os.PathLike[str]) -> bool:
    p = Path(path)
    stem = p.stem
    return any(stem.lower().endswith(suf) for suf in SKIP_SUFFIXES)


def suffix_for_target_version(target_version: str) -> str:
    if target_version not in VERSION_SUFFIX_MAP:
        raise ValueError(f"Неподдерживаемая целевая версия: {target_version}")
    return VERSION_SUFFIX_MAP[target_version]


def build_output_path(
    input_path: str,
    target_version: str,
    output_dir: Optional[str] = None,
) -> str:
    in_p = Path(input_path)
    suf = suffix_for_target_version(target_version)
    out_name = f"{in_p.stem}{suf}{in_p.suffix}"
    out_dir = Path(output_dir).resolve() if output_dir else in_p.parent
    return str((out_dir / out_name).resolve())


def open_in_file_manager(path: str) -> None:
    """
    Открыть папку в проводнике Windows. Если передан файл — откроется папка файла.
    """
    p = Path(path)
    target = p if p.is_dir() else p.parent
    os.startfile(str(target))


def summarize_statuses(statuses: Sequence[str]) -> Summary:
    success = sum(1 for s in statuses if s == "success")
    skipped = sum(1 for s in statuses if s == "skipped")
    failed = sum(1 for s in statuses if s == "failed")
    return Summary(success=success, skipped=skipped, failed=failed)

