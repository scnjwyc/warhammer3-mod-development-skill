"""Blender background: standardized rigged NPZ + AE skeleton.json -> skinned GLB.
Default basis: AE/XNA -> Blender (+X left, -Y forward, +Z up). --basis accepts a JSON 4x4.
"""
import argparse
import json
import math
from pathlib import Path
import sys
sys.dont_write_bytecode = True
import bpy
from mathutils import Matrix
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
from skin_math import audit


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input', required=True)
    p.add_argument('--skeleton', required=True)
    p.add_argument('--output', required=True)
    p.add_argument('--basis')
    a = p.parse_args(sys.argv[sys.argv.index('--') + 1:])
    output = Path(a.output).resolve()
    if output.exists() or output.suffix.lower() != '.glb':
        raise ValueError('output must be a new .glb file')
    skeleton = json.loads(Path(a.skeleton).read_text(encoding='utf-8'))
    bones = skeleton['bones']
    names = [b['name'] for b in bones]
    if not bones or len(set(names)) != len(names):
        raise ValueError('nonempty unique skeleton bone names required')
    for i in range(len(bones)):
        seen, at = set(), i
        while at >= 0:
            if at >= len(bones) or at in seen:
                raise ValueError('invalid/cyclic skeleton parent chain')
            seen.add(at)
            at = bones[at]['parent']
    basis = json.loads(Path(a.basis).read_text(encoding='utf-8')) if a.basis else [
        [-1, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1]]
    C = Matrix(basis)
    Ci = C.inverted()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig = bpy.data.objects.new(skeleton['skeletonName'], bpy.data.armatures.new(skeleton['skeletonName']))
    bpy.context.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    ebones = []
    for source in bones:
        values = np.array(source['world'], dtype=float).reshape(4, 4)
        if not np.isfinite(values).all():
            raise ValueError('non-finite bind matrix')
        bone = rig.data.edit_bones.new(source['name'])
        bone.matrix = C @ Matrix(values.tolist()).transposed() @ Ci
        bone.length = 0.02
        ebones.append(bone)
    for bone, source in zip(ebones, bones):
        if source['parent'] >= 0:
            bone.parent = ebones[source['parent']]
    bpy.ops.object.mode_set(mode='OBJECT')
    rig.select_set(False)
    report, objects = [], []
    with np.load(a.input, allow_pickle=False) as data:
        meta = json.loads(str(data['meta']))
        if meta['bones'] != names:
            raise ValueError('NPZ bone names/order differ from target skeleton')
        mesh_names = [m['name'] for m in meta['meshes']]
        if not mesh_names or len(set(mesh_names)) != len(mesh_names):
            raise ValueError('nonempty unique mesh names required')
        for spec in meta['meshes']:
            k = spec['name']
            v, tri = data[k + '/v'].astype(float), data[k + '/tri']
            uv, j, w = data[k + '/tri_uv'].astype(float), data[k + '/j'], data[k + '/w'].astype(float)
            stats = audit(v, tri, j, w, len(bones))
            if uv.shape != (len(tri), 3, 2) or not np.isfinite(uv).all():
                raise ValueError(f'{k}: invalid corner UVs')
            dbl = data[k + '/tri_double'].astype(bool) if k + '/tri_double' in data else np.zeros(len(tri), bool)
            if dbl.shape != (len(tri),):
                raise ValueError(f'{k}: invalid double-shell flags')
            if dbl.any():
                used, inv = np.unique(tri[dbl], return_inverse=True)
                tri = np.concatenate([tri, inv.reshape(-1, 3)[:, ::-1] + len(v)])
                uv = np.concatenate([uv, uv[dbl][:, ::-1]])
                v, j, w = np.concatenate([v, v[used]]), np.concatenate([j, j[used]]), np.concatenate([w, w[used]])
            me = bpy.data.meshes.new(k)
            me.from_pydata(v.tolist(), [], tri.tolist())
            me.update()
            layer = me.uv_layers.new(name='UVMap')
            layer.data.foreach_set('uv', uv.reshape(-1).astype(np.float32))
            me.shade_smooth()
            angle = spec.get('smooth_angle', 180)
            if angle < 180:
                me.set_sharp_from_angle(angle=math.radians(angle))
            obj = bpy.data.objects.new(k, me)
            bpy.context.collection.objects.link(obj)
            obj.parent, obj.matrix_world = rig, Matrix.Identity(4)
            for bone in np.unique(j[w > 0]):
                group = obj.vertex_groups.new(name=names[int(bone)])
                vi, ki = np.nonzero((j == bone) & (w > 0))
                acc = np.zeros(len(v))
                np.add.at(acc, vi, w[vi, ki])
                for index in np.flatnonzero(acc):
                    group.add([int(index)], float(acc[index]), 'REPLACE')
            obj.modifiers.new('Armature', 'ARMATURE').object = rig
            objects.append(obj)
            report.append(dict(name=k, input=stats, shell_triangles=int(dbl.sum()), export_vertices_before_seams=len(v)))
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action='DESELECT')
    for obj in [rig] + objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = rig
    output.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=str(output), export_format='GLB', use_selection=True,
                             export_animations=False, export_skins=True, export_def_bones=False,
                             export_all_influences=False, export_apply=False)
    output.with_suffix('.report.json').write_text(json.dumps(dict(blender=bpy.app.version_string,
        skeleton=skeleton['skeletonName'], bones=len(bones), basis=basis, meshes=report), indent=2), encoding='utf-8')
    print('EXPORTED', output)


if __name__ == '__main__':
    main()
