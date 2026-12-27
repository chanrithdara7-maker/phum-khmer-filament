/*
 * ភូមិខ្មែរ (Phum Khmer) — Real-Time PBR 3D Traditional Cambodian Village
 * Powered by Google Filament v1.82.0 WebGL2 / WebAssembly
 */

const ASSETS = {
  glb: 'assets/phum_khmer.glb',
  dayIbl: 'assets/env/day_ibl.ktx',
  daySky: 'assets/env/day_skybox.ktx',
  sunsetIbl: 'assets/env/sunset_ibl.ktx',
  sunsetSky: 'assets/env/sunset_skybox.ktx',
  metadata: 'assets/village_metadata.json',
};

const MOODS = {
  day: {
    label: 'Morning',
    iblKey: 'day',
    iblIntensity: 28000,
    sunColor: [1.0, 0.96, 0.89],
    sunIntensity: 112000,
    sunElev: 0.72,
    sunAzimuth: 138,
    exposure: -0.05,
    fogColor: [0.76, 0.84, 0.88],
    fogDensity: 0.004,
    fogStart: 34.0,
    lanternIntensity: 0,
  },
  sunset: {
    label: 'Golden Sunset',
    iblKey: 'sunset',
    iblIntensity: 36000,
    sunColor: [1.0, 0.78, 0.50],
    sunIntensity: 108000,
    sunElev: 0.36,
    sunAzimuth: 235,
    exposure: 0.38,
    fogColor: [0.78, 0.52, 0.32],
    fogDensity: 0.004,
    fogStart: 34.0,
    lanternIntensity: 2400,
  },
  night: {
    label: 'Lantern Night',
    iblKey: 'night',
    iblIntensity: 7500,
    sunColor: [0.52, 0.66, 0.96],
    sunIntensity: 12000,
    sunElev: 0.56,
    sunAzimuth: 60,
    exposure: 0.95,
    fogColor: [0.03, 0.05, 0.11],
    fogDensity: 0.006,
    fogStart: 28.0,
    lanternIntensity: 14500,
  },
};

const loadingScreen = document.getElementById('loading-screen');
const loadingText = document.getElementById('loading-text');
const loadingBar = document.getElementById('loading-bar');
const canvas = document.getElementById('filament-canvas');
const fpsReadout = document.getElementById('fps-readout');

let hasFatalError = false;
window.__sniffGl = false;
window.__glFirstErr = '';

function setProgress(pct, msg) {
  if (hasFatalError) return;
  loadingBar.style.width = `${pct}%`;
  if (msg) loadingText.textContent = msg;
}

function reportError(msg) {
  hasFatalError = true;
  loadingBar.style.width = '100%';
  loadingText.textContent = msg;
}

// Wrap canvas.getContext once so we can capture the exact GL call name if an error occurs on frame 2
(function installGlSniffer() {
  const origGetContext = canvas.getContext.bind(canvas);
  canvas.getContext = function (type, attrs) {
    const gl = origGetContext(type, attrs);
    if (!gl || gl.__phumWrapped) return gl;
    gl.__phumWrapped = true;
    const rawGetError = gl.getError.bind(gl);
    const wrapNames = [
      'drawElements', 'drawArrays', 'drawElementsInstanced', 'bindBufferBase',
      'bindBufferRange', 'bindTexture', 'bindSampler', 'useProgram',
      'framebufferTexture2D', 'blitFramebuffer', 'texImage2D', 'texSubImage2D',
      'compressedTexImage2D', 'compressedTexSubImage2D', 'uniform1i', 'uniformBlockBinding',
    ];
    for (const name of wrapNames) {
      if (typeof gl[name] === 'function') {
        const orig = gl[name].bind(gl);
        gl[name] = function (...args) {
          const ret = orig(...args);
          if (window.__sniffGl && !window.__glFirstErr) {
            const err = rawGetError();
            if (err !== 0) {
              window.__glFirstErr = `${name}:${err}`;
            }
          }
          return ret;
        };
      }
    }
    gl.__rawGetError = rawGetError;
    return gl;
  };
})();

