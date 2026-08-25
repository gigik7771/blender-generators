# -*- coding: utf-8 -*-
# ==========================================================================
#  Building Generator — процедурный генератор зданий для Blender
#  Учебный аддон №2 (стек: Python + bpy + bmesh + random.seed)
#  Из параметров строит многоэтажку: корпус, окна (часть светится),
#  балконы со случайностью, вход, парапет, 4 авто-материала.
# ==========================================================================
import bpy
import bmesh
import math
import random
import colorsys

from bpy.props import (
    IntProperty, FloatProperty, BoolProperty, PointerProperty,
)
from bpy.types import Operator, Panel, PropertyGroup

bl_info = {
    "name": "Building Generator",
    "author": "Ваше Имя (замените при публикации!)",
    "version": (1, 0, 0),
    "blender": (4, 2, 0),
    "location": "3D-вьюпорт > N-панель > вкладка «Генераторы»",
    "description": "Процедурная генерация зданий: этажи, окна, балконы, seed-вариации",
    "category": "Mesh",
}


# --------------------------------------------------------------------------
# 1. ПАРАМЕТРЫ
# --------------------------------------------------------------------------
class BUILDING_PG_props(PropertyGroup):
    floors: IntProperty(name="Этажи", default=9, min=1, max=120)
    floor_height: FloatProperty(name="Высота этажа", default=3.0,
                                min=2.2, soft_max=6.0, unit='LENGTH')
    width: FloatProperty(name="Ширина", default=18.0,
                         min=4.0, soft_max=80.0, unit='LENGTH')
    depth: FloatProperty(name="Глубина", default=12.0,
                         min=4.0, soft_max=40.0, unit='LENGTH')
    windows_x: IntProperty(name="Окон по X", default=6, min=1, max=40)
    windows_y: IntProperty(name="Окон по Y", default=4, min=1, max=40)
    window_width: FloatProperty(name="Ширина окна", default=1.4,
                                min=0.4, soft_max=4.0, unit='LENGTH')
    window_height: FloatProperty(name="Высота окна", default=1.5,
                                 min=0.4, soft_max=4.0, unit='LENGTH')
    balconies: BoolProperty(name="Балконы", default=True)
    balcony_chance: FloatProperty(name="Доля балконов", default=0.5,
                                  min=0.0, max=1.0, subtype='FACTOR')
    lit_ratio: FloatProperty(name="Горящих окон", default=0.15,
                             min=0.0, max=1.0, subtype='FACTOR')
    parapet: BoolProperty(name="Парапет", default=True)
    seed: IntProperty(name="Seed", default=42,
                      description="Одно число = один вариант здания")
    auto_material: BoolProperty(name="Автосвет", default=True)


# --------------------------------------------------------------------------
# 2. ГЕОМЕТРИЯ
# --------------------------------------------------------------------------
def add_box(bm, center, size, mat_index=0):
    """Коробка в bmesh с немедленной разметкой материала на её грани."""
    ret = bmesh.ops.create_cube(bm, size=1.0)
    verts = ret["verts"]
    bmesh.ops.scale(bm, verts=verts, vec=size)
    bmesh.ops.translate(bm, verts=verts, vec=center)
    for v in verts:                      # 8 вершин куба -> 6 грань
        for f in v.link_faces:
            f.material_index = mat_index
    return verts


def add_window(bm, cx, cz, wall_coord, axis, p, rng, lit_chance):
    """Окно = светящаяся/тёмная стеклянная вставка в раме.
    axis='Y' — окно на фасаде, нормаль вдоль Y; axis='X' — вдоль X.
    wall_coord — координата стены по этой оси (со знаком стороны).
    """
    w, h = p.window_width, p.window_height
    out = 0.02                          # рама: чуть утоплена в стену
    out2 = 0.06                         # стекло: выступает дальше рамы
    lit = rng.random() < lit_chance
    glass_idx = 3 if lit else 1         # 3 = светящееся стекло
    if axis == 'Y':
        add_box(bm, (cx, wall_coord + math.copysign(out, wall_coord), cz),
                (w + 0.16, 0.04, h + 0.16), mat_index=2)          # рама
        add_box(bm, (cx, wall_coord + math.copysign(out2, wall_coord), cz),
                (w, 0.05, h), mat_index=glass_idx)                # стекло
    else:
        add_box(bm, (wall_coord + math.copysign(out, wall_coord), cx, cz),
                (0.04, w + 0.16, h + 0.16), mat_index=2)
        add_box(bm, (wall_coord + math.copysign(out2, wall_coord), cx, cz),
                (0.05, w, h), mat_index=glass_idx)


