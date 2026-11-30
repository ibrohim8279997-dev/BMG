import * as THREE from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';

/** BoxGeometry whose UVs are in metres (BoxGeometry face order: +x, -x, +y, -y, +z, -z). */
export function boxGeo(w: number, h: number, d: number) {
  const g = new THREE.BoxGeometry(w, h, d), uv = g.attributes.uv as THREE.BufferAttribute;
  const dims = [[d, h], [d, h], [w, d], [w, d], [w, h], [w, h]];
  for (let f = 0; f < 6; f++) for (let i = 0; i < 4; i++) { const k = f * 4 + i; uv.setXY(k, uv.getX(k) * dims[f][0], uv.getY(k) * dims[f][1]); }
  return g;
}
export function bx(g: THREE.Group, m: THREE.Material, w: number, h: number, d: number, x: number, y: number, z: number) {
  const o = new THREE.Mesh(boxGeo(w, h, d), m); o.position.set(x, y, z); g.add(o); return o;
}

/** Merges a group's plain meshes per material: one draw call per material instead of one per box. Instanced meshes,
 *  cached GLB geometry (userData.shared), multi-material meshes, plan labels (noShadow) and model slots stay as they are.
 *  Picking and painting work per part group, so nothing is lost; a 16-storey complex drops from thousands of draws to hundreds. */
export function mergeGroup(g: THREE.Object3D) {
  g.updateMatrixWorld(true);
  const inv = g.matrixWorld.clone().invert(), by = new Map<string, { m: THREE.Material; list: THREE.BufferGeometry[] }>(), done: THREE.Mesh[] = [];
  g.traverse((o) => {
    const m = o as THREE.Mesh;
    if (!m.isMesh || (m as THREE.InstancedMesh).isInstancedMesh || m.userData.shared || m.geometry.userData.shared || m.userData.noShadow || Array.isArray(m.material)) return;
    for (let p = m.parent; p && p !== g; p = p.parent) if (p.userData.slot || p.userData.shared) return;
    const geo = (m.geometry.index ? m.geometry.toNonIndexed() : m.geometry.clone()).applyMatrix4(new THREE.Matrix4().multiplyMatrices(inv, m.matrixWorld));
    for (const k of Object.keys(geo.attributes)) if (!['position', 'normal', 'uv'].includes(k)) geo.deleteAttribute(k);
    if (!geo.attributes.normal) geo.computeVertexNormals();
    const key = `${m.material.uuid}|${Object.keys(geo.attributes).sort().join(',')}`;
    const e = by.get(key) ?? { m: m.material, list: [] }; e.list.push(geo); by.set(key, e); done.push(m);
  });
  for (const m of done) { m.removeFromParent(); m.geometry.dispose(); }
  by.forEach(({ m, list }) => {
    const merged = list.length === 1 ? list[0] : mergeGeometries(list);
    if (list.length > 1) list.forEach((x) => x.dispose());
    if (merged) g.add(new THREE.Mesh(merged, m));
  });
}