class PhumKhmerApp {
  constructor(metadata) {
    this.meta = metadata;
    this.mood = 'sunset';
    this.toneMapName = 'ACES';
    this.exposure = MOODS.sunset.exposure;
    this.sunAzimuth = MOODS.sunset.sunAzimuth;
    this.ssaoEnabled = false;
    this.bloomEnabled = false;
    this.fogEnabled = false;
    this.entitiesAdded = 0;
    this.reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    const home = metadata.viewpoints[0];
    this.cam = {
      target: [...home.target],
      yaw: home.yaw,
      pitch: home.pitch,
      distance: home.distance,
    };
    this.camAnim = null;

    this.dragging = false;
    this.panning = false;
    this.pointerDownPos = { x: 0, y: 0 };
    this.lastPointer = { x: 0, y: 0 };
    this.keys = new Set();
    this.activeTouches = new Map();
    this.lastPinchDist = null;

    this.frameCount = 0;
    this.lastFpsTime = performance.now();
    this.startTime = performance.now();
    this.readyToHideLoading = false;
    this.framesRendered = 0;
    this.sampanEntity = null;
    this.waterEntity = null;

    this.initFilamentEngine();
    this.buildUI();
    this.bindEvents();
    this.resize();
    this.render = this.render.bind(this);
    requestAnimationFrame(this.render);
  }

  initFilamentEngine() {
    const engine = this.engine = Filament.Engine.create(canvas, {
      antialias: false,
      depth: true,
      alpha: false,
    });
    this.scene = engine.createScene();
    this.swapChain = engine.createSwapChain();
    this.renderer = engine.createRenderer();
    this.view = engine.createView();

    const camEnt = Filament.EntityManager.get().create();
    this.camera = engine.createCamera(camEnt);
    this.view.setCamera(this.camera);
    this.view.setScene(this.scene);

    // KTX1 Image-Based Lighting & Skyboxes baked with cmgen (share day IBL for night)
    const dayIbl = engine.createIblFromKtx1(ASSETS.dayIbl);
    const daySky = engine.createSkyFromKtx1(ASSETS.daySky);
    const sunsetIbl = engine.createIblFromKtx1(ASSETS.sunsetIbl);
    const sunsetSky = engine.createSkyFromKtx1(ASSETS.sunsetSky);
    const nightSky = Filament.Skybox.Builder().color([0.022, 0.038, 0.082, 1.0]).build(engine);
    this.envs = {
      day: { ibl: dayIbl, sky: daySky },
      sunset: { ibl: sunsetIbl, sky: sunsetSky },
      night: { ibl: dayIbl, sky: nightSky },
    };

    // Primary directional sun / moon light with crisp shadows
    this.sunEntity = Filament.EntityManager.get().create();
    Filament.LightManager.Builder(Filament.LightManager$Type.SUN)
      .color(MOODS.sunset.sunColor)
      .intensity(MOODS.sunset.sunIntensity)
      .direction(this.sunDirectionFromAngles(MOODS.sunset.sunAzimuth, MOODS.sunset.sunElev))
      .castShadows(true)
      .sunAngularRadius(1.9)
      .sunHaloSize(10.0)
      .sunHaloFalloff(80.0)
      .build(engine, this.sunEntity);
    this.scene.addEntity(this.sunEntity);

    // Six warm physical Khmer village lantern point lights (ចង្កៀង)
    this.lanternEntities = [];
    for (const lp of (this.meta.lanternLights || [])) {
      const ent = Filament.EntityManager.get().create();
      Filament.LightManager.Builder(Filament.LightManager$Type.POINT)
        .color([1.0, 0.68, 0.28])
        .intensity(MOODS.sunset.lanternIntensity)
        .position(lp.position)
        .falloff(12.0)
        .castShadows(false)
        .build(engine, ent);
      this.scene.addEntity(ent);
      this.lanternEntities.push({ entity: ent, label: lp.label, basePos: lp.position });
    }

    // Load self-contained phum_khmer.glb (includes embedded PBR textures + Pond_Water mesh)
    setProgress(58, 'កំពុងផ្ទុកភូមិខ្មែរ 3D…');
    this.loader = engine.createAssetLoader();
    this.asset = this.loader.createAsset(ASSETS.glb);
    this.assetLoaded = false;
    this.asset.loadResources(() => {
      this.assetLoaded = true;
      setProgress(92, 'រៀបចំពន្លឺ និងស្រះឈូក…');
      const sampanFound = this.asset.getEntitiesByPrefix('Sampan_Boat');
      if (sampanFound && sampanFound.length > 0) {
        this.sampanEntity = sampanFound[0];
      }
      const waterFound = this.asset.getEntitiesByPrefix('Pond_Water');
      if (waterFound && waterFound.length > 0) {
        this.waterEntity = waterFound[0];
      }
      this.readyToHideLoading = true;
    }, () => {});

    // Lightweight, clean WebGL2 defaults (MSAA/SSAO/Bloom/Fog toggleable in Tuning popover)
    this.view.setAntiAliasing(Filament.View$AntiAliasing.FXAA);
    this.view.setMultiSampleAntiAliasingOptions({ enabled: false, sampleCount: 1 });
    this.applyPostProcessing();
    this.applyMood('sunset');
  }

