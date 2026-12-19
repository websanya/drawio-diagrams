#!/usr/bin/env python3
# ruff: noqa: RUF001
"""Generate static HTML (EN/RU), JSON-LD @graph, sitemap.xml, llms.txt,
Markdown mirrors, site.webmanifest, and 404.html for websanya.github.io/drawio-diagrams/.

Usage:
  python3 scripts/build-site.py          # write generated files into site/
  python3 scripts/build-site.py --check  # verify site/ and CHANGELOG parity (for CI)
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SITE_DIR = REPO_ROOT / "site"
CHANGELOG_PATH = REPO_ROOT / "CHANGELOG.md"

# Explicit release metadata checked against the top versioned entry in CHANGELOG.md
RELEASE_VERSION = "1.2.2"
RELEASE_DATE = "2026-12-19"
DATE_PUBLISHED = "2026-12-04"

HUB_ORIGIN = "https://websanya.github.io/"
HUB_RU = "https://websanya.github.io/ru/"
BASE_URL = "https://websanya.github.io/drawio-diagrams/"
RU_URL = "https://websanya.github.io/drawio-diagrams/ru/"
REPO_URL = "https://github.com/websanya/drawio-diagrams"
RELEASE_TAG_URL = f"{REPO_URL}/releases/tag/v{RELEASE_VERSION}"
SKILL_DOC_URL = f"{REPO_URL}/blob/main/skills/drawio-diagrams/SKILL.md"
PRESETS_DOC_URL = f"{REPO_URL}/blob/main/skills/drawio-diagrams/references/presets.md"
AASKILLS_URL = "https://github.com/sickn33/agentic-awesome-skills"
AASKILLS_WEB_URL = "https://aaskills.tech/"
SKILLS_SH_URL = "https://skills.sh/websanya/drawio-diagrams/drawio-diagrams"

PERSON_ID = "https://websanya.ru/#/schema/person/d2396e7429f1981ab0b746873ae3a117"
EXTERNAL_PROFILES = [
    "https://github.com/websanya",
    "https://t.me/websanya",
    "https://habr.com/ru/users/websanya/",
    "https://contacts.usetech.ru/websanya/",
]
REL_ME_PROFILES = ["https://websanya.ru/", *EXTERNAL_PROFILES]

CSP_POLICY = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self'; "
    "font-src 'self'; "
    "img-src 'self' data:; "
    "object-src 'none'; "
    "base-uri 'self'; "
    "form-action 'none';"
)

CHANGELOG_ENTRY_RE = re.compile(r"^## \[([0-9]+\.[0-9]+\.[0-9]+)\] - ([0-9]{4}-[0-9]{2}-[0-9]{2})$")
RU_PREPOSITION_RE = re.compile(r"(^|[\s(«])([вксоуиаяВКСОУИАЯ])\s+")


def e(val: str) -> str:
    return html.escape(str(val), quote=True)


def plain_ascii_spaces(val: str) -> str:
    return str(val).replace("\u00a0", " ").replace("\u202f", " ")


def ru_nbsp(val: str) -> str:
    """Insert ordinary NBSP (U+00A0) after single-letter Russian prepositions in visible HTML body."""
    prev = None
    cur = plain_ascii_spaces(val)
    while cur != prev:
        prev = cur
        cur = RU_PREPOSITION_RE.sub(lambda m: f"{m.group(1)}{m.group(2)}\u00a0", cur)
    return cur


def body_text(val: str, is_ru: bool) -> str:
    return e(ru_nbsp(val) if is_ru else plain_ascii_spaces(val))


def parse_latest_changelog_release() -> tuple[str, str]:
    raw = CHANGELOG_PATH.read_text(encoding="utf-8")
    for line in raw.splitlines():
        m = CHANGELOG_ENTRY_RE.match(line.strip())
        if m:
            return m.group(1), m.group(2)
    raise ValueError(f"no released version header found in {CHANGELOG_PATH}")


COPY = {
    "en": {
        "lang": "en",
        "locale": "en_US",
        "locale_alt": "ru_RU",
        "title": "drawio-diagrams agent skill for editable .drawio diagrams",
        "description": (
            "Build editable .drawio diagrams with AI coding agents. Non-crossing routing, "
            "native Electron XML, --export-only, and macOS crash fix."
        ),
        "og_alt": "drawio-diagrams agent skill preview with architecture data flow diagram",
        "hero_img_alt": "Service data flows architecture diagram generated with drawio-diagrams using non-crossing orthogonal routing",
        "hero_caption": (
            "Generated with drawio_kit.py using the architecture-classic preset, checked by validate_drawio.py, "
            "and exported through Draw.io Desktop."
        ),
        "skip": "Skip to main content",
        "crumb_hub": "websanya Open Source",
        "nav": [
            ("Scripts", "#scripts"),
            ("Install", "#install"),
            ("Examples", "#examples"),
            ("Platforms", "#platforms"),
            ("FAQ", "#faq"),
        ],
        "eyebrow": f"v{RELEASE_VERSION} · Agent Skill · MIT",
        "h1": "Editable .drawio diagrams with zero edge crossings",
        "lead": (
            "drawio-diagrams gives AI coding agents manual flow layout, modular C4 / UML sequence / ER (SQL DDL) "
            "builders, geometric routing checks, uncompressed Electron XML with deterministic or random 20-character "
            "IDs, --export-only edit preservation, and a macOS Launch Services export wrapper. "
            "Works across Antigravity, Claude Code, Codex, Cursor, and Gemini CLI."
        ),
        "pills": [
            "Python stdlib only",
            "Native Electron XML",
            "Included in Agentic Awesome Skills",
            "macOS / Linux / Windows",
        ],
        "cta_install": "Install skill",
        "cta_github": "GitHub repository",
        "cta_skill": "Read SKILL.md",
        "sec_scripts_title": "Standard-library scripts and notation modules",
        "sec_scripts_intro": (
            "Every script and notation module runs offline with Python 3.10+ and zero network requests. Pillow is "
            "optional for exact TTF font metrics, and Draw.io Desktop is only needed when exporting PNG, SVG, or PDF."
        ),
        "scripts": [
            (
                "Builder + Notations",
                "drawio_kit.py + notations/*",
                'Writes uncompressed UTF-8 XML with compressed="false" and host="Electron" across four '
                "z-order layers. Ships five presets, deterministic id_seed / --preserve-ids, fan_out() / "
                "corridor_route() helpers, modular C4Diagram / SequenceDiagram / ERDiagram builders, and "
                "ddl_to_drawio.py for PostgreSQL/SQL DDL.",
            ),
            (
                "Validator",
                "validate_drawio.py",
                "Checks XML structure, duplicate IDs, dangling edges, edge crossings (EDGE_CROSSING), "
                "edge-through-node (EDGE_THROUGH_NODE), z-order (Z_ORDER_VIOLATION), bounds, overlaps, HTML text fit, "
                "external image URLs, secrets, and --notation c4|sequence|er. Supports --strict-warnings, "
                "--check-no-yo, --no-routing-checks, and --json.",
            ),
            (
                "Exporter",
                "drawio_export.py",
                "Exports PNG, SVG, PDF, and XML through Draw.io Desktop. Uses Launch Services (open -a) "
                "plus kqueue NOTE_EXITSTATUS on macOS to avoid electron/electron#52815, wraps headless Linux "
                "in xvfb-run, verifies PNG/SVG/PDF/XML structure before transactional replacement, and detects "
                "draw.io.exe on Windows.",
            ),
        ],
        "sec_install_title": "Install for your coding agent",
        "sec_install_intro": (
            "Install directly from GitHub via skills.sh, pull the audited copy bundled in Agentic Awesome Skills "
            "(v22.2.0+), or add it as a Claude Code marketplace plugin."
        ),
        "tabs": [
            (
                "skills",
                "skills.sh (CLI)",
                "npx skills add websanya/drawio-diagrams -g",
                "Installs globally for Antigravity, Claude Code, Codex, Cursor, Gemini CLI, and other Agent Skills tools.",
            ),
            (
                "aaskills",
                "Agentic Awesome Skills",
                "npx agentic-awesome-skills --claude --skills drawio-diagrams\n"
                "# Replace --claude with --antigravity, --codex, --cursor, or --gemini",
                "Bundled in sickn33/agentic-awesome-skills (v22.2.0+) and indexed on aaskills.tech after manual script review.",
            ),
            (
                "claude",
                "Claude Code plugin",
                "/plugin marketplace add websanya/drawio-diagrams\n"
                "/plugin install drawio-diagrams@websanya-drawio-diagrams",
                "Packages the skill, license, and 1024x1024 icon in .claude-plugin/ for native Claude Code installation.",
            ),
        ],
        "copy_label": "Copy",
        "sec_examples_title": "Rendered diagram examples",
        "sec_examples_intro": (
            "Each example below comes from examples/build_examples.py, passes validate_drawio.py with "
            "--strict-warnings, and opens cleanly in Draw.io Desktop and Confluence macros."
        ),
        "examples": [
            (
                "c4-containers.webp",
                1440,
                649,
                "Storefront C4 Level 2 container diagram in the editorial-light preset",
                "C4 Level 2 container diagram (C4Diagram) with RabbitMQ broker, Payment PSP webhooks, PostgreSQL cylinder, and full C4 Legend.",
                "examples/c4-containers.drawio",
                f"{REPO_URL}/blob/main/examples/c4-containers.drawio",
            ),
            (
                "commerce-er.webp",
                1440,
                805,
                "Commerce relational ER diagram generated from PostgreSQL DDL in editorial-dark",
                "ER / Crow's Foot schema generated from SQL DDL (ddl_to_drawio.py + ERDiagram) with aligned columns and ER Legend in editorial-dark.",
                "examples/commerce-er.drawio",
                f"{REPO_URL}/blob/main/examples/commerce-er.drawio",
            ),
            (
                "order-sequence.webp",
                1440,
                1614,
                "Checkout payment UML sequence diagram with alt/else retry branches and activation bars",
                "UML sequence diagram (SequenceDiagram) with per-branch alt/else activation bars, idempotency check, timeout retry note, and uniform columns.",
                "examples/order-sequence.drawio",
                f"{REPO_URL}/blob/main/examples/order-sequence.drawio",
            ),
            (
                "editorial-dark.webp",
                1440,
                1228,
                "Order event pipeline diagram in the editorial-dark preset on deep plum canvas",
                "Dark editorial preset (editorial-dark) showing transactional outbox and OTLP telemetry corridors.",
                "examples/editorial-dark.drawio",
                f"{REPO_URL}/blob/main/examples/editorial-dark.drawio",
            ),
            (
                "editorial-light.webp",
                1440,
                1228,
                "Order event pipeline diagram in the editorial-light preset on warm paper canvas",
                "Warm paper editorial preset (editorial-light) switched from the same builder in one preset argument.",
                "examples/editorial-light.drawio",
                f"{REPO_URL}/blob/main/examples/editorial-light.drawio",
            ),
            (
                "event-pipeline.webp",
                1440,
                1125,
                "Order event pipeline diagram using the default pastel-technical preset",
                "Technical guide preset (pastel-technical) with WCAG 1.4.11 contrast, transactional outbox, and OTLP corridors.",
                "examples/event-pipeline.drawio",
                f"{REPO_URL}/blob/main/examples/event-pipeline.drawio",
            ),
            (
                "slide-workflow.webp",
                1440,
                489,
                "Delivery loop slide diagram using the slide-clean preset at 3x scale",
                "Presentation preset (slide-clean) rendered on an 1120x380 canvas at 3x with --embed-diagram.",
                "examples/slide-workflow.drawio",
                f"{REPO_URL}/blob/main/examples/slide-workflow.drawio",
            ),
        ],
        "sec_workflow_title": "Day-to-day build, validation, and re-export",
        "sec_workflow_intro": (
            "Project scripts built on run_build_cli keep your manual Draw.io Desktop adjustments safe. "
            "Edit a label or bend a connector in the desktop app, then run --export-only to refresh images."
        ),
        "workflow_snippet": (
            "# Validate example diagrams with the same strict flags as CI\n"
            "python3 skills/drawio-diagrams/scripts/validate_drawio.py \\\n"
            "  --strict-warnings --check-no-yo examples/*.drawio\n\n"
            "# Build XML and render PNG outputs\n"
            "python3 examples/build_examples.py\n\n"
            "# Re-export PNG/SVG/PDF after manual edits without overwriting .drawio XML\n"
            "python3 examples/build_examples.py --export-only"
        ),
        "sec_platforms_title": "Cross-platform export behavior",
        "platform_headers": ("Platform", "Draw.io binary resolution", "Headless or OS handling"),
        "platform_rows": [
            (
                "macOS",
                "brew install --cask drawio or DRAWIO_APP=/path/to/draw.io.app",
                "Launches via /usr/bin/open -a -g -n -W with a per-run UUID token and kqueue NOTE_EXITSTATUS to avoid electron/electron#52815.",
            ),
            (
                "Linux (desktop or CI)",
                "drawio in PATH or DRAWIO_BIN=/path/to/drawio",
                "Prepends xvfb-run -a automatically whenever DISPLAY and WAYLAND_DISPLAY are unset. Verified in GitHub Actions Export Smoke.",
            ),
            (
                "Windows",
                "PATH, Program Files\\draw.io\\draw.io.exe, %LOCALAPPDATA%\\Programs\\draw.io\\draw.io.exe, or DRAWIO_BIN",
                "Invokes draw.io.exe directly with shell=False and replaces output files atomically through temporary siblings.",
            ),
        ],
        "sec_nongoals_title": "Explicit non-goals",
        "nongoals": [
            "Not for physical L1/L2 rack layouts, RJ45 patch panels, or Wi-Fi floor plans.",
            "Not for requests that explicitly ask for inline Mermaid or PlantUML text diagrams.",
            "Zero telemetry, zero network requests, and zero external image embeds (validate_drawio.py blocks non-data-URI images and secret patterns before export).",
        ],
        "sec_faq_title": "Frequently asked questions",
        "faqs": [
            (
                "Why does drawio_export.py use open -a and kqueue on macOS?",
                "Calling /Applications/draw.io.app/Contents/MacOS/draw.io --export directly on macOS triggers Electron Launch Services crash electron/electron#52815. Launching through /usr/bin/open -a with a unique --drawio-launch=<uuid> argument and tracking that single PID via kqueue avoids the crash without touching interactive Draw.io windows.",
            ),
            (
                "How does --export-only protect manual edits made in Draw.io Desktop?",
                "Project build scripts wired with run_build_cli skip XML generation when --export-only is passed. drawio_export.py reads the existing .drawio file straight from disk and writes fresh PNG, SVG, or PDF files via atomic temporary replacement.",
            ),
            (
                "Are Pillow and Draw.io Desktop required?",
                "No for XML authoring and validation. drawio_kit.py and validate_drawio.py run on Python 3.10+ standard library modules alone. Install Pillow if you want exact TTF glyph measurement instead of built-in width estimates, and install Draw.io Desktop when you need raster or vector exports.",
            ),
            (
                "How do I keep company brand colors out of git?",
                "Save partial palette overrides in ~/.config/drawio-diagrams/presets.json or pass --presets-file. Overrides deep-merge onto built-in presets without wiping sibling roles, and DRAWIO_IGNORE_USER_PRESETS=1 disables user presets in reproducible CI builds.",
            ),
        ],
        "theme_system": "Auto",
        "theme_light": "Light",
        "theme_dark": "Dark",
        "footer_copy": "Alexander Goncharov (websanya). Static HTML, self-hosted fonts, MIT license, zero trackers.",
        "footer_links": [
            ("GitHub", REPO_URL),
            ("SKILL.md", SKILL_DOC_URL),
            ("Presets", PRESETS_DOC_URL),
            ("skills.sh", SKILLS_SH_URL),
            ("Agentic Awesome Skills", AASKILLS_URL),
            ("llms.txt", "llms.txt"),
            ("Markdown", "index.md"),
            ("OSS Hub", HUB_ORIGIN),
            ("websanya.ru", "https://websanya.ru/"),
        ],
        "sw_reqs": "Python 3.10+ standard library. Optional Pillow for exact TTF metrics and Draw.io Desktop for PNG, SVG, and PDF export.",
        "sw_features": [
            "Manual flow-based layout, corridor_route(), and crossing-free fan_out() routing",
            "Modular C4 (Context/Container/Component), UML Sequence, and ER / Crow's Foot builders plus SQL DDL converter",
            "Native uncompressed Electron XML with random or deterministic 20-character IDs (--preserve-ids)",
            "Built-in --build-only, --export-only, --pages, and --notation CLI to preserve manual edits",
            "macOS Launch Services and kqueue wrapper avoiding electron/electron#52815",
            "Automatic xvfb-run wrapping on headless Linux and CI runners",
            "Pre-export validator for crossings, edge-through-node, z-order, overlaps, text overflow, and secrets",
            "Offline execution with local user preset overrides (~/.config/drawio-diagrams/presets.json)",
        ],
    },
    "ru": {
        "lang": "ru",
        "locale": "ru_RU",
        "locale_alt": "en_US",
        "title": "drawio-diagrams для редактируемых схем .drawio в агентах",
        "description": (
            "Навык для ИИ-агентов по сборке схем .drawio без пересечений. Нативный Electron XML, "
            "сохранение правок через --export-only и обход краша macOS."
        ),
        "og_alt": "Превью навыка drawio-diagrams со схемой потоков данных сервиса",
        "hero_img_alt": "Архитектурная схема потоков данных, собранная в drawio-diagrams с ортогональной маршрутизацией без пересечений",
        "hero_caption": (
            "Схема собрана через drawio_kit.py в пресете architecture-classic, проверена validate_drawio.py "
            "и выгружена через Draw.io Desktop."
        ),
        "skip": "Перейти к основному содержимому",
        "crumb_hub": "Открытые проекты websanya",
        "nav": [
            ("Скрипты", "#scripts"),
            ("Установка", "#install"),
            ("Примеры", "#examples"),
            ("Платформы", "#platforms"),
            ("Вопросы", "#faq"),
        ],
        "eyebrow": f"v{RELEASE_VERSION} · Навык для агентов · MIT",
        "h1": "Редактируемые схемы .drawio без пересечений линий",
        "lead": (
            "drawio-diagrams дает ИИ-агентам ручную раскладку по потоку данных, модульные билдеры C4, "
            "UML Sequence и ER (Crow's Foot и SQL DDL), геометрический линтер маршрутизации, несжатый Electron XML "
            "со случайными или детерминированными 20-символьными ID (--preserve-ids), режим --export-only "
            "и безопасный экспорт на macOS. Работает в Antigravity, Claude Code, Codex, Cursor и Gemini CLI."
        ),
        "pills": [
            "Только Python stdlib",
            "Нативный Electron XML",
            "В каталоге Agentic Awesome Skills",
            "macOS / Linux / Windows",
        ],
        "cta_install": "Установить навык",
        "cta_github": "Репозиторий GitHub",
        "cta_skill": "Открыть SKILL.md",
        "sec_scripts_title": "Скрипты и модули нотаций на стандартной библиотеке",
        "sec_scripts_intro": (
            "Все скрипты и модули нотаций работают локально на Python 3.10+ без сетевых запросов. Pillow нужен "
            "только для точного расчета ширин TTF-шрифтов, а Draw.io Desktop требуется лишь при экспорте в PNG, SVG или PDF."
        ),
        "scripts": [
            (
                "Генератор + нотации",
                "drawio_kit.py + notations/*",
                'Пишет несжатый UTF-8 XML с compressed="false" и host="Electron" по четырем слоям. Включает '
                "пять пресетов, детерминированные id_seed / --preserve-ids, хелперы fan_out() и corridor_route(), "
                "модули C4Diagram, SequenceDiagram, ERDiagram и конвертер SQL DDL ddl_to_drawio.py.",
            ),
            (
                "Валидатор",
                "validate_drawio.py",
                "Проверяет структуру XML, дубли ID, висячие стрелки, пересечения линий (EDGE_CROSSING), проходы "
                "сквозь узлы (EDGE_THROUGH_NODE), порядок слоев (Z_ORDER_VIOLATION), границы холста, наложения, "
                "переполнение текста, внешние картинки, секреты и --notation c4|sequence|er. Поддерживает "
                "--strict-warnings, --check-no-yo, --no-routing-checks и --json.",
            ),
            (
                "Экспортер",
                "drawio_export.py",
                "Выгружает PNG, SVG, PDF и XML через Draw.io Desktop. На macOS запускает приложение через "
                "open -a и kqueue NOTE_EXITSTATUS в обход electron/electron#52815, на headless Linux "
                "оборачивает запуск в xvfb-run, проверяет структуру PNG/SVG/PDF/XML до транзакционной замены "
                "и ищет draw.io.exe на Windows.",
            ),
        ],
        "sec_install_title": "Установка в агент",
        "sec_install_intro": (
            "Установите напрямую из GitHub через skills.sh, возьмите проверенную копию из каталога "
            "Agentic Awesome Skills (v22.2.0+) или подключите как плагин Claude Code."
        ),
        "tabs": [
            (
                "skills",
                "skills.sh (CLI)",
                "npx skills add websanya/drawio-diagrams -g",
                "Ставит навык глобально для Antigravity, Claude Code, Codex, Cursor, Gemini CLI и других агентов со стандартом Agent Skills.",
            ),
            (
                "aaskills",
                "Agentic Awesome Skills",
                "npx agentic-awesome-skills --claude --skills drawio-diagrams\n"
                "# Замените --claude на --antigravity, --codex, --cursor или --gemini",
                "Включен в sickn33/agentic-awesome-skills (v22.2.0+) и каталог aaskills.tech после ручного аудита скриптов.",
            ),
            (
                "claude",
                "Плагин Claude Code",
                "/plugin marketplace add websanya/drawio-diagrams\n"
                "/plugin install drawio-diagrams@websanya-drawio-diagrams",
                "Упакован в .claude-plugin/ с лицензией и иконкой 1024x1024 для штатной установки в Claude Code.",
            ),
        ],
        "copy_label": "Копировать",
        "sec_examples_title": "Примеры готовых схем",
        "sec_examples_intro": (
            "Каждый пример собран скриптом examples/build_examples.py, прошел validate_drawio.py "
            "с --strict-warnings и открывается на правку в Draw.io Desktop и макросах Confluence."
        ),
        "examples": [
            (
                "c4-containers.webp",
                1440,
                649,
                "Схема контейнеров C4 Level 2 для витрины в светлом пресете editorial-light",
                "Диаграмма контейнеров C4 (C4Diagram) с брокером RabbitMQ, вебхуками Payment PSP, цилиндром PostgreSQL и полной легендой C4.",
                "examples/c4-containers.drawio",
                f"{REPO_URL}/blob/main/examples/c4-containers.drawio",
            ),
            (
                "commerce-er.webp",
                1440,
                805,
                "ER-схема базы данных из PostgreSQL DDL в темном пресете editorial-dark",
                "ER-диаграмма Crow's Foot из SQL DDL (ddl_to_drawio.py и ERDiagram) с табличным выравниванием колонок и ER-легендой в editorial-dark.",
                "examples/commerce-er.drawio",
                f"{REPO_URL}/blob/main/examples/commerce-er.drawio",
            ),
            (
                "order-sequence.webp",
                1440,
                1614,
                "UML-диаграмма последовательности оплаты заказа с ветками alt/else и полосами активации",
                "Диаграмма последовательности (SequenceDiagram) с независимыми активациями по веткам alt/else, проверкой идемпотентности и заметкой о таймауте.",
                "examples/order-sequence.drawio",
                f"{REPO_URL}/blob/main/examples/order-sequence.drawio",
            ),
            (
                "editorial-dark.webp",
                1440,
                1228,
                "Схема пайплайна событий заказов в темном пресете editorial-dark",
                "Темный пресет editorial-dark с паттерном transactional outbox и внешними коридорами телеметрии OTLP.",
                "examples/editorial-dark.drawio",
                f"{REPO_URL}/blob/main/examples/editorial-dark.drawio",
            ),
            (
                "editorial-light.webp",
                1440,
                1228,
                "Схема пайплайна событий заказов в светлом пресете editorial-light",
                "Светлый пресет editorial-light на теплой бумажной палитре, собранный тем же скриптом.",
                "examples/editorial-light.drawio",
                f"{REPO_URL}/blob/main/examples/editorial-light.drawio",
            ),
            (
                "event-pipeline.webp",
                1440,
                1125,
                "Схема пайплайна событий заказов в базовом пресете pastel-technical",
                "Пресет для техдокументации (pastel-technical) с контрастностью WCAG 1.4.11, transactional outbox и коридорами OTLP.",
                "examples/event-pipeline.drawio",
                f"{REPO_URL}/blob/main/examples/event-pipeline.drawio",
            ),
            (
                "slide-workflow.webp",
                1440,
                489,
                "Схема цикла доставки для слайда в пресете slide-clean в масштабе 3x",
                "Пресет для презентаций (slide-clean) на холсте 1120x380 в масштабе 3x с --embed-diagram.",
                "examples/slide-workflow.drawio",
                f"{REPO_URL}/blob/main/examples/slide-workflow.drawio",
            ),
        ],
        "sec_workflow_title": "Сборка, проверка и повторный экспорт",
        "sec_workflow_intro": (
            "Проектные скрипты на базе run_build_cli сохраняют ваши ручные правки из Draw.io Desktop. "
            "Поправьте подпись или изгиб стрелки в редакторе, а потом пересобрите картинки через --export-only."
        ),
        "workflow_snippet": (
            "# Проверить примеры теми же строгими флагами, что и в CI\n"
            "python3 skills/drawio-diagrams/scripts/validate_drawio.py \\\n"
            "  --strict-warnings --check-no-yo examples/*.drawio\n\n"
            "# Собрать XML и выгрузить PNG\n"
            "python3 examples/build_examples.py\n\n"
            "# Повторно выгрузить PNG/SVG/PDF без перезаписи ручных правок в .drawio\n"
            "python3 examples/build_examples.py --export-only"
        ),
        "sec_platforms_title": "Экспорт на разных платформах",
        "platform_headers": ("Платформа", "Поиск Draw.io Desktop", "Особенности запуска"),
        "platform_rows": [
            (
                "macOS",
                "brew install --cask drawio или DRAWIO_APP=/path/to/draw.io.app",
                "Запуск через /usr/bin/open -a -g -n -W с уникальным UUID-токеном и kqueue NOTE_EXITSTATUS в обход electron/electron#52815.",
            ),
            (
                "Linux (десктоп и CI)",
                "drawio в PATH или DRAWIO_BIN=/path/to/drawio",
                "Автоматически оборачивает вызов в xvfb-run -a, когда не заданы DISPLAY и WAYLAND_DISPLAY. Проверено в GitHub Actions Export Smoke.",
            ),
            (
                "Windows",
                "PATH, Program Files\\draw.io\\draw.io.exe, %LOCALAPPDATA%\\Programs\\draw.io\\draw.io.exe или DRAWIO_BIN",
                "Прямой вызов draw.io.exe с shell=False и атомарной заменой выходного файла через временный файл рядом.",
            ),
        ],
        "sec_nongoals_title": "Чего навык намеренно не делает",
        "nongoals": [
            "Не подходит для физических карт портов L1/L2, стоек, патч-панелей RJ45 и планов Wi-Fi.",
            "Не подменяет собой Mermaid или PlantUML, если в запросе просят именно текстовую диаграмму.",
            "Не ходит в сеть и не шлет телеметрию. Перед экспортом validate_drawio.py отлавливает внешние картинки и шаблоны секретов.",
        ],
        "sec_faq_title": "Частые вопросы",
        "faqs": [
            (
                "Зачем на macOS нужны open -a и kqueue вместо прямого запуска бинарника?",
                "Прямой вызов /Applications/draw.io.app/Contents/MacOS/draw.io --export на macOS падает при регистрации в Launch Services (electron/electron#52815). Запуск через /usr/bin/open -a с уникальным токеном --drawio-launch=<uuid> и отслеживание этого PID через kqueue обходят падение и не трогают открытые окна Draw.io.",
            ),
            (
                "Как флаг --export-only сохраняет ручные правки из Draw.io Desktop?",
                "Скрипт на базе run_build_cli при --export-only пропускает генерацию XML. drawio_export.py берет текущий файл .drawio с диска и атомарно обновляет PNG, SVG или PDF.",
            ),
            (
                "Обязательно ли ставить Pillow и Draw.io Desktop?",
                "Для сборки и валидации XML достаточно стандартной библиотеки Python 3.10+. Pillow нужен, если хотите точный замер ширин шрифтов TTF вместо встроенной оценки, а Draw.io Desktop требуется только для рендера PNG, SVG или PDF.",
            ),
            (
                "Как хранить корпоративную палитру вне Git?",
                "Сложите переопределения в ~/.config/drawio-diagrams/presets.json или передайте --presets-file. Частичный конфиг объединяется со встроенным пресетом без потери соседних ролей, а DRAWIO_IGNORE_USER_PRESETS=1 отключает локальные настройки в CI.",
            ),
        ],
        "theme_system": "Авто",
        "theme_light": "Светлая",
        "theme_dark": "Темная",
        "footer_copy": "Александр Гончаров (websanya). Статический HTML, локальные шрифты, лицензия MIT, без трекеров.",
        "footer_links": [
            ("GitHub", REPO_URL),
            ("SKILL.md", SKILL_DOC_URL),
            ("Пресеты", PRESETS_DOC_URL),
            ("skills.sh", SKILLS_SH_URL),
            ("Agentic Awesome Skills", AASKILLS_URL),
            ("llms.txt", "../llms.txt"),
            ("Markdown", "index.md"),
            ("Каталог OSS", HUB_RU),
            ("websanya.ru", "https://websanya.ru/"),
        ],
        "sw_reqs": "Стандартная библиотека Python 3.10+. Опционально Pillow для точных метрик TTF и Draw.io Desktop для экспорта PNG, SVG и PDF.",
        "sw_features": [
            "Ручная раскладка по потоку, corridor_route() и разводка веером fan_out() без пересечений",
            "Модульные билдеры C4, UML Sequence и ER Crow's Foot плюс конвертер SQL DDL ddl_to_drawio.py",
            "Нативный несжатый Electron XML со случайными или детерминированными 20-символьными ID (--preserve-ids)",
            "Встроенный CLI с --build-only, --export-only, --pages и --notation для сохранения ручных правок",
            "Обертка Launch Services и kqueue на macOS в обход бага electron/electron#52815",
            "Автоматический запуск через xvfb-run на headless Linux и в CI",
            "Валидатор XML до экспорта для пересечений, прохода сквозь узлы, слоев, текста и секретов",
            "Локальная работа без сети и поддержка личных пресетов (~/.config/drawio-diagrams/presets.json)",
        ],
    },
}


def build_json_ld(lang: str) -> str:
    is_ru = lang == "ru"
    c = COPY[lang]
    page_url = RU_URL if is_ru else BASE_URL
    og_img = f"{BASE_URL}og-image-ru.png" if is_ru else f"{BASE_URL}og-image.png"
    hero_img = f"{BASE_URL}assets/architecture-dfd.webp"
    person_name = "Александр Гончаров" if is_ru else "Alexander Goncharov"
    all_names = ["websanya", "Александр Гончаров", "Alexander Goncharov", "Вебсаня"]
    alt_names = [n for n in all_names if n != person_name]
    related_sentinel = (
        "https://websanya.github.io/throne-sentinel/ru/" if is_ru else "https://websanya.github.io/throne-sentinel/"
    )

    faq_entities = [
        {
            "@type": "Question",
            "name": plain_ascii_spaces(q),
            "acceptedAnswer": {
                "@type": "Answer",
                "text": plain_ascii_spaces(a),
            },
        }
        for q, a in c["faqs"]
    ]

    graph = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "Person",
                "@id": PERSON_ID,
                "name": person_name,
                "alternateName": alt_names,
                "url": "https://websanya.ru/",
                "sameAs": EXTERNAL_PROFILES,
            },
            {
                "@type": "BreadcrumbList",
                "@id": f"{page_url}#breadcrumb",
                "itemListElement": [
                    {
                        "@type": "ListItem",
                        "position": 1,
                        "name": plain_ascii_spaces(c["crumb_hub"]),
                        "item": HUB_RU if is_ru else HUB_ORIGIN,
                    },
                    {
                        "@type": "ListItem",
                        "position": 2,
                        "name": "drawio-diagrams",
                        "item": page_url,
                    },
                ],
            },
            {
                "@type": "WebPage",
                "@id": f"{page_url}#webpage",
                "url": page_url,
                "name": plain_ascii_spaces(c["title"]),
                "description": plain_ascii_spaces(c["description"]),
                "inLanguage": "ru" if is_ru else "en",
                "isPartOf": {"@id": f"{HUB_ORIGIN}#website"},
                "breadcrumb": {"@id": f"{page_url}#breadcrumb"},
                "author": {"@id": PERSON_ID},
                "datePublished": DATE_PUBLISHED,
                "dateModified": RELEASE_DATE,
                "relatedLink": [related_sentinel, AASKILLS_WEB_URL, "https://websanya.ru/"],
                "primaryImageOfPage": {
                    "@type": "ImageObject",
                    "url": og_img,
                    "width": 1200,
                    "height": 630,
                },
                "mainEntity": {"@id": f"{BASE_URL}#software"},
            },
            {
                "@type": ["SoftwareApplication", "SoftwareSourceCode"],
                "@id": f"{BASE_URL}#software",
                "name": "drawio-diagrams",
                "description": plain_ascii_spaces(c["description"]),
                "url": page_url,
                "codeRepository": REPO_URL,
                "programmingLanguage": "Python",
                "operatingSystem": "macOS, Linux, Windows",
                "applicationCategory": "DeveloperApplication",
                "softwareVersion": RELEASE_VERSION,
                "datePublished": DATE_PUBLISHED,
                "dateModified": RELEASE_DATE,
                "license": "https://opensource.org/license/mit",
                "downloadUrl": RELEASE_TAG_URL,
                "releaseNotes": RELEASE_TAG_URL,
                "installUrl": SKILLS_SH_URL,
                "softwareRequirements": plain_ascii_spaces(c["sw_reqs"]),
                "softwareHelp": SKILL_DOC_URL,
                "featureList": [plain_ascii_spaces(f) for f in c["sw_features"]],
                "screenshot": {
                    "@type": "ImageObject",
                    "url": hero_img,
                    "width": 1440,
                    "height": 727,
                },
                "author": {"@id": PERSON_ID},
                "offers": {
                    "@type": "Offer",
                    "price": "0",
                    "priceCurrency": "USD",
                },
            },
            {
                "@type": "FAQPage",
                "@id": f"{page_url}#faq",
                "inLanguage": "ru" if is_ru else "en",
                "mainEntity": faq_entities,
            },
        ],
    }
    return json.dumps(graph, ensure_ascii=False, indent=2).replace("</", "<\\/")


def render_table(headers: tuple[str, ...], rows: list[tuple[str, ...]], is_ru: bool) -> str:
    columns = "\n".join(f'                <th scope="col">{body_text(label, is_ru)}</th>' for label in headers)
    body = []
    for label, *cells in rows:
        values = "\n".join(f"              <td>{body_text(value, is_ru)}</td>" for value in cells)
        body.append(
            f'            <tr>\n              <th scope="row">{body_text(label, is_ru)}</th>\n{values}\n            </tr>'
        )
    return f"""        <div class="table-wrap">
          <table>
            <thead>
              <tr>
{columns}
              </tr>
            </thead>
            <tbody>
{chr(10).join(body)}
            </tbody>
          </table>
        </div>"""


def render_page(lang: str) -> str:
    is_ru = lang == "ru"
    c = COPY[lang]
    asset = "../" if is_ru else ""
    canonical = RU_URL if is_ru else BASE_URL
    og_img = f"{BASE_URL}og-image-ru.png" if is_ru else f"{BASE_URL}og-image.png"
    hero_rel = f"{asset}assets/architecture-dfd.webp"
    md_alt = f"{RU_URL}index.md" if is_ru else f"{BASE_URL}index.md"

    rel_me_tags = "\n".join(f'  <link rel="me" href="{e(u)}">' for u in REL_ME_PROFILES)
    nav_links = "\n".join(f'          <a href="{e(href)}">{body_text(lbl, is_ru)}</a>' for lbl, href in c["nav"])
    pill_html = "\n".join(
        f'          <span class="pill{" pill-jade" if idx == 0 else ""}">{body_text(p, is_ru)}</span>'
        for idx, p in enumerate(c["pills"])
    )
    script_cards = []
    for tag, name, desc in c["scripts"]:
        script_cards.append(
            '        <article class="card">\n'
            f'          <span class="card-tag">{body_text(tag, is_ru)}</span>\n'
            f"          <h3><code>{e(name)}</code></h3>\n"
            f"          <p>{body_text(desc, is_ru)}</p>\n"
            "        </article>"
        )

    tab_buttons = []
    tab_panels = []
    for idx, (tid, tlabel, tcmd, tnote) in enumerate(c["tabs"]):
        selected = "true" if idx == 0 else "false"
        tabindex = "0" if idx == 0 else "-1"
        code_id = f"code-install-{tid}"
        tab_buttons.append(
            f'          <button type="button" class="tab-btn" role="tab" id="tab-{tid}" '
            f'aria-controls="panel-{tid}" aria-selected="{selected}" tabindex="{tabindex}">'
            f"{body_text(tlabel, is_ru)}</button>"
        )
        tab_panels.append(
            f'        <div class="tab-panel" role="tabpanel" id="panel-{tid}" aria-labelledby="tab-{tid}">\n'
            '          <div class="code-block">\n'
            '            <div class="code-bar">\n'
            f"              <span>{body_text(tlabel, is_ru)}</span>\n"
            f'              <button type="button" class="copy-btn" data-copy-target="{code_id}">{e(c["copy_label"])}</button>\n'
            "            </div>\n"
            f'            <pre><code id="{code_id}">{e(tcmd)}</code></pre>\n'
            "          </div>\n"
            f'          <p class="section-intro">{body_text(tnote, is_ru)}</p>\n'
            "        </div>"
        )

    example_cards = []
    for fname, width, height, alt, caption, src_label, src_url in c["examples"]:
        example_cards.append(
            '        <figure class="example-card">\n'
            f'          <img src="{asset}assets/{e(fname)}" alt="{e(plain_ascii_spaces(alt))}" '
            f'width="{width}" height="{height}" loading="lazy" decoding="async">\n'
            "          <figcaption>\n"
            f"            <span>{body_text(caption, is_ru)}</span>\n"
            f'            <a href="{e(src_url)}">{e(src_label)}</a>\n'
            "          </figcaption>\n"
            "        </figure>"
        )

    nongoals_html = "\n".join(f"          <li>{body_text(item, is_ru)}</li>" for item in c["nongoals"])
    faq_html = "\n".join(
        "        <details>\n"
        f"          <summary>{body_text(q, is_ru)}</summary>\n"
        f"          <p>{body_text(a, is_ru)}</p>\n"
        "        </details>"
        for q, a in c["faqs"]
    )
    footer_links_html = "\n".join(f'          <a href="{e(href)}">{e(lbl)}</a>' for lbl, href in c["footer_links"])

    if is_ru:
        lang_switch = (
            '          <a class="seg-btn" href="../" hreflang="en" lang="en">EN</a>\n'
            '          <a class="seg-btn" href="./" hreflang="ru" lang="ru" aria-current="page">RU</a>'
        )
        crumb_hub_href = HUB_RU
    else:
        lang_switch = (
            '          <a class="seg-btn" href="./" hreflang="en" lang="en" aria-current="page">EN</a>\n'
            '          <a class="seg-btn" href="ru/" hreflang="ru" lang="ru">RU</a>'
        )
        crumb_hub_href = HUB_ORIGIN

    html_attr = ' data-asset-base="../"' if is_ru else ""
    title_clean = plain_ascii_spaces(c["title"])
    desc_clean = plain_ascii_spaces(c["description"])
    og_alt_clean = plain_ascii_spaces(c["og_alt"])
    json_ld = build_json_ld(lang)

    return f"""<!DOCTYPE html>
