"""Blender -b --factory-startup --python dump_mesh.py -- --input source.fbx --output source.npz.
Read-only geometry dump, object world space, corner UVs. Does not apply modifiers/pose.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import bpy
import numpy as np


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input', required=True)
    p.add_argument('--output', required=True)
    a = p.parse_args(sys.argv[sys.argv.index('--') + 1:])
    source, output = Path(a.input).resolve(), Path(a.output).resolve()
    if output.exists() or output.suffix.lower() != '.npz':
        raise ValueError('output must be a new .npz file')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if source.suffix.lower() == '.fbx':
        bpy.ops.import_scene.fbx(filepath=str(source))
    elif source.suffix.lower() in ('.glb', '.gltf'):
        bpy.ops.import_scene.gltf(filepath=str(source))
    else:
        raise ValueError('FBX or glTF/GLB input required')
    arrays, meshes = {}, []
    # glTF import creates an Icosphere in a hidden collection for bone custom
    # shapes. Detect it by actual pose-bone references, never by a name guess.
    helpers = {b.custom_shape for arm in bpy.context.scene.objects if arm.type == 'ARMATURE'
               for b in arm.pose.bones if b.custom_shape is not None}
    for obj in sorted((o for o in bpy.context.scene.objects if o.type == 'MESH' and o not in helpers), key=lambda o: o.name):
        me, key = obj.data, obj.name
        me.calc_loop_triangles()
        if not me.uv_layers.active:
            raise ValueError(f'{key}: no active UV layer')
        co = np.array([v.co[:] for v in me.vertices], dtype=np.float64).reshape(-1, 3)
        matrix = np.array(obj.matrix_world)
        tri = np.array([t.vertices[:] for t in me.loop_triangles], dtype=np.int32).reshape(-1, 3)
        loops = np.array([t.loops[:] for t in me.loop_triangles], dtype=np.int32).reshape(-1, 3)
        uv = np.array([v.uv[:] for v in me.uv_layers.active.data], dtype=np.float32).reshape(-1, 2)
        arrays[key + '/v'] = (co @ matrix[:3, :3].T + matrix[:3, 3]).astype(np.float32)
        arrays[key + '/tri'], arrays[key + '/tri_uv'] = tri, uv[loops]
        arrays[key + '/material_index'] = np.array([t.material_index for t in me.loop_triangles], dtype=np.int32)
        materials = []
        for mat in me.materials:
            textures = []
            if mat and mat.node_tree:
                for node in mat.node_tree.nodes:
                    if node.type == 'TEX_IMAGE' and node.image:
                        image = node.image
                        textures.append(dict(node=node.name, image=image.name, path=bpy.path.abspath(image.filepath),
                                             packed=bool(image.packed_file), color_space=image.colorspace_settings.name))
            materials.append(dict(name=mat.name if mat else None, textures=textures))
        meshes.append(dict(name=key, vertices=len(co), triangles=len(tri), matrix_world=matrix.tolist(),
                           materials=materials, modifiers=[m.type for m in obj.modifiers]))
    if not meshes:
        raise ValueError('source contains no meshes')
    meta = dict(source=str(source), source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                blender=bpy.app.version_string, coordinates='imported object world, inspect orientation',
                excluded_bone_helpers=sorted(o.name for o in helpers), meshes=meshes)
    arrays['meta'] = np.array(json.dumps(meta, ensure_ascii=False))
    output.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(output, **arrays)
    print('DUMPED', len(meshes), 'meshes ->', output)


if __name__ == '__main__':
    main()