def add_balcony(bm, cx, floor_z, p):
    """Плита + простые перила по трём сторонам (фронтальный фасад +Y)."""
    bw = p.window_width * 1.5           # ширина балкона
    bd = 1.1                            # вынос
    y0 = p.depth / 2                    # стена фронта
    add_box(bm, (cx, y0 + bd / 2, floor_z + 0.06), (bw, bd, 0.12), 0)
    rail_h = 1.0
    add_box(bm, (cx, y0 + bd, floor_z + 0.12 + rail_h / 2),
            (bw, 0.05, rail_h), 0)                                   # фронт
    add_box(bm, (cx - bw / 2, y0 + bd / 2, floor_z + 0.12 + rail_h / 2),
            (0.05, bd, rail_h), 0)                                   # бок 1
    add_box(bm, (cx + bw / 2, y0 + bd / 2, floor_z + 0.12 + rail_h / 2),
            (0.05, bd, rail_h), 0)                                   # бок 2


def build_building(p):
    """Главный построитель. Возвращает (bmesh, статистика)."""
    bm = bmesh.new()
    rng = random.Random(p.seed)         # весь «случайный» вид здания
    H = p.floors * p.floor_height

    # --- 2.1 Корпус --------------------------------------------------------
    add_box(bm, (0, 0, H / 2), (p.width, p.depth, H), 0)

    # --- 2.2 Фасады вдоль X (фронт +Y и тыл -Y) ----------------------------
    spacing_x = p.width / p.windows_x
    for side in (1, -1):
        wall_y = side * p.depth / 2
        for c in range(p.windows_x):
            cx = -p.width / 2 + (c + 0.5) * spacing_x
            for f in range(p.floors):
                cz = f * p.floor_height + p.floor_height * 0.55
                add_window(bm, cx, cz, wall_y, 'Y', p, rng, p.lit_ratio)
                # балконы — только на фронтальном фасаде, не в первом этаже
                if (side == 1 and p.balconies and f > 0
                        and rng.random() < p.balcony_chance):
                    add_balcony(bm, cx, f * p.floor_height, p)

    # --- 2.3 Торцевые фасады (вдоль Y) --------------------------------------
    spacing_y = p.depth / p.windows_y
    for side in (1, -1):
        wall_x = side * p.width / 2
        for c in range(p.windows_y):
            cy = -p.depth / 2 + (c + 0.5) * spacing_y
            for f in range(p.floors):
                cz = f * p.floor_height + p.floor_height * 0.55
                add_window(bm, cy, cz, wall_x, 'X', p, rng, p.lit_ratio)

    # --- 2.4 Вход + козырёк (фронт) -----------------------------------------
    add_box(bm, (0, p.depth / 2 + 0.05, 1.25), (1.8, 0.15, 2.5), 2)
    add_box(bm, (0, p.depth / 2 + 0.8, 2.75), (3.2, 1.5, 0.15), 2)

    # --- 2.5 Парапет на крыше ------------------------------------------------
    if p.parapet:
        t, ph = 0.15, 0.6
        add_box(bm, (0, (p.depth - t) / 2, H + ph / 2), (p.width, t, ph), 0)
        add_box(bm, (0, -(p.depth - t) / 2, H + ph / 2), (p.width, t, ph), 0)
        add_box(bm, ((p.width - t) / 2, 0, H + ph / 2), (t, p.depth, ph), 0)
        add_box(bm, (-(p.width - t) / 2, 0, H + ph / 2), (t, p.depth, ph), 0)

    bm.normal_update()
    stats = dict(floors=p.floors, height=H,
                 faces=len(bm.faces), seed=p.seed)
    return bm, stats