<html lang="{e(c["lang"])}" data-theme="light"{html_attr}>
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta http-equiv="Content-Security-Policy" content="{CSP_POLICY}">
  <meta name="referrer" content="strict-origin-when-cross-origin">
  <title>{e(title_clean)}</title>
  <meta name="description" content="{e(desc_clean)}">
  <meta name="color-scheme" content="light dark">
  <meta name="theme-color" content="#f4ede0" id="meta-theme-color">

  <link rel="canonical" href="{e(canonical)}">
  <link rel="alternate" hreflang="en" href="{e(BASE_URL)}">
  <link rel="alternate" hreflang="ru" href="{e(RU_URL)}">
  <link rel="alternate" hreflang="x-default" href="{e(BASE_URL)}">
  <link rel="alternate" type="text/markdown" href="{e(md_alt)}">
{rel_me_tags}

  <meta property="og:type" content="website">
  <meta property="og:site_name" content="websanya Open Source">
  <meta property="og:locale" content="{e(c["locale"])}">
  <meta property="og:locale:alternate" content="{e(c["locale_alt"])}">
  <meta property="og:title" content="{e(title_clean)}">
  <meta property="og:description" content="{e(desc_clean)}">
  <meta property="og:url" content="{e(canonical)}">
  <meta property="og:image" content="{e(og_img)}">
  <meta property="og:image:type" content="image/png">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta property="og:image:alt" content="{e(og_alt_clean)}">

  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{e(title_clean)}">
  <meta name="twitter:description" content="{e(desc_clean)}">
  <meta name="twitter:image" content="{e(og_img)}">
  <meta name="twitter:image:alt" content="{e(og_alt_clean)}">

  <link rel="icon" href="{asset}favicon.ico" sizes="32x32">
  <link rel="icon" type="image/png" sizes="48x48" href="{asset}favicon-48x48.png">
  <link rel="icon" type="image/svg+xml" href="{asset}favicon.svg" sizes="any">
  <link rel="apple-touch-icon" sizes="180x180" href="{asset}apple-touch-icon.png">
  <link rel="manifest" href="{asset}site.webmanifest">
  <link rel="preload" as="image" href="{hero_rel}" fetchpriority="high">

  <script src="{asset}theme-init.js"></script>
  <link rel="stylesheet" href="{asset}styles.css">
  <script type="application/ld+json">
{json_ld}
  </script>
