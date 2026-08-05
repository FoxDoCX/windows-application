from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Protocol
import xml.etree.ElementTree as ET

from utils import SUPPORTED_TARGET_VERSIONS, build_output_path, has_generated_suffix, is_xml_file


@dataclass(frozen=True)
class ConversionResult:
    source_file: str
    output_file: Optional[str]
    success: bool
    message: str
    status: str  # "success" | "skipped" | "failed"


def _find_format_attribute(root: ET.Element) -> Optional[str]:
    for attr_name in root.attrib.keys():
        if "Форм" in attr_name or "форм" in attr_name:
            return attr_name
    return None


def _extract_version_from_root(root: ET.Element) -> Optional[str]:
    fmt_attr = _find_format_attribute(root)
    if not fmt_attr:
        return None
    val = (root.get(fmt_attr) or "").strip()
    return val or None


class Rule(Protocol):
    def __call__(self, tree: ET.ElementTree, target_version: str) -> tuple[bool, str]:
        """
        Возвращает (changed, message). Исключения не глотаем — их обработает convert_xml().
        """


def _rule_set_root_format(tree: ET.ElementTree, target_version: str) -> tuple[bool, str]:
    root = tree.getroot()
    fmt_attr = _find_format_attribute(root)
    if fmt_attr is None:
        return False, "Атрибут формата (Форм/форм) не найден в корневом элементе."
    current = (root.get(fmt_attr) or "").strip()
    if current == target_version:
        return False, f"Формат уже {target_version}."
    root.set(fmt_attr, target_version)
    return True, f"Формат изменен: {current or '(пусто)'} -> {target_version}."


def _rule_v512_placeholder(tree: ET.ElementTree, target_version: str) -> tuple[bool, str]:
    # Место для будущих структурных преобразований под 5.12.
    # Сейчас намеренно no-op, чтобы архитектура была готова.
    return False, "Доп. правила 5.12: пока не требуются."


def _rule_v513_placeholder(tree: ET.ElementTree, target_version: str) -> tuple[bool, str]:
    # Место для будущих структурных преобразований под 5.13.
    return False, "Доп. правила 5.13: пока не требуются."


def _rules_for_target(target_version: str) -> list[Rule]:
    base: list[Rule] = [_rule_set_root_format]
    if target_version == "5.12":
        return base + [_rule_v512_placeholder]
    if target_version == "5.13":
        return base + [_rule_v513_placeholder]
    return base


def convert_xml(input_path: str, output_path: str, target_version: str) -> ConversionResult:
    """
    Базовая конвертация: изменить номер формата в атрибутах корневого элемента.

    - Чтение/запись: windows-1251
    - Изменение: если имя атрибута root содержит "Форм" или "форм" -> значение = target_version
    """
    src = str(Path(input_path).resolve())
    out = str(Path(output_path).resolve())

    if target_version not in SUPPORTED_TARGET_VERSIONS:
        return ConversionResult(src, out, False, f"Неподдерживаемая целевая версия: {target_version}", "failed")

    if not is_xml_file(src):
        return ConversionResult(src, None, False, "Пропуск: выбран не XML-файл.", "skipped")

    if has_generated_suffix(src):
        return ConversionResult(src, None, False, "Пропуск: файл уже выглядит как результат (_511/_512/_513).", "skipped")

    try:
        st = os.stat(src)
        if st.st_size == 0:
            return ConversionResult(src, None, False, "Ошибка: файл пустой.", "failed")
    except PermissionError:
        return ConversionResult(src, None, False, "Ошибка: нет прав на чтение файла.", "failed")
    except FileNotFoundError:
        return ConversionResult(src, None, False, "Ошибка: файл не найден.", "failed")
    except OSError as e:
        return ConversionResult(src, None, False, f"Ошибка чтения файла: {e}", "failed")

    out_path = Path(out)
    if out_path.exists():
        return ConversionResult(src, out, False, "Ошибка: выходной файл уже существует (перезапись запрещена).", "failed")

    try:
        out_path.parent.mkdir(parents=True, exist_ok=True)
    except PermissionError:
        return ConversionResult(src, out, False, "Ошибка: нет прав на создание папки результата.", "failed")
    except OSError as e:
        return ConversionResult(src, out, False, f"Ошибка создания папки результата: {e}", "failed")

    try:
        parser = ET.XMLParser(encoding="windows-1251")
        tree = ET.parse(src, parser=parser)
        root = tree.getroot()

        # Если файл уже целевого формата — не создаем дубликаты, пропускаем.
        current_version = _extract_version_from_root(root)
        if current_version == target_version:
            return ConversionResult(src, None, False, f"Пропуск: формат уже {target_version}.", "skipped")

        changed_any = False
        messages: list[str] = []
        for rule in _rules_for_target(target_version):
            changed, msg = rule(tree, target_version)
            changed_any = changed_any or changed
            if msg:
                messages.append(msg)

        # Если не нашли атрибут формата — считаем ошибкой по заданию (человеческий лог), но без падения.
        if not changed_any and any("Атрибут формата" in m for m in messages):
            return ConversionResult(src, out, False, "Предупреждение: атрибут формата (Форм/форм) не найден.", "failed")

        tree.write(out, encoding="windows-1251", xml_declaration=True)
        return ConversionResult(src, out, True, "Готово: " + " ".join(messages) if messages else f"Готово: {target_version}.", "success")

    except ET.ParseError:
        return ConversionResult(src, out, False, "Ошибка: битый XML или неверная структура.", "failed")
    except UnicodeError:
        return ConversionResult(src, out, False, "Ошибка: неподходящая кодировка (ожидается windows-1251).", "failed")
    except PermissionError:
        return ConversionResult(src, out, False, "Ошибка: нет прав на запись результата.", "failed")
    except OSError as e:
        return ConversionResult(src, out, False, f"Ошибка ввода-вывода: {e}", "failed")


def convert_file_auto_output(
    input_path: str,
    target_version: str,
    output_dir: Optional[str] = None,
) -> ConversionResult:
    """
    Утилита для GUI: сам строит output_path по правилам именования.
    """
    output_path = build_output_path(input_path=input_path, target_version=target_version, output_dir=output_dir)
    return convert_xml(input_path=input_path, output_path=output_path, target_version=target_version)

