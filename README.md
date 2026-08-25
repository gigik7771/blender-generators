# 🧰 Blender Generators — аддоны для процедурной генерации

**Портфельный проект: Python + bpy + bmesh — автоматизация 3D-пайплайна.**

Два аддона для Blender 4.2+: по нажатию кнопки строят параметрическую
геометрию — без ручного моделирования. Оба покрыты headless-тестами
(pip-пакет `bpy`, CI-подход) и рендер-превью из автотестов.

| Stairs Generator | Building Generator |
|---|---|
| ![лестница](stairs-generator/renders/stairs_preview.png) | ![улица](building-generator/renders/street_preview.png) |
| Параметрическая лестница: ступени, тетивы, перила, 2 материала | Процедурное здание: окна (часть — emissive), балконы, seed-вариации, 4 материала |

## Что внутри

- **[stairs-generator/](stairs-generator/)** — генератор лестниц (N-панель → «Генераторы»)
- **[building-generator/](building-generator/)** — генератор зданий (та же вкладка)
- каждый аддон — единый `.py` (ставится через `Install from Disk…`), рядом `test_headless.py`, README и рендеры

## Технические приёмы (то, что проверяется на собеседованиях)

| Приём | Где используется |
|---|---|
| `bpy.props` + `PropertyGroup` + N-панель | UI обоих аддонов |
| `bmesh.ops` — процедурная геометрия кодом | ступени/тетивы/корпус/окна |
| `random.Random(seed)` — воспроизводимая процедурность | балконы, горящие окна, цвет фасада |
| `material_index` по граням в bmesh | бетон/металл, стекло/рамы/свет |
| Шейдеры нодами из кода (`ShaderNodeEmission`) | светящиеся окна вечером |
| Headless-тесты без GUI (`pip install bpy`) | `test_headless.py` в обеих папках |
| Экспорт OBJ через `bpy.ops` | проверено тестами |

## Быстрый старт

```bash
# 1) установка аддона в Blender:
#    Edit → Preferences → Add-ons → ⌄ → Install from Disk… → *.py → галочка
# 2) в 3D-вьюпорте: N → вкладка «Генераторы»

# headless-тест (по желанию, Python 3.11+):
pip install bpy
python stairs-generator/test_headless.py
python building-generator/test_headless.py
```

## Результаты автотестов (bpy 5.2.1)

- Stairs: 352 вершин / 264 грани / 2 материала, экспорт OBJ ✔
- Building: улица из 3 зданий, 7 950 граней, рендер Cycles ✔

## Автор

<Алексей> — начинающий Technical Artist / 3D-инструменталист.
Стек: Blender (bmesh, bpy), Python, автоматизация пайплайна, тесты.

## Лицензия

MIT — см. [LICENSE](LICENSE)