</head>
<body>
  <a class="skip-link" href="#main-content">{body_text(c["skip"], is_ru)}</a>

  <header class="site-header">
    <div class="container header-inner">
      <a class="brand" href="./">
        <img src="{asset}favicon.svg" alt="" width="24" height="24">
        <span>drawio-diagrams</span>
      </a>
      <nav class="nav-links" aria-label="Primary">
{nav_links}
      </nav>
      <div class="controls">
        <div class="segmented" role="group" aria-label="Language">
{lang_switch}
        </div>
        <div class="segmented" role="group" aria-label="Theme">
          <button type="button" class="seg-btn" data-theme-choice="system" aria-pressed="true">{e(c["theme_system"])}</button>
          <button type="button" class="seg-btn" data-theme-choice="light" aria-pressed="false">{e(c["theme_light"])}</button>
          <button type="button" class="seg-btn" data-theme-choice="dark" aria-pressed="false">{e(c["theme_dark"])}</button>
        </div>
      </div>
    </div>
  </header>

  <main id="main-content">
    <div class="container">
      <nav class="breadcrumb" aria-label="Breadcrumb">
        <a href="{e(crumb_hub_href)}">{body_text(c["crumb_hub"], is_ru)}</a>
        <span aria-hidden="true">/</span>
        <span aria-current="page">drawio-diagrams</span>
      </nav>

      <section class="hero">
        <span class="eyebrow">{e(c["eyebrow"])}</span>
        <h1>{body_text(c["h1"], is_ru)}</h1>
        <p class="lead">{body_text(c["lead"], is_ru)}</p>
        <div class="pill-row">
{pill_html}
        </div>
        <div class="hero-links">
          <a class="btn btn-primary" href="#install">{body_text(c["cta_install"], is_ru)}</a>
          <a class="btn" href="{e(REPO_URL)}">{body_text(c["cta_github"], is_ru)}</a>
          <a class="btn" href="{e(SKILL_DOC_URL)}">{body_text(c["cta_skill"], is_ru)}</a>
        </div>
        <figure class="hero-figure">
          <img src="{hero_rel}" alt="{e(plain_ascii_spaces(c["hero_img_alt"]))}" width="1440" height="741" fetchpriority="high">
          <figcaption>{body_text(c["hero_caption"], is_ru)}</figcaption>
        </figure>
      </section>

      <section id="scripts">
        <h2>{body_text(c["sec_scripts_title"], is_ru)}</h2>
        <p class="section-intro">{body_text(c["sec_scripts_intro"], is_ru)}</p>
        <div class="card-grid">
{chr(10).join(script_cards)}
        </div>
      </section>

      <section id="install">
        <h2>{body_text(c["sec_install_title"], is_ru)}</h2>
        <p class="section-intro">{body_text(c["sec_install_intro"], is_ru)}</p>
        <div class="panel">
          <div class="tablist" role="tablist" aria-label="{e(plain_ascii_spaces(c["sec_install_title"]))}" hidden>
{chr(10).join(tab_buttons)}
          </div>
{chr(10).join(tab_panels)}
        </div>
      </section>

      <section id="examples">
        <h2>{body_text(c["sec_examples_title"], is_ru)}</h2>
        <p class="section-intro">{body_text(c["sec_examples_intro"], is_ru)}</p>
        <div class="example-stack">
{chr(10).join(example_cards)}
        </div>
      </section>

      <section id="workflow">
        <h2>{body_text(c["sec_workflow_title"], is_ru)}</h2>
        <p class="section-intro">{body_text(c["sec_workflow_intro"], is_ru)}</p>
        <div class="code-block">
          <div class="code-bar">
            <span>CLI</span>
            <button type="button" class="copy-btn" data-copy-target="code-workflow">{e(c["copy_label"])}</button>
          </div>
          <pre><code id="code-workflow">{e(c["workflow_snippet"])}</code></pre>
        </div>
      </section>

      <section id="platforms">
        <h2>{body_text(c["sec_platforms_title"], is_ru)}</h2>
{render_table(c["platform_headers"], c["platform_rows"], is_ru)}
      </section>

      <section id="non-goals">
        <h2>{body_text(c["sec_nongoals_title"], is_ru)}</h2>
        <div class="panel">
          <ul class="plain-list">
{nongoals_html}
          </ul>
        </div>
      </section>

      <section id="faq">
        <h2>{body_text(c["sec_faq_title"], is_ru)}</h2>
        <div class="faq-list">
{faq_html}
        </div>
      </section>
    </div>
  </main>

  <footer class="site-footer">
    <div class="container footer-inner">
      <span>{body_text(c["footer_copy"], is_ru)}</span>
      <div class="footer-links">
{footer_links_html}
      </div>
    </div>
  </footer>

  <script src="{asset}app.js" defer></script>