  sunDirectionFromAngles(azDeg, elevRad) {
    const az = (azDeg * Math.PI) / 180;
    const ce = Math.cos(elevRad);
    return [-Math.sin(az) * ce, -Math.sin(elevRad), -Math.cos(az) * ce];
  }

  applyMood(moodKey) {
    const cfg = MOODS[moodKey];
    if (!cfg) return;
    this.mood = moodKey;
    this.sunAzimuth = cfg.sunAzimuth;
    this.exposure = cfg.exposure;

    const azCtrl = document.getElementById('ctrl-sun-az');
    const expCtrl = document.getElementById('ctrl-exposure');
    if (azCtrl) {
      azCtrl.value = String(cfg.sunAzimuth);
      document.getElementById('val-sun-az').textContent = `${Math.round(cfg.sunAzimuth)}°`;
    }
    if (expCtrl) {
      expCtrl.value = String(cfg.exposure);
      document.getElementById('val-exposure').textContent = `${cfg.exposure >= 0 ? '+' : ''}${cfg.exposure.toFixed(2)}`;
    }

    const env = this.envs[cfg.iblKey];
    env.ibl.setIntensity(cfg.iblIntensity);
    const rotMat = mat3.create();
    mat3.fromRotation(rotMat, (cfg.sunAzimuth * Math.PI) / 180, [0, 1, 0]);
    env.ibl.setRotation(rotMat);
    this.scene.setIndirectLight(env.ibl);
    this.scene.setSkybox(env.sky);

    const lm = this.engine.getLightManager();
    const sInst = lm.getInstance(this.sunEntity);
    lm.setColor(sInst, cfg.sunColor);
    lm.setIntensity(sInst, cfg.sunIntensity);
    lm.setDirection(sInst, this.sunDirectionFromAngles(this.sunAzimuth, cfg.sunElev));
    sInst.delete();

    this.applyPostProcessing();
  }

  applyPostProcessing() {
    const cfg = MOODS[this.mood];
    const tm = this.toneMapName === 'FILMIC'
      ? Filament.ColorGrading$ToneMapping.FILMIC
      : Filament.ColorGrading$ToneMapping.ACES;
    const cg = Filament.ColorGrading.Builder()
      .toneMapping(tm)
      .exposure(this.exposure)
      .contrast(1.06)
      .vibrance(1.08)
      .build(this.engine);
    if (this.colorGrading && this.engine.destroyColorGrading) {
      this.engine.destroyColorGrading(this.colorGrading);
    }
    this.colorGrading = cg;
    this.view.setColorGrading(cg);

    this.view.setAmbientOcclusionOptions({
      enabled: this.ssaoEnabled,
      radius: 0.65,
      intensity: 1.15,
      quality: Filament.View$QualityLevel.LOW,
    });
    this.view.setBloomOptions({
      enabled: this.bloomEnabled,
      strength: this.mood === 'night' ? 0.22 : 0.13,
      quality: Filament.View$QualityLevel.LOW,
    });
    this.view.setFogOptions({
      enabled: this.fogEnabled,
      distance: cfg.fogStart,
      cutOffDistance: 95.0,
      maximumOpacity: 0.35,
      density: cfg.fogDensity,
      color: cfg.fogColor,
      inScatteringStart: 18.0,
      inScatteringSize: 22.0,
      fogColorFromIbl: this.mood !== 'night',
    });
  }

