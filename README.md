# Windows Application

Открытый репозиторий с **portable desktop-приложениями для Windows**.

Каждое приложение лежит в отдельной папке в `apps/` и имеет собственный `README.md` с инструкциями по запуску и сборке.

## Приложения

| Приложение | Описание | Папка |
|------------|----------|-------|
| **NDS XML Converter** | Конвертер XML-отчетов НДС (5.06 → 5.11 / 5.12 / 5.13) | [`apps/nds-xml-converter`](apps/nds-xml-converter) · [Discussion #1](https://github.com/FoxDoCX/windows-application/discussions/1) |

## Быстрый старт

1. Выберите приложение в таблице выше.
2. Перейдите в его папку.
3. Следуйте инструкциям в локальном `README.md`.

Пример для конвертера НДС:

```bash
cd apps/nds-xml-converter
pip install -r requirements.txt
python main.py
```

## Требования

- Windows 10/11
- Python 3.13+ (для разработки и сборки)
- Для конечных пользователей — portable `.exe` без установки Python (см. README каждого приложения)

## Структура репозитория

```
windows-application/
├── apps/
│   └── nds-xml-converter/   # Конвертер XML отчетов НДС
├── .github/
├── LICENSE
└── README.md
```

## Участие

- Вопросы и идеи — в [Discussions](https://github.com/FoxDoCX/windows-application/discussions)
- Баги и улучшения — в [Issues](https://github.com/FoxDoCX/windows-application/issues)

## Лицензия

MIT — см. [LICENSE](LICENSE).