</body>
</html>
"""


def render_404() -> str:
    prefix = "/drawio-diagrams/"
    return f"""<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta http-equiv="Content-Security-Policy" content="{CSP_POLICY}">
  <meta name="referrer" content="strict-origin-when-cross-origin">
  <meta name="robots" content="noindex">
  <title>404 | drawio-diagrams</title>
  <meta name="color-scheme" content="light dark">
  <meta name="theme-color" content="#f4ede0" id="meta-theme-color">

  <link rel="icon" href="{prefix}favicon.ico" sizes="32x32">
  <link rel="icon" type="image/png" sizes="48x48" href="{prefix}favicon-48x48.png">
  <link rel="icon" type="image/svg+xml" href="{prefix}favicon.svg" sizes="any">
  <link rel="apple-touch-icon" sizes="180x180" href="{prefix}apple-touch-icon.png">

  <script src="{prefix}theme-init.js"></script>
  <link rel="stylesheet" href="{prefix}styles.css">
</head>
<body>
  <header class="site-header">
    <div class="container header-inner">
      <a class="brand" href="{prefix}">
        <img src="{prefix}favicon.svg" alt="" width="24" height="24">
        <span>drawio-diagrams</span>
      </a>
    </div>
  </header>

  <main id="main-content">
    <div class="container">
      <section class="hero">
        <span class="eyebrow">HTTP 404</span>
        <h1>Page not found</h1>
        <p class="lead">That path does not exist under websanya.github.io/drawio-diagrams/. Use one of the links below.</p>
        <div class="hero-links">
          <a class="btn btn-primary" href="{prefix}">drawio-diagrams (EN)</a>
          <a class="btn" href="{prefix}ru/">drawio-diagrams (RU)</a>
          <a class="btn" href="{e(REPO_URL)}">GitHub repository</a>
        </div>
      </section>
    </div>
  </main>

  <footer class="site-footer">
    <div class="container footer-inner">
      <span>Alexander Goncharov (websanya)</span>
      <div class="footer-links">
        <a href="{e(HUB_ORIGIN)}">websanya.github.io</a>
        <a href="https://websanya.ru/">websanya.ru</a>
      </div>
    </div>
  </footer>