  flyToViewpoint(vpId) {
    const vp = this.meta.viewpoints.find((v) => v.id === vpId);
    if (!vp) return;
    document.querySelectorAll('.vp-tab').forEach((btn) => {
      btn.setAttribute('aria-selected', btn.dataset.vp === vpId ? 'true' : 'false');
    });
    if (this.reducedMotion) {
      this.cam.target = [...vp.target];
      this.cam.yaw = vp.yaw;
      this.cam.pitch = vp.pitch;
      this.cam.distance = vp.distance;
      this.camAnim = null;
      return;
    }
    this.camAnim = {
      start: performance.now(),
      duration: 820,
      from: {
        target: [...this.cam.target],
        yaw: this.cam.yaw,
        pitch: this.cam.pitch,
        distance: this.cam.distance,
      },
      to: {
        target: [...vp.target],
        yaw: vp.yaw,
        pitch: vp.pitch,
        distance: vp.distance,
      },
    };
  }

  showLandmark(name) {
    const info = this.meta.landmarks[name];
    if (!info) return;
    this.selectedLandmark = info;
    document.getElementById('landmark-title-km').textContent = info.titleKm;
    document.getElementById('landmark-title-en').textContent = info.titleEn;
    document.getElementById('landmark-body').textContent = info.summary;

    const refWrap = document.getElementById('landmark-ref-wrap');
    const refImg = document.getElementById('landmark-ref-img');
    const refObj = this.meta.references.find((r) => r.id === info.reference);
    if (refObj) {
      refImg.src = refObj.blobUrl || refObj.file;
      refImg.alt = refObj.titleEn;
      refWrap.hidden = false;
    } else {
      refWrap.hidden = true;
    }
    document.getElementById('drawer-landmark').hidden = false;
    document.getElementById('popover-tuning').hidden = true;
    document.getElementById('btn-tuning').setAttribute('aria-expanded', 'false');
  }

  buildUI() {
    const tabsEl = document.getElementById('viewpoint-tabs');
    tabsEl.innerHTML = '';
    this.meta.viewpoints.forEach((vp, idx) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'vp-tab';
      btn.role = 'tab';
      btn.dataset.vp = vp.id;
      btn.setAttribute('aria-selected', idx === 0 ? 'true' : 'false');
      btn.textContent = vp.labelKm;
      btn.title = vp.labelEn;
      btn.addEventListener('click', () => this.flyToViewpoint(vp.id));
      tabsEl.appendChild(btn);
    });

    const refList = document.getElementById('ref-list');
    refList.innerHTML = '';
    this.meta.references.forEach((ref) => {
      const item = document.createElement('article');
      item.className = 'ref-item';
      const img = document.createElement('img');
      img.src = ref.blobUrl || ref.file;
      img.alt = ref.titleEn;
      const h3 = document.createElement('h3');
      h3.textContent = ref.titleKm;
      const meta = document.createElement('p');
      meta.className = 'ref-meta';
      meta.textContent = ref.titleEn;
      const note = document.createElement('p');
      note.className = 'ref-note';
      note.textContent = ref.notes;
      const matchBtn = document.createElement('button');
      matchBtn.type = 'button';
      matchBtn.className = 'ref-match-btn';
      matchBtn.textContent = 'ផ្គូផ្គងមុំកាមេរ៉ា · Match Angle';
      matchBtn.addEventListener('click', () => this.flyToViewpoint(ref.viewpointId));
      item.append(img, h3, meta, note, matchBtn);
      refList.appendChild(item);
    });