# --------------------------------------------------------------------------
# 3. МАТЕРИАЛЫ: 0 стены, 1 стекло, 2 пластик, 3 стекло-свет
# --------------------------------------------------------------------------
def ensure_materials(obj, p):
    if not p.auto_material:
        return
    rng = random.Random(p.seed + 999)
    # цвет стен слегка зависит от seed — дома из одного аддона разные
    r, g, b = colorsys.hsv_to_rgb(
        0.09 + 0.05 * rng.random(),      # тёплый оттенок
        0.04 + 0.10 * rng.random(),      # слабая насыщенность
        0.45 + 0.20 * rng.random(),      # яркость
    )
    specs = (
        ("BG_Стены", (r, g, b, 1.0), 0.9, 0.0),
        ("BG_Стекло", (0.05, 0.08, 0.11, 1.0), 0.12, 0.4),
        ("BG_Пластик", (0.87, 0.86, 0.82, 1.0), 0.5, 0.0),
    )
    for name, color, rough, metal in specs:
        mat = bpy.data.materials.get(name)
        if mat is None:
            mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Roughness"].default_value = rough
        try:
            bsdf.inputs["Metallic"].default_value = metal
        except KeyError:
            pass
        obj.data.materials.append(mat)
    # светящиеся окна — отдельный emissive-материал
    mat = bpy.data.materials.get("BG_СтеклоГор")
    if mat is None:
        mat = bpy.data.materials.new("BG_СтеклоГор")
    mat.use_nodes = True
    nt = mat.node_tree
    out = nt.nodes.get("Material Output")
    em = nt.nodes.get("BG_Emission")
    if em is None:
        em = nt.nodes.new("ShaderNodeEmission")
        em.name = "BG_Emission"
        em.inputs[0].default_value = (1.0, 0.72, 0.35, 1.0)   # тёплый свет
        em.inputs[1].default_value = 4.0
    nt.links.new(em.outputs[0], out.inputs[0])
    obj.data.materials.append(mat)


# --------------------------------------------------------------------------
# 4. ОПЕРАТОР
# --------------------------------------------------------------------------
class OBJECT_OT_building_add(Operator):
    bl_idname = "object.building_add"
    bl_label = "Сгенерировать здание"
    bl_description = "Построить здание по параметрам (seed задаёт вариацию)"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        p = context.scene.building_props
        bm, st = build_building(p)
        mesh = bpy.data.meshes.new("Building")
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(f"Building_seed{p.seed}", mesh)
        context.collection.objects.link(obj)
        ensure_materials(obj, p)
        for o in context.selected_objects:
            o.select_set(False)
        obj.select_set(True)
        context.view_layer.objects.active = obj
        self.report({'INFO'},
                    f"Здание: {st['floors']} эт. ({st['height']:.0f} м), "
                    f"граней {st['faces']}, seed {st['seed']}")
        return {'FINISHED'}


# --------------------------------------------------------------------------
# 5. ПАНЕЛЬ (вкладка «Генераторы» — рядом со Stairs Generator)
# --------------------------------------------------------------------------
class VIEW3D_PT_building(Panel):
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Генераторы"
    bl_label = "Building Generator"
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        lay = self.layout
        p = context.scene.building_props
        lay.prop(p, "floors"); lay.prop(p, "floor_height")
        lay.prop(p, "width"); lay.prop(p, "depth")
        lay.separator()
        col = lay.column(align=True)
        col.label(text="Окна:")
        row = col.row(align=True)
        row.prop(p, "windows_x"); row.prop(p, "windows_y")
        row = col.row(align=True)
        row.prop(p, "window_width"); row.prop(p, "window_height")
        lay.prop(p, "lit_ratio")
        lay.separator()
        lay.prop(p, "balconies")
        if p.balconies:
            lay.prop(p, "balcony_chance")
        lay.prop(p, "parapet")
        lay.prop(p, "auto_material")
        lay.separator()
        lay.prop(p, "seed")
        lay.operator("object.building_add", icon='MOD_BUILD')


classes = (
    BUILDING_PG_props,
    OBJECT_OT_building_add,
    VIEW3D_PT_building,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.building_props = PointerProperty(type=BUILDING_PG_props)


def unregister():
    del bpy.types.Scene.building_props
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)


if __name__ == "__main__":
    register()
