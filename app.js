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
    this.lastFrameTime = this.startTime;
    this.readyToHideLoading = false;
    this.framesRendered = 0;
    this.sampanEntity = null;
    this.waterEntity = null;

    // 3D Khmer Character & YouTube Studio state
    this.ytFormat = 'free';
    this.ytPose = 'welcome';
    this.ytIncludeTitle = false;
    this.pendingCapture = null;
    this.poseInitialized = false;
    this.poseBlend = { armRX: 0, armRY: 0, armRZ: 0, armLX: 0, armLY: 0, armLZ: 0, headX: 0, headY: 0, headZ: 0 };
    this.charEntities = {};
    this.charLanternLightIdx = -1;

    this.initFilamentEngine();
    this.buildUI();
    this.bindEvents();
    this.resize();
    this.applyQueryParams();
    this.render = this.render.bind(this);
    requestAnimationFrame(this.render);
  }

  applyQueryParams() {
    const params = new URLSearchParams(window.location.search);
    const mood = params.get('mood');
    if (mood && MOODS[mood]) {
      const moodInput = document.getElementById(`mood-${mood}`);
      if (moodInput) moodInput.checked = true;
      this.applyMood(mood);
    }

    const pose = params.get('pose');
    if (pose && ['welcome', 'wave', 'lantern_high'].includes(pose)) {
      this.ytPose = pose;
      const poseInput = document.querySelector(`input[name="yt-pose"][value="${pose}"]`);
      if (poseInput) poseInput.checked = true;
    }

    const title = params.get('title');
    if (title === '1' || title === 'true') {
      this.ytIncludeTitle = true;
      const titleCtrl = document.getElementById('ctrl-yt-title');
      if (titleCtrl) titleCtrl.checked = true;
    }

    const frame = params.get('frame');
    if (frame && frame !== 'free' && this.meta.ytPresets && this.meta.ytPresets[frame]) {
      const p = this.meta.ytPresets[frame];
      this.ytFormat = frame;
      const frameInput = document.querySelector(`input[name="yt-frame"][value="${frame}"]`);
      if (frameInput) frameInput.checked = true;
      this.cam.target = [...p.target];
      this.cam.yaw = p.yaw;
      this.cam.pitch = p.pitch;
      this.cam.distance = p.distance;
      this.camAnim = null;
      document.querySelectorAll('.vp-tab').forEach((btn) => {
        btn.setAttribute('aria-selected', btn.dataset.vp === 'khmer_character' ? 'true' : 'false');
      });
      this.updateYtFrameOverlay();
    }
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

    // Warm physical Khmer village & character lantern point lights (ចង្កៀង)
    this.lanternEntities = [];
    (this.meta.lanternLights || []).forEach((lp, idx) => {
      const ent = Filament.EntityManager.get().create();
      Filament.LightManager.Builder(Filament.LightManager$Type.POINT)
        .color(lp.isCharLantern ? [1.0, 0.72, 0.34] : [1.0, 0.68, 0.28])
        .intensity(MOODS.sunset.lanternIntensity)
        .position(lp.position)
        .falloff(lp.isCharLantern ? 6.5 : 12.0)
        .castShadows(false)
        .build(engine, ent);
      this.scene.addEntity(ent);
      if (lp.isCharLantern) this.charLanternLightIdx = idx;
      this.lanternEntities.push({ entity: ent, label: lp.label, basePos: lp.position, isCharLantern: !!lp.isCharLantern });
    });

    // Load self-contained phum_khmer.glb (includes embedded PBR textures, Pond_Water & 3D Character Rig)
    setProgress(58, 'កំពុងផ្ទុកភូមិខ្មែរ 3D…');
    this.loader = engine.createAssetLoader();
    this.asset = this.loader.createAsset(ASSETS.glb);
    this.assetLoaded = false;
    this.asset.loadResources(() => {
      this.assetLoaded = true;
      setProgress(92, 'រៀបចំពន្លឺ និងតួអង្គ 3D…');
      const sampanFound = this.asset.getEntitiesByPrefix('Sampan_Boat');
      if (sampanFound && sampanFound.length > 0) this.sampanEntity = sampanFound[0];
      const waterFound = this.asset.getEntitiesByPrefix('Pond_Water');
      if (waterFound && waterFound.length > 0) this.waterEntity = waterFound[0];

      // Resolve hierarchical articulated Khmer character nodes
      const rigNames = ['Char_Root', 'Char_Torso', 'Char_Head', 'Char_Arm_R', 'Char_Lantern', 'Char_Arm_L'];
      for (const name of rigNames) {
        let ent = null;
        if (typeof this.asset.getFirstEntityByName === 'function') {
          const e = this.asset.getFirstEntityByName(name);
          if (e && e.getId() !== 0) ent = e;
        }
        if (!ent) {
          const arr = this.asset.getEntitiesByName(name);
          if (arr && arr.length > 0 && arr[0].getId() !== 0) ent = arr[0];
        }
        if (ent) this.charEntities[name] = ent;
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

  flyToPreset(preset, activeTabId = 'khmer_character') {
    if (!preset) return;
    if (activeTabId) {
      document.querySelectorAll('.vp-tab').forEach((btn) => {
        btn.setAttribute('aria-selected', btn.dataset.vp === activeTabId ? 'true' : 'false');
      });
    }
    if (this.reducedMotion) {
      this.cam.target = [...preset.target];
      this.cam.yaw = preset.yaw;
      this.cam.pitch = preset.pitch;
      this.cam.distance = preset.distance;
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
        target: [...preset.target],
        yaw: preset.yaw,
        pitch: preset.pitch,
        distance: preset.distance,
      },
    };
  }

  updateYtFrameOverlay() {
    const overlay = document.getElementById('yt-frame-overlay');
    const box = document.getElementById('yt-frame-box');
    if (!overlay || !box) return;
    if (this.ytFormat === 'free') {
      overlay.hidden = true;
      return;
    }
    const preset = this.meta.ytPresets && this.meta.ytPresets[this.ytFormat];
    if (!preset) {
      overlay.hidden = true;
      return;
    }
    overlay.hidden = false;
    const vw = window.innerWidth;
    const vh = window.innerHeight;
    const padX = Math.max(16, vw * 0.04);
    const padY = Math.max(68, vh * 0.09);
    const availW = Math.max(120, vw - padX * 2);
    const availH = Math.max(120, vh - padY * 2);
    const targetAspect = preset.width / preset.height;
    let bw = availW;
    let bh = bw / targetAspect;
    if (bh > availH) {
      bh = availH;
      bw = bh * targetAspect;
    }
    box.style.width = `${Math.round(bw)}px`;
    box.style.height = `${Math.round(bh)}px`;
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
    const ytDrawer = document.getElementById('drawer-yt-studio');
    if (ytDrawer) {
      ytDrawer.hidden = true;
      document.getElementById('btn-yt-studio').setAttribute('aria-expanded', 'false');
    }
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

    const btnYt = document.getElementById('btn-yt-studio');
    const drawerYt = document.getElementById('drawer-yt-studio');
    const btnRef = document.getElementById('btn-references');
    const drawerRef = document.getElementById('drawer-references');
    const btnTune = document.getElementById('btn-tuning');
    const popTune = document.getElementById('popover-tuning');

    if (btnYt && drawerYt) {
      btnYt.addEventListener('click', () => {
        const willOpen = drawerYt.hidden;
        drawerYt.hidden = !willOpen;
        btnYt.setAttribute('aria-expanded', willOpen ? 'true' : 'false');
        if (willOpen) {
          document.getElementById('drawer-landmark').hidden = true;
          popTune.hidden = true;
          btnTune.setAttribute('aria-expanded', 'false');
          if (window.innerWidth <= 920) {
            drawerRef.hidden = true;
            btnRef.setAttribute('aria-expanded', 'false');
          }
        }
      });
      document.getElementById('close-yt-studio').addEventListener('click', () => {
        drawerYt.hidden = true;
        btnYt.setAttribute('aria-expanded', 'false');
      });
    }

    document.querySelectorAll('input[name="yt-frame"]').forEach((radio) => {
      radio.addEventListener('change', (e) => {
        if (!e.target.checked) return;
        this.ytFormat = e.target.value;
        this.updateYtFrameOverlay();
        const statusEl = document.getElementById('yt-export-status');
        if (this.ytFormat === 'free') {
          this.flyToViewpoint('overview');
          if (statusEl) statusEl.textContent = '';
        } else {
          const preset = this.meta.ytPresets && this.meta.ytPresets[this.ytFormat];
          if (preset) {
            this.flyToPreset(preset, 'khmer_character');
            if (statusEl) statusEl.textContent = `Frame ready: ${preset.width}×${preset.height}`;
          }
        }
      });
    });

    document.querySelectorAll('input[name="yt-pose"]').forEach((radio) => {
      radio.addEventListener('change', (e) => {
        if (e.target.checked) this.ytPose = e.target.value;
      });
    });

    const titleCtrl = document.getElementById('ctrl-yt-title');
    if (titleCtrl) {
      titleCtrl.addEventListener('change', (e) => {
        this.ytIncludeTitle = e.target.checked;
      });
    }

    const exportBtn = document.getElementById('btn-export-png');
    if (exportBtn) {
      exportBtn.addEventListener('click', () => {
        this.pendingCapture = this.ytFormat || 'free';
        const statusEl = document.getElementById('yt-export-status');
        if (statusEl) statusEl.textContent = 'កំពុងថត និងទាញយក PNG…';
      });
    }

    btnRef.addEventListener('click', () => {
      const willOpen = drawerRef.hidden;
      drawerRef.hidden = !willOpen;
      btnRef.setAttribute('aria-expanded', willOpen ? 'true' : 'false');
      if (willOpen && window.innerWidth <= 920 && drawerYt) {
        drawerYt.hidden = true;
        btnYt.setAttribute('aria-expanded', 'false');
      }
    });
    document.getElementById('close-references').addEventListener('click', () => {
      drawerRef.hidden = true;
      btnRef.setAttribute('aria-expanded', 'false');
    });

    btnTune.addEventListener('click', () => {
      const willOpen = popTune.hidden;
      popTune.hidden = !willOpen;
      btnTune.setAttribute('aria-expanded', willOpen ? 'true' : 'false');
      if (willOpen) {
        document.getElementById('drawer-landmark').hidden = true;
        if (drawerYt) {
          drawerYt.hidden = true;
          btnYt.setAttribute('aria-expanded', 'false');
        }
      }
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
          this.cam.distance = Math.max(1.5, Math.min(48, this.cam.distance - (d - this.lastPinchDist) * 0.05));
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
      this.cam.distance = Math.max(1.5, Math.min(48, this.cam.distance * (1 + Math.sign(e.deltaY) * 0.09)));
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
    this.updateYtFrameOverlay();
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

  updateCharacterRig(elapsed, dt, lm) {
    const rig = this.meta.characterRig;
    if (!rig || !rig.nodes || !this.charEntities.Char_Root) return;
    const nodes = rig.nodes;
    const motion = this.reducedMotion ? 0 : 1;

    // Target joint angles for live interactive poses
    let target;
    if (this.ytPose === 'wave') {
      target = {
        armRX: -0.06 + motion * 0.02 * Math.sin(elapsed * 1.5),
        armRY: 0.0,
        armRZ: -0.04,
        armLX: -0.55,
        armLY: 0.12,
        armLZ: 1.02 + motion * 0.24 * Math.sin(elapsed * 5.2),
        headX: -0.04 + motion * 0.02 * Math.sin(elapsed * 2.1),
        headY: 0.08 + motion * 0.03 * Math.sin(elapsed * 1.4),
        headZ: -0.08,
      };
    } else if (this.ytPose === 'lantern_high') {
      target = {
        armRX: -0.82 + motion * 0.025 * Math.sin(elapsed * 1.6),
        armRY: -0.18,
        armRZ: -0.14,
        armLX: -0.10 + motion * 0.02 * Math.sin(elapsed * 1.3),
        armLY: 0.05,
        armLZ: 0.12,
        headX: -0.02,
        headY: -0.14 + motion * 0.03 * Math.sin(elapsed * 0.9),
        headZ: 0.04,
      };
    } else {
      target = {
        armRX: 0.02 * motion * Math.sin(elapsed * 1.6),
        armRY: 0.0,
        armRZ: 0.0,
        armLX: -0.14 + motion * 0.025 * Math.sin(elapsed * 1.4),
        armLY: 0.08,
        armLZ: 0.14 + motion * 0.02 * Math.cos(elapsed * 1.2),
        headX: 0.03 * motion * Math.sin(elapsed * 1.2),
        headY: 0.06 * motion * Math.sin(elapsed * 0.7),
        headZ: 0.04 * motion * Math.cos(elapsed * 0.65),
      };
    }

    if (!this.poseInitialized) {
      Object.assign(this.poseBlend, target);
      this.poseInitialized = true;
    } else {
      const alpha = this.reducedMotion ? 1.0 : (1 - Math.exp(-Math.min(dt, 0.25) * 8.5));
      for (const k of Object.keys(target)) {
        this.poseBlend[k] += (target[k] - this.poseBlend[k]) * alpha;
      }
    }

    const tcm = this.engine.getTransformManager();
    const setLocalMat = (name, mat) => {
      const ent = this.charEntities[name];
      if (!ent) return;
      const inst = tcm.getInstance(ent);
      if (inst) {
        tcm.setTransform(inst, mat);
        inst.delete();
      }
    };

    const composeRest = (name) => {
      const info = nodes[name];
      const m = mat4.create();
      if (info) {
        mat4.fromRotationTranslation(m, info.rotation, info.translation);
      }
      return m;
    };

    const rootMat = composeRest('Char_Root');
    const breathY = motion * 0.008 * Math.sin(elapsed * 1.85);
    const breathX = motion * 0.018 * Math.sin(elapsed * 1.85);

    const torsoMat = composeRest('Char_Torso');
    mat4.translate(torsoMat, torsoMat, [0, breathY, 0]);
    mat4.rotateX(torsoMat, torsoMat, breathX);
    setLocalMat('Char_Torso', torsoMat);

    const headMat = composeRest('Char_Head');
    mat4.rotateY(headMat, headMat, this.poseBlend.headY);
    mat4.rotateX(headMat, headMat, this.poseBlend.headX);
    mat4.rotateZ(headMat, headMat, this.poseBlend.headZ);
    setLocalMat('Char_Head', headMat);

    const armRInfo = nodes.Char_Arm_R;
    const armRRot = mat4.create();
    mat4.rotateY(armRRot, armRRot, this.poseBlend.armRY);
    mat4.rotateX(armRRot, armRRot, this.poseBlend.armRX);
    mat4.rotateZ(armRRot, armRRot, this.poseBlend.armRZ);
    const armRMat = mat4.create();
    mat4.fromTranslation(armRMat, armRInfo.translation);
    mat4.multiply(armRMat, armRMat, armRRot);
    setLocalMat('Char_Arm_R', armRMat);

    // Keep Char_Lantern hanging vertically via gravity + gentle pendulum sway
    const lanternInfo = nodes.Char_Lantern;
    const parentRot = mat4.create();
    mat4.rotateX(parentRot, parentRot, breathX);
    mat4.multiply(parentRot, parentRot, armRRot);
    const invParentRot = mat4.create();
    mat4.invert(invParentRot, parentRot);
    const lanternMat = mat4.create();
    mat4.fromTranslation(lanternMat, lanternInfo.translation);
    mat4.multiply(lanternMat, lanternMat, invParentRot);
    if (motion > 0) {
      mat4.rotateZ(lanternMat, lanternMat, Math.sin(elapsed * 2.1) * 0.048);
      mat4.rotateX(lanternMat, lanternMat, Math.cos(elapsed * 1.7) * 0.032);
    }
    setLocalMat('Char_Lantern', lanternMat);

    const armLInfo = nodes.Char_Arm_L;
    const armLMat = mat4.create();
    mat4.fromTranslation(armLMat, armLInfo.translation);
    mat4.rotateZ(armLMat, armLMat, this.poseBlend.armLZ);
    mat4.rotateX(armLMat, armLMat, this.poseBlend.armLX);
    mat4.rotateY(armLMat, armLMat, this.poseBlend.armLY);
    setLocalMat('Char_Arm_L', armLMat);

    // Sync Filament POINT light to exact world-space center of the glowing bamboo lantern
    if (this.charLanternLightIdx >= 0 && this.lanternEntities[this.charLanternLightIdx]) {
      const worldMat = mat4.create();
      mat4.multiply(worldMat, rootMat, torsoMat);
      mat4.multiply(worldMat, worldMat, armRMat);
      mat4.multiply(worldMat, worldMat, lanternMat);
      const lc = rig.lanternLocalCenter || [0, -0.238, 0];
      const wx = worldMat[0] * lc[0] + worldMat[4] * lc[1] + worldMat[8] * lc[2] + worldMat[12];
      const wy = worldMat[1] * lc[0] + worldMat[5] * lc[1] + worldMat[9] * lc[2] + worldMat[13];
      const wz = worldMat[2] * lc[0] + worldMat[6] * lc[1] + worldMat[10] * lc[2] + worldMat[14];
      const li = lm.getInstance(this.lanternEntities[this.charLanternLightIdx].entity);
      lm.setPosition(li, [wx, wy, wz]);
      li.delete();
    }
  }

  captureYouTubePng(formatKey) {
    const preset = this.meta.ytPresets && this.meta.ytPresets[formatKey];
    const outW = preset ? preset.width : canvas.width;
    const outH = preset ? preset.height : canvas.height;
    const off = document.createElement('canvas');
    off.width = outW;
    off.height = outH;
    const ctx = off.getContext('2d');
    if (!ctx) return;

    const srcW = canvas.width;
    const srcH = canvas.height;
    const srcAspect = srcW / Math.max(1, srcH);
    const dstAspect = outW / Math.max(1, outH);
    let sx = 0;
    let sy = 0;
    let sw = srcW;
    let sh = srcH;
    if (srcAspect > dstAspect) {
      sw = Math.round(srcH * dstAspect);
      sx = Math.round((srcW - sw) * 0.5);
    } else if (srcAspect < dstAspect) {
      sh = Math.round(srcW / dstAspect);
      sy = Math.round((srcH - sh) * 0.5);
    }
    ctx.drawImage(canvas, sx, sy, sw, sh, 0, 0, outW, outH);

    if (this.ytIncludeTitle) {
      const grad = ctx.createLinearGradient(0, outH * 0.68, 0, outH);
      grad.addColorStop(0, 'rgba(10, 18, 15, 0.0)');
      grad.addColorStop(1, 'rgba(10, 18, 15, 0.72)');
      ctx.fillStyle = grad;
      ctx.fillRect(0, outH * 0.68, outW, outH * 0.32);

      const scale = Math.min(outW, outH) / 1080;
      const pad = Math.round(58 * scale);
      ctx.textBaseline = 'bottom';
      ctx.fillStyle = '#fff5dc';
      ctx.shadowColor = 'rgba(0, 0, 0, 0.6)';
      ctx.shadowBlur = Math.round(18 * scale);
      ctx.font = `700 ${Math.round(86 * scale)}px "Noto Serif Khmer", "Kantumruy Pro", serif`;
      ctx.fillText('ភូមិខ្មែរ', pad, outH - Math.round(78 * scale));

      ctx.fillStyle = '#f2c166';
      ctx.shadowBlur = Math.round(10 * scale);
      ctx.font = `600 ${Math.round(34 * scale)}px "Kantumruy Pro", sans-serif`;
      ctx.fillText('PHUM KHMER · 3D FILAMENT', pad, outH - Math.round(34 * scale));
      ctx.shadowBlur = 0;
    }

    const fileName = `phum-khmer-${formatKey}-${this.mood}-${this.ytPose}.png`;
    const statusEl = document.getElementById('yt-export-status');
    try {
      off.toBlob((blob) => {
        if (!blob) {
          if (statusEl) statusEl.textContent = 'Export failed: could not encode PNG';
          return;
        }
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = fileName;
        document.body.appendChild(a);
        a.click();
        a.remove();
        setTimeout(() => URL.revokeObjectURL(url), 4000);
        const kb = Math.round(blob.size / 1024);
        if (statusEl) statusEl.textContent = `Saved ${outW}×${outH} (${kb} KB): ${fileName}`;
      }, 'image/png');
    } catch (err) {
      if (statusEl) statusEl.textContent = `Export failed: ${err && err.message ? err.message : err}`;
    }
  }

  render() {
    if (document.hidden) {
      setTimeout(this.render, 250);
      return;
    }
    const frameStart = performance.now();
    const dt = Math.max(0.001, (frameStart - this.lastFrameTime) * 0.001);
    this.lastFrameTime = frameStart;
    const now = frameStart;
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

    // Flicker village & character lantern point lights softly
    const baseL = MOODS[this.mood].lanternIntensity;
    const lm = this.engine.getLightManager();
    for (let i = 0; i < this.lanternEntities.length; i++) {
      const le = this.lanternEntities[i];
      const li = lm.getInstance(le.entity);
      let intensity = baseL;
      if (le.isCharLantern) {
        const raiseBoost = this.ytPose === 'lantern_high' ? 1.45 : 1.0;
        const charBase = this.mood === 'day'
          ? (this.ytPose === 'lantern_high' ? 1200 : 320)
          : (this.mood === 'sunset' ? 3200 : 17500);
        intensity = charBase * raiseBoost;
      }
      const flick = intensity > 0 ? (1.0 + 0.07 * Math.sin(elapsed * 5.2 + i * 1.9) + 0.04 * Math.cos(elapsed * 9.7 + i)) : 0;
      lm.setIntensity(li, intensity * flick);
      li.delete();
    }

    this.updateCharacterRig(elapsed, dt, lm);
    this.updateCamera(now);

    // One-frame GL error sniffer on frame 2 to pinpoint any WebGL driver error
    window.__sniffGl = (this.framesRendered === 2);
    let didRender = false;
    if (this.renderer.beginFrame(this.swapChain)) {
      this.renderer.renderView(this.view);
      this.renderer.endFrame();
      this.framesRendered++;
      didRender = true;
    }
    this.engine.execute();
    window.__sniffGl = false;

    if (this.pendingCapture && didRender && this.readyToHideLoading && this.framesRendered >= 3) {
      const fmt = this.pendingCapture;
      this.pendingCapture = null;
      this.captureYouTubePng(fmt);
    }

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

    const frameCost = performance.now() - frameStart;
    if (frameCost > 110) {
      setTimeout(() => requestAnimationFrame(this.render), 90);
    } else {
      requestAnimationFrame(this.render);
    }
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