    document.querySelectorAll('input[name="mood"]').forEach((radio) => {
      radio.addEventListener('change', (e) => {
        if (e.target.checked) this.applyMood(e.target.value);
      });
    });

    const btnRef = document.getElementById('btn-references');
    const drawerRef = document.getElementById('drawer-references');
    btnRef.addEventListener('click', () => {
      const willOpen = drawerRef.hidden;
      drawerRef.hidden = !willOpen;
      btnRef.setAttribute('aria-expanded', willOpen ? 'true' : 'false');
    });
    document.getElementById('close-references').addEventListener('click', () => {
      drawerRef.hidden = true;
      btnRef.setAttribute('aria-expanded', 'false');
    });

    const btnTune = document.getElementById('btn-tuning');
    const popTune = document.getElementById('popover-tuning');
    btnTune.addEventListener('click', () => {
      const willOpen = popTune.hidden;
      popTune.hidden = !willOpen;
      btnTune.setAttribute('aria-expanded', willOpen ? 'true' : 'false');
      if (willOpen) document.getElementById('drawer-landmark').hidden = true;
    });
    document.getElementById('close-tuning').addEventListener('click', () => {
      popTune.hidden = true;
      btnTune.setAttribute('aria-expanded', 'false');
    });

    document.getElementById('close-landmark').addEventListener('click', () => {
      document.getElementById('drawer-landmark').hidden = true;
    });
    document.getElementById('btn-focus-landmark').addEventListener('click', () => {
      if (this.selectedLandmark && this.selectedLandmark.viewpointId) {
        this.flyToViewpoint(this.selectedLandmark.viewpointId);
      }
    });

    document.getElementById('ref-upload').addEventListener('change', (e) => {
      const file = e.target.files && e.target.files[0];
      if (!file) return;
      const reader = new FileReader();
      reader.onload = () => {
        document.getElementById('custom-ref-img').src = reader.result;
        document.getElementById('custom-ref-preview').hidden = false;
      };
      reader.readAsDataURL(file);
    });

