# -*- coding: utf-8 -*-
# ==========================================================================
#  Stairs Generator — генератор лестниц для Blender
#  Учебный аддон №1 (стек: Python + bpy + bmesh)
#  Создаёт параметрическую лестницу: ступени, тетивы, перила, автоматериалы
# ==========================================================================
import bpy
import bmesh
import math
from mathutils import Matrix

from bpy.props import (
    IntProperty,
    FloatProperty,
    BoolProperty,
    PointerProperty,
)
from bpy.types import Operator, Panel, PropertyGroup

bl_info = {
    "name": "Stairs Generator",
    "author": "Ваше Имя (замените при публикации!)",
    "version": (1, 0, 0),
    "blender": (4, 2, 0),
    "location": "3D-вьюпорт > N-панель > вкладка «Генераторы»",
    "description": "Параметрическая генерация лестниц: ступени, тетивы, перила, автоматериалы",
    "category": "Mesh",
}


# --------------------------------------------------------------------------
# 1. ПАРАМЕТРЫ (PropertyGroup) — хранятся в сцене, видны в панели
# --------------------------------------------------------------------------
class STAIRS_PG_props(PropertyGroup):
    step_count: IntProperty(
        name="Ступени",
        description="Количество ступеней",
        default=12, min=1, max=256,
    )
    width: FloatProperty(
        name="Ширина",
        description="Ширина лестницы, м",
        default=1.2, min=0.1, soft_max=10.0, unit='LENGTH',
    )
    step_height: FloatProperty(
        name="Высота ступени",
        description="Подступёнок (высота одной ступени), м",
        default=0.18, min=0.03, soft_max=0.30, unit='LENGTH',
    )
    step_depth: FloatProperty(
        name="Проступь",
        description="Глубина ступени (идёт вдоль лестницы), м",
        default=0.30, min=0.10, soft_max=0.60, unit='LENGTH',
    )
    solid: BoolProperty(
        name="Сплошная",
        description="Заполненный массив под ступенями (иначе — открытая на тетивах)",
        default=True,
    )
    railing: BoolProperty(
        name="Перила",
        description="Стойки и поручни с двух сторон",
        default=True,
    )
    auto_material: BoolProperty(
        name="Автосвет",
        description="Автоматически назначить материалы (бетон + металл)",
        default=True,
    )


# --------------------------------------------------------------------------
# 2. ГЕОМЕТРИЯ — низкоуровневые помощники на bmesh
# --------------------------------------------------------------------------
def add_box(bm, center, size, slope_angle=0.0):
    """Добавить коробку в bmesh.
    center      — (x, y, z) центр коробки;
    size        — (sx, sy, sz) размеры ДО поворота;
    slope_angle — наклон вокруг оси Y (радианы), для тетив и поручней.
    Возвращает список созданных вершин.
    """
    ret = bmesh.ops.create_cube(bm, size=1.0)
    verts = ret["verts"]
    bmesh.ops.scale(bm, verts=verts, vec=size)
    if slope_angle:
        mat_rot = Matrix.Rotation(slope_angle, 4, 'Y')
        bmesh.ops.transform(bm, verts=verts, matrix=mat_rot)
    bmesh.ops.translate(bm, verts=verts, vec=center)
    return verts


