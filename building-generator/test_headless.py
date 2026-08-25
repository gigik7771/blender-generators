# -*- coding: utf-8 -*-
#  test_headless.py — headless-тест Building Generator:
#  строит улицу из 3 зданий (разные seed), экспорт OBJ, рендер.
import os
import sys
import math

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import building_generator  # noqa: E402

RENDERS = os.path.join(HERE, "renders")
os.makedirs(RENDERS, exist_ok=True)


def build_street():
    sc = bpy.context.scene
    variants = [
        # (seed, floors, offset_x, offset_z-поворот не нужен — фронт у всех +Y)
        (23, 12, -27.0),
        (7, 9, 0.0),
        (91, 6, 27.0),
    ]
    objects = []
    for seed, floors, x in variants:
        p = sc.building_props
        p.seed = seed
        p.floors = floors
        p.width = 18.0 if x != 27.0 else 15.0
        p.balcony_chance = 0.6 if x == 0 else 0.25
        bpy.ops.object.building_add()
        obj = bpy.context.active_object
        obj.location.x = x
        objects.append(obj)
        print(f"  построено: {obj.name} — граней: {len(obj.data.polygons)}")
    return objects


def setup_scene():
    sc = bpy.context.scene
    # асфальт
    bpy.ops.mesh.primitive_plane_add(size=300)
    floor = bpy.context.active_object
    floor.name = "Asphalt"
    mat = bpy.data.materials.new("BG_Асфальт")
    mat.use_nodes = True
    b = mat.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.13, 0.13, 0.15, 1.0)
    b.inputs["Roughness"].default_value = 0.95
    floor.data.materials.append(mat)
    # закатное солнце
    sun_data = bpy.data.lights.new("Sun", type='SUN')
    sun_data.energy = 2.6
    sun_data.angle = math.radians(8)
    sun = bpy.data.objects.new("Sun", sun_data)
    sun.rotation_euler = (math.radians(52), 0, math.radians(140))
    sc.collection.objects.link(sun)
    # сумеречное небо
    world = bpy.data.worlds.new("BG_World")
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.30, 0.42, 0.62, 1.0)
    bg.inputs[1].default_value = 1.0
    sc.world = world


def render_street():
    sc = bpy.context.scene
    cam_data = bpy.data.cameras.new("Camera")
    cam_data.lens = 32
    cam = bpy.data.objects.new("Camera", cam_data)
    sc.collection.objects.link(cam)
    cam.location = Vector((14, 36, 5.5))
    target = Vector((-4, 6, 12))
    direction = target - cam.location
    cam.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
    sc.camera = cam

    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = 48
    sc.cycles.use_denoising = True
    sc.render.resolution_x = 960
    sc.render.resolution_y = 640
    sc.render.filepath = os.path.join(RENDERS, "street_preview.png")
    bpy.ops.render.render(write_still=True)


def main():
    print("=" * 60)
    print("ТЕСТ 1: регистрация")
    building_generator.register()
    print("  OK")

    print("ТЕСТ 2: улица из 3 зданий (разные seed)")
    objs = build_street()
    total = sum(len(o.data.polygons) for o in objs)
    print(f"  OK — всего граней на улице: {total}")
    assert all(o.data.polygons for o in objs)

    print("ТЕСТ 3: экспорт OBJ главного здания")
    main_b = objs[1]
    bpy.ops.object.select_all(action='DESELECT')
    main_b.select_set(True)
    bpy.context.view_layer.objects.active = main_b
    bpy.ops.wm.obj_export(filepath=os.path.join(HERE, "building_export.obj"))
    print("  OK")

    print("ТЕСТ 4: сцена + рендер")
    setup_scene()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "street_scene.blend"))
    render_street()
    print("  OK — renders/street_preview.png")
    print("=" * 60)
    print("ВСЕ ТЕСТЫ ПРОЙДЕНЫ ✔")


if __name__ == "__main__":
    main()
