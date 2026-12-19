# drawio-diagrams (RU)

drawio-diagrams дает ИИ-агентам ручную раскладку по потоку данных, модульные билдеры C4, UML Sequence и ER (Crow's Foot и SQL DDL), геометрический линтер маршрутизации, несжатый Electron XML со случайными или детерминированными 20-символьными ID (--preserve-ids), режим --export-only и безопасный экспорт на macOS. Работает в Antigravity, Claude Code, Codex, Cursor и Gemini CLI.

## Скрипты и модули нотаций на стандартной библиотеке

Все скрипты и модули нотаций работают локально на Python 3.10+ без сетевых запросов. Pillow нужен только для точного расчета ширин TTF-шрифтов, а Draw.io Desktop требуется лишь при экспорте в PNG, SVG или PDF.

### `drawio_kit.py + notations/*` (Генератор + нотации)

Пишет несжатый UTF-8 XML с compressed="false" и host="Electron" по четырем слоям. Включает пять пресетов, детерминированные id_seed / --preserve-ids, хелперы fan_out() и corridor_route(), модули C4Diagram, SequenceDiagram, ERDiagram и конвертер SQL DDL ddl_to_drawio.py.

### `validate_drawio.py` (Валидатор)

Проверяет структуру XML, дубли ID, висячие стрелки, пересечения линий (EDGE_CROSSING), проходы сквозь узлы (EDGE_THROUGH_NODE), порядок слоев (Z_ORDER_VIOLATION), границы холста, наложения, переполнение текста, внешние картинки, секреты и --notation c4|sequence|er. Поддерживает --strict-warnings, --check-no-yo, --no-routing-checks и --json.

### `drawio_export.py` (Экспортер)

Выгружает PNG, SVG, PDF и XML через Draw.io Desktop. На macOS запускает приложение через open -a и kqueue NOTE_EXITSTATUS в обход electron/electron#52815, на headless Linux оборачивает запуск в xvfb-run, проверяет структуру PNG/SVG/PDF/XML до транзакционной замены и ищет draw.io.exe на Windows.

## Установка в агент

Установите напрямую из GitHub через skills.sh, возьмите проверенную копию из каталога Agentic Awesome Skills (v22.2.0+) или подключите как плагин Claude Code.

### skills.sh (CLI)

```bash
npx skills add websanya/drawio-diagrams -g
```

Ставит навык глобально для Antigravity, Claude Code, Codex, Cursor, Gemini CLI и других агентов со стандартом Agent Skills.

### Agentic Awesome Skills

```bash
npx agentic-awesome-skills --claude --skills drawio-diagrams
# Замените --claude на --antigravity, --codex, --cursor или --gemini
```

Включен в sickn33/agentic-awesome-skills (v22.2.0+) и каталог aaskills.tech после ручного аудита скриптов.

### Плагин Claude Code

```bash
/plugin marketplace add websanya/drawio-diagrams
/plugin install drawio-diagrams@websanya-drawio-diagrams
```

Упакован в .claude-plugin/ с лицензией и иконкой 1024x1024 для штатной установки в Claude Code.

## Примеры готовых схем

Каждый пример собран скриптом examples/build_examples.py, прошел validate_drawio.py с --strict-warnings и открывается на правку в Draw.io Desktop и макросах Confluence.

- [examples/c4-containers.drawio](https://github.com/websanya/drawio-diagrams/blob/main/examples/c4-containers.drawio) (Диаграмма контейнеров C4 (C4Diagram) с брокером RabbitMQ, вебхуками Payment PSP, цилиндром PostgreSQL и полной легендой C4.)
- [examples/commerce-er.drawio](https://github.com/websanya/drawio-diagrams/blob/main/examples/commerce-er.drawio) (ER-диаграмма Crow's Foot из SQL DDL (ddl_to_drawio.py и ERDiagram) с табличным выравниванием колонок и ER-легендой в editorial-dark.)
- [examples/order-sequence.drawio](https://github.com/websanya/drawio-diagrams/blob/main/examples/order-sequence.drawio) (Диаграмма последовательности (SequenceDiagram) с независимыми активациями по веткам alt/else, проверкой идемпотентности и заметкой о таймауте.)
- [examples/editorial-dark.drawio](https://github.com/websanya/drawio-diagrams/blob/main/examples/editorial-dark.drawio) (Темный пресет editorial-dark с паттерном transactional outbox и внешними коридорами телеметрии OTLP.)
- [examples/editorial-light.drawio](https://github.com/websanya/drawio-diagrams/blob/main/examples/editorial-light.drawio) (Светлый пресет editorial-light на теплой бумажной палитре, собранный тем же скриптом.)
- [examples/event-pipeline.drawio](https://github.com/websanya/drawio-diagrams/blob/main/examples/event-pipeline.drawio) (Пресет для техдокументации (pastel-technical) с контрастностью WCAG 1.4.11, transactional outbox и коридорами OTLP.)
- [examples/slide-workflow.drawio](https://github.com/websanya/drawio-diagrams/blob/main/examples/slide-workflow.drawio) (Пресет для презентаций (slide-clean) на холсте 1120x380 в масштабе 3x с --embed-diagram.)

## Сборка, проверка и повторный экспорт

Проектные скрипты на базе run_build_cli сохраняют ваши ручные правки из Draw.io Desktop. Поправьте подпись или изгиб стрелки в редакторе, а потом пересобрите картинки через --export-only.

```bash
# Проверить примеры теми же строгими флагами, что и в CI
python3 skills/drawio-diagrams/scripts/validate_drawio.py \
  --strict-warnings --check-no-yo examples/*.drawio

# Собрать XML и выгрузить PNG
python3 examples/build_examples.py

# Повторно выгрузить PNG/SVG/PDF без перезаписи ручных правок в .drawio
python3 examples/build_examples.py --export-only
```

## Экспорт на разных платформах

| Платформа | Поиск Draw.io Desktop | Особенности запуска |
|---|---|---|
| macOS | brew install --cask drawio или DRAWIO_APP=/path/to/draw.io.app | Запуск через /usr/bin/open -a -g -n -W с уникальным UUID-токеном и kqueue NOTE_EXITSTATUS в обход electron/electron#52815. |
| Linux (десктоп и CI) | drawio в PATH или DRAWIO_BIN=/path/to/drawio | Автоматически оборачивает вызов в xvfb-run -a, когда не заданы DISPLAY и WAYLAND_DISPLAY. Проверено в GitHub Actions Export Smoke. |
| Windows | PATH, Program Files\draw.io\draw.io.exe, %LOCALAPPDATA%\Programs\draw.io\draw.io.exe или DRAWIO_BIN | Прямой вызов draw.io.exe с shell=False и атомарной заменой выходного файла через временный файл рядом. |

## Чего навык намеренно не делает

- Не подходит для физических карт портов L1/L2, стоек, патч-панелей RJ45 и планов Wi-Fi.
- Не подменяет собой Mermaid или PlantUML, если в запросе просят именно текстовую диаграмму.
- Не ходит в сеть и не шлет телеметрию. Перед экспортом validate_drawio.py отлавливает внешние картинки и шаблоны секретов.

## Частые вопросы

### Зачем на macOS нужны open -a и kqueue вместо прямого запуска бинарника?

Прямой вызов /Applications/draw.io.app/Contents/MacOS/draw.io --export на macOS падает при регистрации в Launch Services (electron/electron#52815). Запуск через /usr/bin/open -a с уникальным токеном --drawio-launch=<uuid> и отслеживание этого PID через kqueue обходят падение и не трогают открытые окна Draw.io.

### Как флаг --export-only сохраняет ручные правки из Draw.io Desktop?

Скрипт на базе run_build_cli при --export-only пропускает генерацию XML. drawio_export.py берет текущий файл .drawio с диска и атомарно обновляет PNG, SVG или PDF.

### Обязательно ли ставить Pillow и Draw.io Desktop?

Для сборки и валидации XML достаточно стандартной библиотеки Python 3.10+. Pillow нужен, если хотите точный замер ширин шрифтов TTF вместо встроенной оценки, а Draw.io Desktop требуется только для рендера PNG, SVG или PDF.

### Как хранить корпоративную палитру вне Git?

Сложите переопределения в ~/.config/drawio-diagrams/presets.json или передайте --presets-file. Частичный конфиг объединяется со встроенным пресетом без потери соседних ролей, а DRAWIO_IGNORE_USER_PRESETS=1 отключает локальные настройки в CI.
