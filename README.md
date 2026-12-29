# ភូមិខ្មែរ (Phum Khmer) — Google Filament 3D Village

A real-time physically based 3D traditional Cambodian village rendered with **Google Filament `v1.82.0` WebGL2 / WebAssembly**, grounded directly in real Wikimedia Commons photographs of rural Khmer stilt houses and waterside compounds.

**Live Demo:** [https://chanrithdara7-maker.github.io/phum-khmer-filament/](https://chanrithdara7-maker.github.io/phum-khmer-filament/)

## Architectural Landmarks (Grounded in Real Photos)

Every structure, roof pitch, stilt layout, stair angle, and material was designed after studying the five reference photographs stored in `assets/references/`:

- **ផ្ទះខ្មែរពីរជាន់ (`Pteas_Khmer`)** — Classic double-tiered stilt house inspired by `ref_village_settlement.jpg` (`Cambo_161.jpg`): 12 hardwood stilts (`សសរ`) on stone footing pads, horizontal clapboard walls, full-width veranda (`រានហាល`), 9-step side staircase, glazed clay water jars (`ពាងទឹក`), bamboo-walled thatched kitchen wing, hipped lower terracotta tiles, painted turquoise-and-gold **lotus sunburst gable pediment (`ហោជាង`)**, and shaded under-house living space (`ក្រោមផ្ទះ`) with wooden platform and hammock.
- **ផ្ទះរោងដោល (`Pteas_Rong_Dorl`)** — Rural thatched stilt house inspired by `ref_rural_stilt_house.jpg` (`Cambo_167.jpg`): vertical weathered timber boards, palm-thatch gable roof weighted with crossed bamboo ridge poles, central 7-step stair ladder, and attached kitchen lean-to.
- **ផ្ទះប៉ិតមាត់ទឹក (`Pteas_Pet`)** & **សាលាសំណាក់ (`Sala_Samnak`)** — Waterside hipped-roof house and open-air pavilion resting on stilts inside the lotus pond, linked by an elevated dark timber boardwalk pier matching `ref_waterside_village.jpg` (Cambodian Cultural Village).
- **ជង្រុកស្រូវ (`Jongruk_Srov`)**, **រទេះគោ (`Rotes_Ko`)**, **រានទេវតា (`Rean_Tevoda`)**, **ស្រះឈូក (`Srah_Chhouk` + `Pond_Water`)**, **ទូកឈើ (`Sampan_Boat`)**, and **ដើមត្នោត (`Deum_Tnaot`)** — Elevated bamboo rice granary with rat-guard discs, spoked wooden oxcart with curved prow, gilded spirit house, blooming lotus pond with normal-mapped calm olive-jade PBR water, bobbing wooden sampan rowboat, split-bamboo fence, banana trees, and 18 ringed Cambodian sugar palms framing terraced rice paddies.
- **អ្នកភូមិខ្មែរ (`Char_*`) & ស្ពានឈើមាត់ស្រះ (`Character_Pier`)** — Stylized 3D Khmer villager sculpted and textured **100% in Python, NumPy, and Pillow code** (`scripts/character_khmer.py`, zero AI image generation): hierarchical articulated joints (`Char_Root`, `Char_LowerBody`, `Char_Torso`, `Char_Head`, `Char_Arm_R`, `Char_Arm_L`, `Char_Lantern`), smooth-normal sculpted head with glossy forward-UV eyes and layered hair, authentic checkered red/cream/gold **Khmer krama (`ក្រមា`)** with 3D fringe tassels, cream linen shirt, pleated deep-indigo **sampot (`សំពត់`)**, 5-fingered hands, and a **16-rib woven bamboo lantern (`ចង្កៀងឫស្សី`)** with gravity counter-rotation and a live-synced Filament point light standing on an unobstructed boat-landing pier.

## Interactive Features

- **YouTube Post & Thumbnail 3D Studio (`តួអង្គ YT`)**: Built-in pure-code framing guides and camera presets for **1:1 Community Post (`1080×1080`)**, **16:9 Video Thumbnail (`1920×1080`)**, and **9:16 Shorts (`1080×1920`)** with 3 live articulated poses (**ស្វាគមន៍** Welcome, **បក់ដៃ** Wave, **លើកចង្កៀង** Raise Lantern), optional bilingual Khmer/English title overlay, and direct WebGL2 PNG download (via `toBlob()`). Supports shareable URL query parameters such as `?frame=thumb_16x9&pose=wave&mood=sunset&title=1`.
- **3 Lighting Moods**: **ព្រឹកថ្ងៃថ្លា (Morning)**, **ថ្ងៃលិច (Golden Sunset)**, and **យប់ភូមិខ្មែរ (Lantern Night)** with seven warm flickering point-light lanterns (`ចង្កៀង`) illuminating the stilt houses, spirit shrine, lotus pond, and villager.
- **Live Filament Controls (`ពន្លឺ`)**: Adjust sun azimuth, exposure, ACES / Filmic tone mapping, and toggle SSAO, HDR Bloom, and tropical mist.
- **6 Guided Viewpoints & Orbit Navigation**: Smooth fly-to presets (`ទិដ្ឋភាពរួម`, `អ្នកភូមិខ្មែរ`, `ផ្ទះខ្មែរ`, `ស្រះឈូក និងសាលា`, `រោងដោល និងរទេះគោ`, `ដើមត្នោត និងវាលស្រែ`) plus mouse/touch orbit, pan, close-up zoom (down to `1.5 m`), and WASD / Arrow keys.
- **GPU Object Picking**: Click any landmark or the 3D villager to inspect its bilingual Khmer/English story card and matching real photograph.
- **Real Reference Comparison (`រូបភាពពិតយោង`)**: Browse all five real reference photographs side by side, click **Match Angle** to align the 3D Filament camera, or upload your own photo locally to compare against the live render.

## Project Structure

```text
phum-khmer-filament/
├── index.html                    # Main web app shell (bilingual Khmer/English UI + YT Studio)
├── styles.css                    # Forest-tamarind, palm-ivory & saffron-amber theme
├── app.js                        # Google Filament v1.82.0 controller, rig poses & PNG exporter
├── serve.py                      # Local HTTP server with WASM/GLB/KTX MIME types
├── scripts/
│   ├── build_phum_khmer.py       # Procedural PBR texture synthesizer & GLB exporter
│   └── character_khmer.py        # 100%-code 3D Khmer villager rig, clothing & pier generator
├── assets/
│   ├── phum_khmer.glb            # Self-contained binary glTF 2.0 scene (7.29 MB, 53.8k tris)
│   ├── village_metadata.json     # Viewpoints, YT presets, character rig, lights & references
│   ├── env/                      # cmgen-baked KTX1 IBL & skybox cubemaps (day & sunset)
│   └── references/               # Real Wikimedia Commons reference photographs
└── vendor/
    ├── filament.js               # Google Filament v1.82.0 Web runtime
    ├── filament.wasm
    ├── filament.d.ts
    └── gl-matrix-min.js
```

## Quick Start

Requires Python 3 (no build step or npm install needed):

```bash
python3 serve.py 8080
```

Then open `http://localhost:8080` in a WebGL2-capable browser.

## Rebuilding the 3D Scene (`phum_khmer.glb`)

To modify the village layout, textures, materials, or 3D Khmer character and regenerate `assets/phum_khmer.glb` and `assets/village_metadata.json`:

```bash
pip install numpy pillow
python3 scripts/build_phum_khmer.py
```

The exporter embeds all procedurally synthesized PBR texture sets (baseColor, normal, metallic-roughness PNGs) inside the single `.glb` binary chunk along with normalized normals, guaranteed-finite orthonormal `VEC4` tangents, and `uint16` indices.

## Credits & Licenses

- **Google Filament (`v1.82.0`)** in `vendor/` — [google/filament](https://github.com/google/filament), licensed under the **Apache License 2.0**.
- **gl-matrix (`v2.7.0`)** — bundled in `vendor/gl-matrix-min.js`, licensed under the **MIT License**.
- **Reference Photographs** in `assets/references/` — sourced from **Wikimedia Commons** for architectural study and side-by-side comparison (`Cambodian_Cultural_Village_(5633773562).jpg`, `Cambo_161.jpg`, `Cambo_167.jpg`, `Khmer_house_at_Angkor_Angkor_Wat.jpg`, and `Khmer_roofing_concept.jpg`). Please consult Wikimedia Commons for each photograph's individual license and author attribution.
