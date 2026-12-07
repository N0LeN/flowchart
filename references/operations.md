# Существующие API Flowchart Studio

Запускай Python с корнем навыка в `PYTHONPATH`, как указано в `SKILL.md`. Здесь `source`, `input_path`, `output_path`, `project_path` и `directory` — данные и пути конкретного запроса. Выполняй только нужный фрагмент. API не исполняет входную программу.

## Разбор, сцена, анализ и PDF

```python
from flowchart_studio2 import legacy
from flowchart_studio2.core import analyze_source
from flowchart_studio2.export import export_scene, export_pdf
source = legacy.read_text_file(input_path)
program, scene, mapping = analyze_source(source, 'auto', {'labels': 'pm'})
issues = legacy.analyze(program)  # [(line|None, kind, text), ...]
export_scene(scene, output_path)  # .svg, .png или .pdf
```

Языки: `auto`, `python`, `cpp`, `csharp`. Опции раскладки: `labels='pm'` либо `'yn'`. `mapping` содержит `NodeMapping(node_id, line, label, kind)`; идентификаторы зависят от индексов исходных операторов и не стабильны при редактировании.

`export_scene(scene, filename, png_scale=2)` использует оригинальные SVG/PNG и ReportLab PDF. `export_pdf(scene, filename, page='A4', landscape=False)` также принимает существующее значение `page='A3'`. Одна страница, масштабирование с сохранением пропорций. Эти параметры уже есть в API, но не в CLI. Не заменяй экспорт Qt-сцены экспортом исходной сцены: ручные сдвиги в ней отсутствуют.

## Экспорт отдельных функций и команд

Оригинальная операция Tk `export_each` использует следующие вызовы и имена:

```python
import os
import re
options = {'labels': 'yn'}  # выбранные подписи; 'pm' для +/-
for i, function in enumerate(program.funcs, 1):
    sub = legacy.Program([function], program.lang)
    name = 'main' if function.is_main else re.sub(r'\W+', '_', function.name)
    base = os.path.join(directory, '%02d_%s' % (i, name))
    legacy.scene_to_files(sub, base + '.svg', options)
    try:
        legacy.scene_to_files(sub, base + '.png', options)
    except Exception:
        pass  # исходный Tk сохраняет SVG, даже если PNG недоступен
```

Для исходной операции `all_charts` загрузи проект через `legacy.load_project(project_path)`, перебери `project['teams']` с нумерацией от 1, пропуская пустой `code`. Для каждой команды вызови `legacy.parse_code(team['code'], team['lang'])`, `legacy.build_scene(program, options)`, `legacy.to_svg(scene)` и при возможности `legacy.to_png(scene, path)`. Имена исходной операции: `team1.svg`/`team1.png` … `team4.svg`/`team4.png`. Сообщай ошибки конкретных команд, сохраняя успешные результаты. Не добавляй новые CLI-режимы.

## Четыре команды и замечания: исходный JSON

`legacy.new_project()` возвращает четыре записи `{'lang': 'Авто', 'code': ''}` в `teams` и список `notes`.

Замечание: `{'author': 0, 'target': 1, 'line': '3', 'kind': 'Ошибка', 'text': '...'}`. `author=0` означает автоанализ, `1..4` — команды; `target=1..4`. `line` — строка, допускается пустое значение. Категории исходника в `legacy.NOTE_KINDS`: `Ошибка`, `Недочёт`, `Предложение`, `Оформление (ГОСТ)`.

Используй `legacy.load_project(path)`, `legacy.save_project(path, project)`, `legacy.merge_project(project['teams'], project['notes'])`. Загрузка дополняет/обрезает команды до четырёх. Добавление/изменение/удаление замечаний — изменение соответствующих записей `notes` с сохранением этой схемы. Автоанализ команды добавляет для каждого `(line, kind, text)` запись с `author=0`, `target=номер команды`, `line=str(line or '')`; одинаковые записи повторно не добавляются, как в Tk `team_autoanalyze`. Объединённый текст возвращает только `merge_project`.

## Проекты Qt `.fcs` и восстановление

```python
from flowchart_studio2.storage import (
    save, load, recovery_path, save_snapshot, list_snapshots,
)
data = load(project_path)
# format_version=2, code: str, language: str, overrides: dict
save(output_path, data['code'], data['language'], data.get('overrides', {}))
```

`overrides` сопоставляет строковый индекс примитива сцены с `[dx, dy]`; сохраняй полученные значения. `save` пишет атомарно. `save_snapshot(recovery_path(project_path), code, language, overrides)` хранит текущий файл и девять предыдущих; `list_snapshots(path)` перечисляет существующие снимки, `load` читает выбранный снимок.

`storage.load` при импорте старого JSON берёт **первую непустую команду**, оставляя все команды в `legacy_teams`; это не полная миграция замечаний/команд. Для работы со всеми командами используй `legacy.load_project`, а не эту миграцию. `.fcs` не передаётся парсеру как исходный код.

Qt всегда строит подписи `+/-`; `.fcs` не хранит настройку `Да/Нет`. Это исходное поведение: при открытии `.fcs` не обещай сохранения настройки подписей из отдельного CLI/API-экспорта.

Для экспорта `.fcs` с ручными сдвигами используй существующий Qt путь: создай `QApplication`, `desktop.MainWindow`, выставь `window._loading=True`, перенеси `code` в `window.editor`, `language` в `window.language`, `overrides` в `window.overrides`, затем `window._loading=False; window.build()`. Вызови `qt_export.export_graphics_scene(window.graphics, output_path, png_scale=2, margin=24)`. Это исходный WYSIWYG-экспорт SVG/PNG/PDF A4, включая группированные подписи и эвристически переподключённые линии. Для работы без окна допустим штатный режим Qt `QT_QPA_PLATFORM=offscreen`; интерактивным действиям нужен дисплей.

## Интерактивные операции

Tk предоставляет исходный редактор/предпросмотр/масштаб, примеры трёх языков, экспорт схем, экспорт по функциям и командам, четыре команды, CRUD замечаний, автоанализ и JSON-сборку.

Qt предоставляет редактор, автообновление, масштаб/панорамирование/подгонку, перемещение фигур с подписями, undo/redo/reset, поиск, дерево строк и навигацию, открытие исходников/проектов, save/save-as, recovery и экспорт сцены. Используй эти действия в исходном окне, если запрос требует интерактивного редактирования. Отдельного протокола GUI-автоматизации у проекта нет.