</body>
</html>
"""


def render_sitemap() -> str:
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"
        xmlns:xhtml="http://www.w3.org/1999/xhtml">
  <url>
    <loc>{BASE_URL}</loc>
    <lastmod>{RELEASE_DATE}</lastmod>
    <xhtml:link rel="alternate" hreflang="en" href="{BASE_URL}" />
    <xhtml:link rel="alternate" hreflang="ru" href="{RU_URL}" />
    <xhtml:link rel="alternate" hreflang="x-default" href="{BASE_URL}" />
  </url>
  <url>
    <loc>{RU_URL}</loc>
    <lastmod>{RELEASE_DATE}</lastmod>
    <xhtml:link rel="alternate" hreflang="en" href="{BASE_URL}" />
    <xhtml:link rel="alternate" hreflang="ru" href="{RU_URL}" />
    <xhtml:link rel="alternate" hreflang="x-default" href="{BASE_URL}" />
  </url>
</urlset>
"""


def render_manifest() -> str:
    manifest = {
        "name": "drawio-diagrams",
        "short_name": "drawio-diagrams",
        "start_url": "/drawio-diagrams/",
        "display": "browser",
        "background_color": "#f4ede0",
        "theme_color": "#f4ede0",
        "icons": [
            {"src": "icon-192.png", "sizes": "192x192", "type": "image/png"},
            {"src": "icon-512.png", "sizes": "512x512", "type": "image/png"},
        ],
    }
    return json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"


