import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';

export class AstExplorer3D {
  constructor(container, onHover) {
    this.container = container;
    this.onHover = onHover;
    this.mode = 'ast';
    this.pickables = [];
    this.corpusSample = [];
    this.lastAst = null;
    this.raycaster = new THREE.Raycaster();
    this.pointer = new THREE.Vector2();

    try {
      this.renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    } catch (e) {
      container.innerHTML = '<div style="display:grid;place-items:center;height:100%;color:var(--text-muted)">WebGL unavailable.</div>';
      return;
    }

    const w = container.clientWidth || 400;
    const h = container.clientHeight || 430;
    this.scene = new THREE.Scene();
    this.camera = new THREE.PerspectiveCamera(45, w / h, 0.1, 200);
    this.camera.position.set(4.5, 3.2, 5.2);
    this.renderer.setSize(w, h);
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    container.prepend(this.renderer.domElement);

    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.controls.enableDamping = true;
    this.scene.add(new THREE.AmbientLight(0xffffff, 0.85));

    this.group = new THREE.Group();
    this.scene.add(this.group);

    window.addEventListener('resize', () => {
      const nw = this.container.clientWidth || 400;
      const nh = this.container.clientHeight || 430;
      this.camera.aspect = nw / nh;
      this.camera.updateProjectionMatrix();
      this.renderer.setSize(nw, nh);
    });

    this.renderer.domElement.addEventListener('pointermove', (e) => {
      const rect = this.renderer.domElement.getBoundingClientRect();
      this.pointer.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
      this.pointer.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
      this.raycaster.setFromCamera(this.pointer, this.camera);
      const hits = this.raycaster.intersectObjects(this.pickables, false);
      if (hits.length > 0) this.onHover(hits[0].object.userData.label);
    });

    this.animate();
  }

  clear() {
    while (this.group.children.length > 0) {
      const o = this.group.children.pop();
      o.geometry?.dispose();
      o.material?.dispose();
    }
    this.pickables = [];
  }

  setMode(mode) {
    this.mode = mode;
    if (mode === 'ast' && this.lastAst) this.renderAst(this.lastAst);
    if (mode === 'corpus') this.renderCorpus(this.corpusSample);
  }

  setCorpus(sample) {
    this.corpusSample = sample || [];
    if (this.mode === 'corpus') this.renderCorpus(this.corpusSample);
  }

  renderAst(astData) {
    this.lastAst = astData;
    if (!this.renderer || this.mode !== 'ast') return;
    this.clear();

    const nodes = astData?.ast_nodes || [];
    const edges = astData?.ast_edges || [];
    if (!nodes.length) return;

    const byDepth = new Map();
    nodes.forEach((n) => {
      if (!byDepth.has(n.depth)) byDepth.set(n.depth, []);
      byDepth.get(n.depth).push(n);
    });

    const positions = new Map();
    byDepth.forEach((arr, depth) => {
      arr.forEach((n, idx) => {
        const angle = (idx / Math.max(arr.length, 1)) * Math.PI * 2;
        const radius = depth === 0 ? 0 : 0.65 + depth * 0.35;
        const x = Math.cos(angle) * radius;
        const z = Math.sin(angle) * radius;
        const y = 2.2 - depth * 0.55;
        const vec = new THREE.Vector3(x, y, z);
        positions.set(n.id, vec);

        const isDef = n.type === 'FunctionDef' || n.type === 'ClassDef';
        const color = isDef ? 0x34d399 : n.type === 'Call' ? 0xf59e0b : 0x22d3ee;
        const mesh = new THREE.Mesh(
          new THREE.SphereGeometry(isDef ? 0.13 : 0.085, 12, 12),
          new THREE.MeshStandardMaterial({ color, roughness: 0.35 })
        );
        mesh.position.copy(vec);
        mesh.userData = { label: `${n.label} (depth ${n.depth})` };
        this.group.add(mesh);
        this.pickables.push(mesh);
      });
    });

    edges.forEach(([u, v]) => {
      const pu = positions.get(u);
      const pv = positions.get(v);
      if (!pu || !pv) return;
      const lineGeo = new THREE.BufferGeometry().setFromPoints([pu, pv]);
      this.group.add(new THREE.Line(lineGeo, new THREE.LineBasicMaterial({ color: 0x334155 })));
    });
  }

  renderCorpus(sample) {
    if (!this.renderer || this.mode !== 'corpus') return;
    this.clear();
    const pos = [];
    const col = [];
    const c = new THREE.Color();
    (sample || []).forEach((item) => {
      pos.push(item.xyz[0], item.xyz[1], item.xyz[2]);
      c.setHex(item.syntax_valid ? (item.complexity > 5 ? 0xf59e0b : 0x22d3ee) : 0xf43f5e);
      col.push(c.r, c.g, c.b);
    });
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    geo.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
    this.group.add(new THREE.Points(geo, new THREE.PointsMaterial({ size: 0.07, vertexColors: true })));
  }

  animate() {
    if (!this.renderer) return;
    requestAnimationFrame(() => this.animate());
    this.controls.update();
    this.renderer.render(this.scene, this.camera);
  }
}