    document.getElementById('ctrl-sun-az').addEventListener('input', (e) => {
      this.sunAzimuth = parseFloat(e.target.value);
      document.getElementById('val-sun-az').textContent = `${Math.round(this.sunAzimuth)}°`;
      const lm = this.engine.getLightManager();
      const sInst = lm.getInstance(this.sunEntity);
      lm.setDirection(sInst, this.sunDirectionFromAngles(this.sunAzimuth, MOODS[this.mood].sunElev));
      sInst.delete();
      const env = this.envs[MOODS[this.mood].iblKey];
      const rotMat = mat3.create();
      mat3.fromRotation(rotMat, (this.sunAzimuth * Math.PI) / 180, [0, 1, 0]);
      env.ibl.setRotation(rotMat);
    });
    document.getElementById('ctrl-exposure').addEventListener('input', (e) => {
      this.exposure = parseFloat(e.target.value);
      document.getElementById('val-exposure').textContent = `${this.exposure >= 0 ? '+' : ''}${this.exposure.toFixed(2)}`;
      this.applyPostProcessing();
    });
    document.getElementById('ctrl-tonemap').addEventListener('change', (e) => {
      this.toneMapName = e.target.value;
      this.applyPostProcessing();
    });
    document.getElementById('ctrl-ssao').addEventListener('change', (e) => {
      this.ssaoEnabled = e.target.checked;
      this.applyPostProcessing();
    });
    document.getElementById('ctrl-bloom').addEventListener('change', (e) => {
      this.bloomEnabled = e.target.checked;
      this.applyPostProcessing();
    });
    document.getElementById('ctrl-fog').addEventListener('change', (e) => {
      this.fogEnabled = e.target.checked;
      this.applyPostProcessing();
    });
  }

  bindEvents() {
    window.addEventListener('resize', () => this.resize());
    canvas.addEventListener('contextmenu', (e) => e.preventDefault());

    canvas.addEventListener('pointerdown', (e) => {
      this.activeTouches.set(e.pointerId, { x: e.clientX, y: e.clientY });
      canvas.setPointerCapture(e.pointerId);
      if (this.activeTouches.size === 1) {
        this.dragging = true;
        this.panning = e.button === 2 || e.shiftKey;
        this.pointerDownPos = { x: e.clientX, y: e.clientY };
        this.lastPointer = { x: e.clientX, y: e.clientY };
        this.camAnim = null;
      } else if (this.activeTouches.size === 2) {
        const pts = Array.from(this.activeTouches.values());
        this.lastPinchDist = Math.hypot(pts[1].x - pts[0].x, pts[1].y - pts[0].y);
      }
    });

    canvas.addEventListener('pointermove', (e) => {
      if (!this.activeTouches.has(e.pointerId)) return;
      this.activeTouches.set(e.pointerId, { x: e.clientX, y: e.clientY });
      if (this.activeTouches.size === 2) {
        const pts = Array.from(this.activeTouches.values());
        const d = Math.hypot(pts[1].x - pts[0].x, pts[1].y - pts[0].y);
        if (this.lastPinchDist !== null) {
          this.cam.distance = Math.max(5.5, Math.min(48, this.cam.distance - (d - this.lastPinchDist) * 0.05));
        }
        this.lastPinchDist = d;
        return;
      }
      if (!this.dragging) return;
      const dx = e.clientX - this.lastPointer.x;
      const dy = e.clientY - this.lastPointer.y;
      this.lastPointer = { x: e.clientX, y: e.clientY };
      if (this.panning) {
        const panScale = this.cam.distance * 0.0014;
        const rx = Math.cos(this.cam.yaw);
        const rz = -Math.sin(this.cam.yaw);
        const fx = -Math.sin(this.cam.yaw);
        const fz = -Math.cos(this.cam.yaw);
        this.cam.target[0] -= (rx * dx + fx * dy) * panScale;
        this.cam.target[2] -= (rz * dx + fz * dy) * panScale;
      } else {
        this.cam.yaw -= dx * 0.0065;
        this.cam.pitch = Math.max(0.07, Math.min(1.36, this.cam.pitch + dy * 0.0055));
      }
    });

    const endPointer = (e) => {
      if (this.activeTouches.size === 1 && this.dragging) {
        const moved = Math.hypot(e.clientX - this.pointerDownPos.x, e.clientY - this.pointerDownPos.y);
        if (moved < 5) {
          this.pickAt(e.clientX, e.clientY);
        }
      }
      this.activeTouches.delete(e.pointerId);
      if (this.activeTouches.size < 2) this.lastPinchDist = null;
      if (this.activeTouches.size === 0) this.dragging = false;
    };
    canvas.addEventListener('pointerup', endPointer);
    canvas.addEventListener('pointercancel', endPointer);

    canvas.addEventListener('wheel', (e) => {
      e.preventDefault();
      this.camAnim = null;
      this.cam.distance = Math.max(5.5, Math.min(48, this.cam.distance * (1 + Math.sign(e.deltaY) * 0.09)));
    }, { passive: false });

    window.addEventListener('keydown', (e) => this.keys.add(e.key.toLowerCase()));
    window.addEventListener('keyup', (e) => this.keys.delete(e.key.toLowerCase()));
  }

  pickAt(clientX, clientY) {
    if (!this.asset) return;
    const rect = canvas.getBoundingClientRect();
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const x = Math.round((clientX - rect.left) * dpr);
    const y = Math.round((rect.height - 1 - (clientY - rect.top)) * dpr);
    this.view.pick(x, y, (res) => {
      if (!res || !res.renderable) return;
      const rid = res.renderable.getId();
      if (rid === 0) return;
      const rawName = this.asset.getName(res.renderable) || '';
      const matched = Object.keys(this.meta.landmarks).find((k) => rawName.startsWith(k));
      if (matched) this.showLandmark(matched);
    });
  }

  resize() {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const w = Math.max(1, Math.floor(canvas.clientWidth * dpr));
    const h = Math.max(1, Math.floor(canvas.clientHeight * dpr));
    canvas.width = w;
    canvas.height = h;
    this.view.setViewport([0, 0, w, h]);
    const aspect = w / h;
    const fov = aspect < 1 ? Filament.Camera$Fov.HORIZONTAL : Filament.Camera$Fov.VERTICAL;
    this.camera.setProjectionFov(44, aspect, 0.25, 160.0, fov);
  }

  updateCamera(now) {
    if (this.camAnim) {
      const t = Math.min(1, (now - this.camAnim.start) / this.camAnim.duration);
      const e = 1 - Math.pow(1 - t, 3);
      const a = this.camAnim.from;
      const b = this.camAnim.to;
      this.cam.target = [
        a.target[0] + (b.target[0] - a.target[0]) * e,
        a.target[1] + (b.target[1] - a.target[1]) * e,
        a.target[2] + (b.target[2] - a.target[2]) * e,
      ];
      let dyaw = b.yaw - a.yaw;
      while (dyaw > Math.PI) dyaw -= Math.PI * 2;
      while (dyaw < -Math.PI) dyaw += Math.PI * 2;
      this.cam.yaw = a.yaw + dyaw * e;
      this.cam.pitch = a.pitch + (b.pitch - a.pitch) * e;
      this.cam.distance = a.distance + (b.distance - a.distance) * e;
      if (t >= 1) this.camAnim = null;
    }

    const speed = 0.22;
    const fx = -Math.sin(this.cam.yaw);
    const fz = -Math.cos(this.cam.yaw);
    const rx = Math.cos(this.cam.yaw);
    const rz = -Math.sin(this.cam.yaw);
    if (this.keys.has('w') || this.keys.has('arrowup')) {
      this.cam.target[0] += fx * speed;
      this.cam.target[2] += fz * speed;
    }
    if (this.keys.has('s') || this.keys.has('arrowdown')) {
      this.cam.target[0] -= fx * speed;
      this.cam.target[2] -= fz * speed;
    }
    if (this.keys.has('a') || this.keys.has('arrowleft')) {
      this.cam.target[0] -= rx * speed;
      this.cam.target[2] -= rz * speed;
    }
    if (this.keys.has('d') || this.keys.has('arrowright')) {
      this.cam.target[0] += rx * speed;
      this.cam.target[2] += rz * speed;
    }

    const cp = Math.cos(this.cam.pitch);
    const eye = [
      this.cam.target[0] + Math.sin(this.cam.yaw) * cp * this.cam.distance,
      this.cam.target[1] + Math.sin(this.cam.pitch) * this.cam.distance,
      this.cam.target[2] + Math.cos(this.cam.yaw) * cp * this.cam.distance,
    ];
    this.camera.lookAt(eye, this.cam.target, [0, 1, 0]);
  }

  render() {
    const now = performance.now();
    const elapsed = (now - this.startTime) * 0.001;

    if (this.asset) {
      const rm = this.engine.getRenderableManager();
      let entity;
      while (true) {
        entity = this.asset.popRenderable();
        if (entity.getId() === 0) {
          entity.delete();
          break;
        }
        const ri = rm.getInstance(entity);
        if (ri) {
          rm.setCastShadows(ri, true);
          rm.setReceiveShadows(ri, true);
          ri.delete();
        }
        this.scene.addEntity(entity);
        this.entitiesAdded++;
        entity.delete();
      }
    }

    // Gentle wave breathing on Pond_Water and pivot bobbing on Sampan_Boat
    if (!this.reducedMotion) {
      const tcm = this.engine.getTransformManager();
      if (this.waterEntity) {
        const wi = tcm.getInstance(this.waterEntity);
        const wm = mat4.create();
        mat4.fromTranslation(wm, [0, Math.sin(elapsed * 1.3) * 0.012, 0]);
        tcm.setTransform(wi, wm);
        wi.delete();
      }
      if (this.sampanEntity) {
        const inst = tcm.getInstance(this.sampanEntity);
        const px = 0.2;
        const py = -0.14;
        const pz = 9.2;
        const bob = mat4.create();
        mat4.translate(bob, bob, [px, py + Math.sin(elapsed * 1.45) * 0.032, pz]);
        mat4.rotateZ(bob, bob, Math.sin(elapsed * 1.1) * 0.025);
        mat4.rotateX(bob, bob, Math.cos(elapsed * 0.9) * 0.016);
        mat4.translate(bob, bob, [-px, -py, -pz]);
        tcm.setTransform(inst, bob);
        inst.delete();
      }
    }

    // Flicker village lantern point lights softly at sunset & night
    const baseL = MOODS[this.mood].lanternIntensity;
    const lm = this.engine.getLightManager();
    for (let i = 0; i < this.lanternEntities.length; i++) {
      const li = lm.getInstance(this.lanternEntities[i].entity);
      const flick = baseL > 0 ? (1.0 + 0.07 * Math.sin(elapsed * 5.2 + i * 1.9) + 0.04 * Math.cos(elapsed * 9.7 + i)) : 0;
      lm.setIntensity(li, baseL * flick);
      li.delete();
    }

    this.updateCamera(now);

    // One-frame GL error sniffer on frame 2 to pinpoint any WebGL driver error
    window.__sniffGl = (this.framesRendered === 2);
    if (this.renderer.beginFrame(this.swapChain)) {
      this.renderer.renderView(this.view);
      this.renderer.endFrame();
      this.framesRendered++;
    }
    this.engine.execute();
    window.__sniffGl = false;

    if (this.readyToHideLoading && this.framesRendered >= 3 && !loadingScreen.classList.contains('is-hidden')) {
      setProgress(100, 'រួចរាល់!');
      loadingScreen.classList.add('is-hidden');
    }

    this.frameCount++;
    if (now - this.lastFpsTime >= 1000) {
      const fps = Math.round((this.frameCount * 1000) / (now - this.lastFpsTime));
      const rawErr = (this.engine.context && this.engine.context.__rawGetError)
        ? this.engine.context.__rawGetError()
        : 0;
      const errTag = window.__glFirstErr
        ? ` · ${window.__glFirstErr}`
        : (rawErr ? ` · gl${rawErr}` : '');
      fpsReadout.textContent = `Filament v1.82 · ${fps} fps · ${this.entitiesAdded}m${errTag}`;
      this.frameCount = 0;
      this.lastFpsTime = now;
    }

    requestAnimationFrame(this.render);
  }
}