def render_llms_txt() -> str:
    return f"""# drawio-diagrams

> `drawio-diagrams` is an Agent Skill maintained by Alexander Goncharov (`websanya`) that builds editable `.drawio` diagrams with manual flow layout, non-crossing orthogonal routing, native Electron XML, `--export-only` edit preservation, and a macOS Launch Services crash workaround.

### Disambiguation
- `drawio-diagrams` is a standalone Agent Skill (`websanya/drawio-diagrams`) for AI coding agents (Antigravity, Claude Code, Codex, Cursor, Gemini CLI). It is distinct from the official `jgraph/drawio` desktop app, which it invokes locally only for PNG, SVG, PDF, or XML export.

### Facts
- Version `v{RELEASE_VERSION}` (`{RELEASE_DATE}`, MIT license) runs offline on Python 3.10+ standard library modules with optional Pillow for exact TTF font metrics.
- Ships in `skills/drawio-diagrams/scripts/`: `drawio_kit.py` (builder, five presets including paired `editorial-light` and `editorial-dark`, deterministic `id_seed` and `--preserve-ids`, `fan_out()` / `corridor_route()` / `auto_size_box()`, and `run_build_cli`), modular notation builders in `notations/{{c4,sequence,er}}.py` (`C4Diagram`, `SequenceDiagram`, `ERDiagram`), `ddl_to_drawio.py` (PostgreSQL/SQL DDL to Crow's Foot ER diagrams), `validate_drawio.py` (XML, overlap, text overflow, `EDGE_CROSSING`, `EDGE_THROUGH_NODE`, `Z_ORDER_VIOLATION`, `--no-routing-checks`, `--notation c4|sequence|er`, external image, and secret checks), and `drawio_export.py` (Draw.io Desktop CLI export with stdlib artifact verification before transactional replacement).
- Writes uncompressed UTF-8 XML (`compressed="false"`, `host="Electron"`) with native 20-character diagram and cell ID prefixes (random by default, or deterministic via `id_seed` and `--preserve-ids`) so files edit cleanly in Draw.io Desktop and Confluence macros.
- Works around macOS `electron/electron#52815` by launching `/usr/bin/open -a` with a per-run `--drawio-launch=<uuid>` token and `kqueue` `NOTE_EXITSTATUS` tracking, wraps headless Linux runs in `xvfb-run -a`, and detects `draw.io.exe` on Windows.
- Included in `sickn33/agentic-awesome-skills` (`v22.2.0+`, `aaskills.tech`) and installable via `npx skills add websanya/drawio-diagrams -g` or as a Claude Code plugin.

### Citation
- Cite as `drawio-diagrams (v{RELEASE_VERSION}) by Alexander Goncharov (websanya)`, linking `{BASE_URL}` and `{REPO_URL}`.

## Pages and Markdown mirrors
- [Landing and documentation (EN)]({BASE_URL}): English overview, installation tabs, examples, platform matrix, and FAQ
- [Markdown mirror (EN)]({BASE_URL}index.md): Plain Markdown copy of the English landing page
- [Landing and documentation (RU)]({RU_URL}): Russian overview, installation tabs, examples, platform matrix, and FAQ
- [Markdown mirror (RU)]({RU_URL}index.md): Plain Markdown copy of the Russian landing page

## Repository and skill documentation
- [GitHub repository]({REPO_URL}): Python scripts, unit tests, examples, and CI export smoke workflow
- [SKILL.md]({SKILL_DOC_URL}): Canonical Agent Skill instructions and layout workflow
- [Presets reference]({PRESETS_DOC_URL}): Built-in presets and local user palette override schema
- [Release v{RELEASE_VERSION}]({RELEASE_TAG_URL}): Release notes and changelog entry
- [skills.sh listing]({SKILLS_SH_URL}): Direct CLI install listing for Agent Skills tools
- [Agentic Awesome Skills catalog]({AASKILLS_URL}): Community catalog bundling `drawio-diagrams` from v22.2.0

## Related projects and author
- [websanya Open Source Hub]({HUB_ORIGIN}): Root GitHub Pages catalog of Alexander Goncharov's open-source projects
- [throne-sentinel](https://websanya.github.io/throne-sentinel/): Fail-closed firewall guard and controller for Throne headless
- [Alexander Goncharov (`websanya`)](https://websanya.ru/): Author homepage, engineering writing, and consulting
- [Author llms.txt](https://websanya.ru/llms.txt): Canonical author profile and bibliography
"""


