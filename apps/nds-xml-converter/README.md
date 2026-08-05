# Конвертер XML отчетов НДС (Windows Desktop)

[![Build](https://github.com/FoxDoCX/windows-application/actions/workflows/build-nds-xml-converter.yml/badge.svg)](https://github.com/FoxDoCX/windows-application/actions/workflows/build-nds-xml-converter.yml)

Portable desktop‑программа для Windows, которая конвертирует XML‑файлы отчетов НДС из формата **5.06** в:
- **5.11**
- **5.12**
- **5.13**

На текущем этапе конвертация означает **замену номера формата** в атрибутах корневого элемента XML (атрибуты, содержащие `Форм`/`форм`).

> Часть репозитория [windows-application](https://github.com/FoxDoCX/windows-application).  
> Обсуждение приложения: [Discussions → NDS XML Converter](https://github.com/FoxDoCX/windows-application/discussions/categories/nds-xml-converter)

## Возможности

- Выбор **1 XML файла**, **нескольких файлов** или **папки** (`*.xml`)
- Целевые форматы: **5.11 / 5.12 / 5.13**
- Исходники **не изменяются**, создаются новые файлы:
  - `report.xml` → `report_511.xml` / `report_512.xml` / `report_513.xml`
- Сохранение рядом с исходниками или в отдельную папку
- Лог успехов, ошибок и пропусков
- Portable `.exe` без установки Python

## Структура

```
apps/nds-xml-converter/
  main.py           # точка входа
  gui.py            # GUI (customtkinter)
  converter.py      # логика конвертации + цепочка правил
  utils.py          # утилиты
  requirements.txt
  NDS_XML_Converter.spec
```

## Запуск из Python

```bash
cd apps/nds-xml-converter
pip install -r requirements.txt
python main.py
```

Требуется **Python 3.13+**.

## Сборка portable .exe

Из папки `apps/nds-xml-converter`:

```bash
pyinstaller --noconfirm NDS_XML_Converter.spec
```

Готовый файл: `dist/NDS_XML_Converter.exe`

Альтернатива:

```bash
pyinstaller --noconfirm --onefile --windowed --name "NDS_XML_Converter" main.py
```

## Как пользоваться

1. Выберите XML-файл(ы) или папку
2. Укажите целевой формат (5.11 / 5.12 / 5.13)
3. (Опционально) выберите папку результата
4. Нажмите **Конвертировать**
5. **Открыть папку с результатом**

## Обработка ошибок

| Сообщение | Причина |
|-----------|---------|
| файл пустой | входной XML пуст |
| битый XML | невалидная структура |
| неподходящая кодировка | ожидается windows-1251 |
| нет прав | недостаточно прав на чтение/запись |
| выходной файл уже существует | перезапись запрещена |
| атрибут формата не найден | нет атрибута с `Форм`/`форм` в root |
| пропуск `_511/_512/_513` | файл уже выглядит как результат |

## Расширение правил

В `converter.py` используется цепочка правил (`Rule` + `_rules_for_target()`):
- базовое правило — замена версии формата в root
- `_rule_v512_placeholder` / `_rule_v513_placeholder` — место для структурных преобразований

## Лицензия

MIT — см. [LICENSE](../../LICENSE) в корне репозитория.