async function boot() {
  try {
    setProgress(12, 'កំពុងអានទិន្នន័យភូមិ…');
    const metaResp = await fetch(ASSETS.metadata);
    const metadata = await metaResp.json();

    // Pre-fetch all 5 reference photos into memory blob: URLs so drawers never hit late network issues
    setProgress(22, 'កំពុងទាញយករូបភាពពិតយោង…');
    await Promise.all((metadata.references || []).map(async (ref) => {
      try {
        const resp = await fetch(ref.file);
        if (resp.ok) {
          const blob = await resp.blob();
          ref.blobUrl = URL.createObjectURL(blob);
        }
      } catch (_) {
        // Fallback to direct ref.file path if blob pre-fetch fails
      }
    }));

    setProgress(38, 'កំពុងទាញយក Google Filament v1.82 WASM…');
    Filament.init([
      ASSETS.glb,
      ASSETS.dayIbl,
      ASSETS.daySky,
      ASSETS.sunsetIbl,
      ASSETS.sunsetSky,
    ], () => {
      try {
        setProgress(50, 'កំពុងចាប់ផ្ដើម WebGL2…');
        window.app = new PhumKhmerApp(metadata);
      } catch (err) {
        console.error('PhumKhmerApp init error:', err);
        reportError(`Init error: ${err && err.message ? err.message : err}`);
      }
    });
  } catch (err) {
    console.error('Failed to initialize Phum Khmer Filament app:', err);
    reportError(`Error: ${err.message}`);
  }
}

window.addEventListener('unhandledrejection', (ev) => {
  console.error('Unhandled rejection:', ev.reason);
  if (!loadingScreen.classList.contains('is-hidden')) {
    reportError(`WASM/Runtime error: ${ev.reason && ev.reason.message ? ev.reason.message : ev.reason}`);
  }
});

boot();