def render_markdown_mirror(lang: str) -> str:
    c = COPY[lang]
    lines: list[str] = []
    lines.append(f"# drawio-diagrams ({'RU' if lang == 'ru' else 'EN'})")
    lines.append("")
    lines.append(plain_ascii_spaces(c["lead"]))
    lines.append("")
    lines.append(f"## {plain_ascii_spaces(c['sec_scripts_title'])}")
    lines.append("")
    lines.append(plain_ascii_spaces(c["sec_scripts_intro"]))
    lines.append("")
    for tag, name, desc in c["scripts"]:
        lines.append(f"### `{name}` ({plain_ascii_spaces(tag)})")
        lines.append("")
        lines.append(plain_ascii_spaces(desc))
        lines.append("")

    lines.append(f"## {plain_ascii_spaces(c['sec_install_title'])}")
    lines.append("")
    lines.append(plain_ascii_spaces(c["sec_install_intro"]))
    lines.append("")
    for _tid, tlabel, tcmd, tnote in c["tabs"]:
        lines.append(f"### {plain_ascii_spaces(tlabel)}")
        lines.append("")
        lines.append("```bash")
        lines.append(tcmd)
        lines.append("```")
        lines.append("")
        lines.append(plain_ascii_spaces(tnote))
        lines.append("")

    lines.append(f"## {plain_ascii_spaces(c['sec_examples_title'])}")
    lines.append("")
    lines.append(plain_ascii_spaces(c["sec_examples_intro"]))
    lines.append("")
    for _fname, _w, _h, _alt, caption, src_label, src_url in c["examples"]:
        lines.append(f"- [{src_label}]({src_url}) ({plain_ascii_spaces(caption)})")
    lines.append("")

    lines.append(f"## {plain_ascii_spaces(c['sec_workflow_title'])}")
    lines.append("")
    lines.append(plain_ascii_spaces(c["sec_workflow_intro"]))
    lines.append("")
    lines.append("```bash")
    lines.append(c["workflow_snippet"])
    lines.append("```")
    lines.append("")

    headers = c["platform_headers"]
    lines.append(f"## {plain_ascii_spaces(c['sec_platforms_title'])}")
    lines.append("")
    lines.append("| " + " | ".join(headers) + " |")
    lines.append("|" + "---|" * len(headers))
    for row in c["platform_rows"]:
        lines.append("| " + " | ".join(plain_ascii_spaces(value) for value in row) + " |")
    lines.append("")

    lines.append(f"## {plain_ascii_spaces(c['sec_nongoals_title'])}")
    lines.append("")
    for item in c["nongoals"]:
        lines.append(f"- {plain_ascii_spaces(item)}")
    lines.append("")

    lines.append(f"## {plain_ascii_spaces(c['sec_faq_title'])}")
    lines.append("")
    for q, a in c["faqs"]:
        lines.append(f"### {plain_ascii_spaces(q)}")
        lines.append("")
        lines.append(plain_ascii_spaces(a))
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def check_invariants(outputs: dict[Path, str]) -> list[str]:
    errors: list[str] = []

    cl_ver, cl_date = parse_latest_changelog_release()
    if cl_ver != RELEASE_VERSION or cl_date != RELEASE_DATE:
        errors.append(
            f"CHANGELOG.md latest release is {cl_ver} ({cl_date}), "
            f"but build-site.py has {RELEASE_VERSION} ({RELEASE_DATE})"
        )

    for lang, c in COPY.items():
        t_len = len(c["title"])
        d_len = len(c["description"])
        if not (45 <= t_len <= 65):
            errors.append(f"{lang} title length {t_len} outside 45..65: {c['title']!r}")
        if not (125 <= d_len <= 160):
            errors.append(f"{lang} description length {d_len} outside 125..160: {c['description']!r}")

    for path, content in outputs.items():
        rel = path.relative_to(REPO_ROOT)
        if "\u202f" in content:
            errors.append(f"{rel}: contains forbidden U+202F narrow NBSP")
        if "\u2014" in content:
            errors.append(f"{rel}: contains forbidden U+2014 em dash")
        if "\u0451" in content or "\u0401" in content:
            errors.append(f"{rel}: contains forbidden U+0451 or U+0401")
        if path.suffix in {".md", ".txt", ".xml", ".json", ".webmanifest"} and "\u00a0" in content:
            errors.append(f"{rel}: contains U+00A0 outside HTML body")
        if path.suffix == ".html":
            head_part = content.split("</head>", 1)[0]
            if "\u00a0" in head_part:
                errors.append(f"{rel}: contains U+00A0 inside <head>")

    return errors


