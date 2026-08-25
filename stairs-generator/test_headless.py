# -*- coding: utf-8 -*-
# ==========================================================================
#  test_headless.py — автоматический тест аддона без GUI (blender --background
#  или через pip-пакет bpy). Проверяет: регистрацию, генерацию, экспорт, рендер.
#  Запуск:  python test_headless.py
# ==========================================================================
import os
import sys
import math

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import stairs_generator  # noqa: E402

RENDERS = os.path.join(HERE, "renders")
os.makedirs(RENDERS, exist_ok=True)


def setup_scene(props):
    """Ставим параметры лестницы и строим сцену для рендера."""
    props.step_count = 14
    props.width = 1.2
    props.step_height = 0.18
    props.step_depth = 0.30
    props.solid = True
    props.railing = True
    props.auto_material = True

    # --- пол -----------------------------------------------------------
    bpy.ops.mesh.primitive_plane_add(size=40, location=(3, 0, -0.001))
    floor = bpy.context.active_object
    floor.name = "Floor"
    mat = bpy.data.materials.new("SG_Пол")
    mat.use_nodes = True
    b = mat.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.42, 0.40, 0.38, 1.0)
    b.inputs["Roughness"].default_value = 0.9
    floor.data.materials.append(mat)

    # --- свет: солнце ----------------------------------------------------
    sun_data = bpy.data.lights.new("Sun", type='SUN')
    sun_data.energy = 3.0
    sun_data.angle = math.radians(12)
    sun = bpy.data.objects.new("Sun", sun_data)
    sun.rotation_euler = (math.radians(55), math.radians(8), math.radians(35))
    bpy.context.collection.objects.link(sun)

    # мир — светло-серый фон
    world = bpy.data.worlds.new("SG_World")
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.65, 0.7, 0.75, 1.0)
    bg.inputs[1].default_value = 1.0
    bpy.context.scene.world = world


def place_camera():
    """Камера смотрит на середину лестницы."""
    sc = bpy.context.scene
    cam_data = bpy.data.cameras.new("Camera")
    cam = bpy.data.objects.new("Camera", cam_data)
    sc.collection.objects.link(cam)

    run = 14 * 0.30
    rise = 14 * 0.18
    target = Vector((run * 0.55, 0, rise * 0.45))
    cam.location = Vector((run * 0.35, -6.0, rise + 1.6))
    direction = target - cam.location
    cam.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()

    sc.camera = cam
    return cam


def render_preview():
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = 48
    sc.cycles.use_denoising = True
    sc.render.resolution_x = 960
    sc.render.resolution_y = 640
    sc.render.filepath = os.path.join(RENDERS, "stairs_preview.png")
    bpy.ops.render.render(write_still=True)


def main():
    print("=" * 60)
    print("ТЕСТ 1: регистрация аддона")
    stairs_generator.register()
    print("  OK — классы зарегистрированы")

    print("ТЕСТ 2: параметры на сцене + генерация оператором")
    setup_scene(bpy.context.scene.stairs_props)
    bpy.ops.object.stairs_add()
    obj = bpy.context.active_object
    assert obj.name.startswith("Stairs"), "объект не создан!"
    print(f"  OK — объект '{obj.name}', вершин: {len(obj.data.vertices)}, "
          f"граней: {len(obj.data.polygons)}, "
          f"слотов материалов: {len(obj.data.materials)}")

    print("ТЕСТ 3: вторая генерация (открытая, без перил) — в отдельную коллекцию")
    coll = bpy.data.collections.new("Variant_Open")
    bpy.context.scene.collection.children.link(coll)
    bpy.context.view_layer.active_layer_collection = (
        bpy.context.view_layer.layer_collection.children[-1])
    p = bpy.context.scene.stairs_props
    p.solid, p.railing = False, False
    bpy.ops.object.stairs_add()
    open_stairs = bpy.context.active_object
    open_stairs.location = (0, 4.0, 0)
    print(f"  OK — '{open_stairs.name}' (открытая), "
          f"граней: {len(open_stairs.data.polygons)}")
    p.solid, p.railing = True, True

    print("ТЕСТ 4: экспорт OBJ")
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    try:
        bpy.ops.wm.obj_export(filepath=os.path.join(HERE, "stairs_export.obj"))
    except AttributeError:                      # старый экспортёр (Blender < 4.0)
        bpy.ops.export_scene.obj(filepath=os.path.join(HERE, "stairs_export.obj"))
    size = os.path.getsize(os.path.join(HERE, "stairs_export.obj"))
    print(f"  OK — stairs_export.obj, {size / 1024:.0f} КБ")

    print("ТЕСТ 5: сохранение .blend и рендер превью")
    place_camera()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "stairs_scene.blend"))
    render_preview()
    print(f"  OK — renders/stairs_preview.png")

    print("=" * 60)
    print("ВСЕ ТЕСТЫ ПРОЙДЕНЫ ✔")


if __name__ == "__main__":
    main()