def build_stairs(p):
    """Собирает всю лестницу в bmesh. Возвращает (bmesh, кол-во ступеней)."""
    bm = bmesh.new()
    n = p.step_count
    run = n * p.step_depth            # длина лестницы по горизонтали
    rise = n * p.step_height          # высота подъёма

    # --- 2.1 Ступени ------------------------------------------------------
    # material_index 0 = бетон (основной), 1 = металл (перила)
    if p.solid:
        # сплошная: каждая ступень — блок от пола до своей верхней грани
        for i in range(n):
            h = (i + 1) * p.step_height
            add_box(bm,
                    (i * p.step_depth + p.step_depth / 2, 0, h / 2),
                    (p.step_depth, p.width, h))
    else:
        # открытая: только доска ступени
        for i in range(n):
            z = i * p.step_height
            add_box(bm,
                    (i * p.step_depth + p.step_depth / 2, 0,
                     z + p.step_height / 2),
                    (p.step_depth, p.width, p.step_height))

        # --- 2.2 Тетивы (наклонные боковины) ------------------------------
        angle = math.atan2(rise, run)
        length = math.hypot(run, rise)
        for side in (-1, 1):
            y = side * (p.width / 2 + 0.03)
            add_box(bm,
                    (run / 2, y, rise / 2 - p.step_height * 1.2),
                    (length, 0.06, 0.28),
                    slope_angle=-angle)

    # --- 2.3 Перила: стойки + поручень ------------------------------------
    if p.railing:
        rail_h = 0.9                  # высота перил от ступени
        t = 0.04                      # толщина стойки
        for side in (-1, 1):
            y = side * (p.width / 2 - t / 2 - 0.01)
            # стойки на каждой ступени
            for i in range(n):
                z = i * p.step_height
                add_box(bm,
                        (i * p.step_depth + p.step_depth / 2, y,
                         z + rail_h / 2),
                        (t, t, rail_h))
            # поручень — наклонная балка от первой до последней стойки
            x0, z0 = p.step_depth / 2, rail_h
            x1, z1 = (n - 1) * p.step_depth + p.step_depth / 2, \
                     (n - 1) * p.step_height + rail_h
            angle = math.atan2(z1 - z0, x1 - x0)
            length = math.hypot(x1 - x0, z1 - z0) + 0.10
            add_box(bm,
                    ((x0 + x1) / 2, y, (z0 + z1) / 2 + t / 2),
                    (length, 0.07, 0.05),
                    slope_angle=-angle)

    # назначаем материал-индексы граням: всё, что выше ступеней — металл?
    # проще: перила тонкие (толщина <= 0.08) => металл
    for f in bm.faces:
        f.material_index = 1 if (f.calc_area() <= 0.08 * p.step_depth + 1e-6
                                 and p.railing) else 0
    bm.normal_update()
    return bm, n


def ensure_materials(obj, enabled):
    """Создаёт 2 слота материалов: SG_Бетон и SG_Металл."""
    if not enabled:
        return
    mats = []
    for name, color, rough, metallic in (
        ("SG_Бетон", (0.55, 0.55, 0.53, 1.0), 0.85, 0.0),
        ("SG_Металл", (0.22, 0.23, 0.25, 1.0), 0.35, 0.9),
    ):
        mat = bpy.data.materials.get(name)
        if mat is None:
            mat = bpy.data.materials.new(name)
            mat.use_nodes = True
            bsdf = mat.node_tree.nodes.get("Principled BSDF")
            bsdf.inputs["Base Color"].default_value = color
            bsdf.inputs["Roughness"].default_value = rough
            try:  # в старых версиях узел называется Metallic
                bsdf.inputs["Metallic"].default_value = metallic
            except KeyError:
                pass
        mats.append(mat)
        obj.data.materials.append(mat)


# --------------------------------------------------------------------------
# 3. ОПЕРАТОР — то, что вызывается кнопкой
# --------------------------------------------------------------------------
class OBJECT_OT_stairs_add(Operator):
    bl_idname = "object.stairs_add"
    bl_label = "Сгенерировать лестницу"
    bl_description = "Создать лестницу по параметрам из панели"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        p = context.scene.stairs_props

        # строим геометрию
        bm, n = build_stairs(p)
        mesh = bpy.data.meshes.new("Stairs")
        bm.to_mesh(mesh)
        bm.free()

        # создаём объект и кладём в активную коллекцию
        obj = bpy.data.objects.new("Stairs", mesh)
        context.collection.objects.link(obj)

        # материалы
        ensure_materials(obj, p.auto_material)

        # выделяем и делаем активным
        for o in context.selected_objects:
            o.select_set(False)
        obj.select_set(True)
        context.view_layer.objects.active = obj

        self.report({'INFO'}, f"Лестница создана: {n} ступеней")
        return {'FINISHED'}


# --------------------------------------------------------------------------
# 4. ПАНЕЛЬ в N-баре  (View3D > N > «Генераторы»)
# --------------------------------------------------------------------------
class VIEW3D_PT_stairs(Panel):
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Генераторы"
    bl_label = "Stairs Generator"
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        p = context.scene.stairs_props

        layout.prop(p, "step_count")
        layout.prop(p, "width")
        layout.prop(p, "step_height")
        layout.prop(p, "step_depth")
        layout.separator()
        layout.prop(p, "solid")
        layout.prop(p, "railing")
        layout.prop(p, "auto_material")
        layout.separator()
        layout.operator("object.stairs_add", icon='MOD_BUILD')


# --------------------------------------------------------------------------
# 5. РЕГИСТРАЦИЯ
# --------------------------------------------------------------------------
classes = (
    STAIRS_PG_props,
    OBJECT_OT_stairs_add,
    VIEW3D_PT_stairs,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.stairs_props = PointerProperty(type=STAIRS_PG_props)


def unregister():
    del bpy.types.Scene.stairs_props
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)


if __name__ == "__main__":
    register()