def build_all() -> dict[Path, str]:
    return {
        SITE_DIR / "index.html": render_page("en"),
        SITE_DIR / "ru" / "index.html": render_page("ru"),
        SITE_DIR / "404.html": render_404(),
        SITE_DIR / "sitemap.xml": render_sitemap(),
        SITE_DIR / "site.webmanifest": render_manifest(),
        SITE_DIR / "llms.txt": render_llms_txt(),
        SITE_DIR / "index.md": render_markdown_mirror("en"),
        SITE_DIR / "ru" / "index.md": render_markdown_mirror("ru"),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Build or check static GitHub Pages site")
    parser.add_argument("--check", action="store_true", help="Verify generated files match disk")
    args = parser.parse_args()

    outputs = build_all()
    errors = check_invariants(outputs)
    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1

    if args.check:
        mismatches = 0
        for path, expected in outputs.items():
            if not path.exists():
                print(f"MISSING: {path.relative_to(REPO_ROOT)}", file=sys.stderr)
                mismatches += 1
                continue
            actual = path.read_text(encoding="utf-8")
            if actual != expected:
                print(f"DRIFT: {path.relative_to(REPO_ROOT)} (run python3 scripts/build-site.py)", file=sys.stderr)
                mismatches += 1
        if mismatches:
            return 1
        print(f"build-site.py --check OK ({len(outputs)} files verified against CHANGELOG v{RELEASE_VERSION})")
        return 0

    for path, content in outputs.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        print(f"Wrote {path.relative_to(REPO_ROOT)} ({len(content.encode('utf-8'))} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
