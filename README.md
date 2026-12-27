# ភូមិខ្មែរ (Phum Khmer) — Google Filament 3D Village

A real-time physically based 3D traditional Cambodian village rendered with **Google Filament `v1.82.0` WebGL2 / WebAssembly**, grounded directly in real Wikimedia Commons photographs of rural Khmer stilt houses and waterside compounds.

**Live Demo:** [https://chanrithdara7-maker.github.io/phum-khmer-filament/](https://chanrithdara7-maker.github.io/phum-khmer-filament/)

## Architectural Landmarks (Grounded in Real Photos)

Every structure, roof pitch, stilt layout, stair angle, and material was designed after studying the five reference photographs stored in `assets/references/`:

- **ផ្ទះខ្មែរពីរជាន់ (`Pteas_Khmer`)** — Classic double-tiered stilt house inspired by `ref_village_settlement.jpg` (`Cambo_161.jpg`): 12 hardwood stilts (`សសរ`) on stone footing pads, horizontal clapboard walls, full-width veranda (`រានហាល`), 9-step side staircase, glazed clay water jars (`ពាងទឹក`), bamboo-walled thatched kitchen wing, hipped lower terracotta tiles, painted turquoise-and-gold **lotus sunburst gable pediment (`ហោជាង`)**, and shaded under-house living space (`ក្រោមផ្ទះ`) with wooden platform and hammock.
- **ផ្ទះរោងដោល (`Pteas_Rong_Dorl`)** — Rural thatched stilt house inspired by `ref_rural_stilt_house.jpg` (`Cambo_167.jpg`): vertical weathered timber boards, palm-thatch gable roof weighted with crossed bamboo ridge poles, central 7-step stair ladder, and attached kitchen lean-to.
- **ផ្ទះប៉ិតមាត់ទឹក (`Pteas_Pet`)** & **សាលាសំណាក់ (`Sala_Samnak`)** — Waterside hipped-roof house and open-air pavilion resting on stilts inside the lotus pond, linked by an elevated dark timber boardwalk pier matching `ref_waterside_village.jpg` (Cambodian Cultural Village).
- **ជង្រុកស្រូវ (`Jongruk_Srov`)**, **រទេះគោ (`Rotes_Ko`)**, **រានទេវតា (`Rean_Tevoda`)**, **ស្រះឈូក (`Srah_Chhouk` + `Pond_Water`)**, **ទូកឈើ (`Sampan_Boat`)**, and **ដើមត្នោត (`Deum_Tnaot`)** — Elevated bamboo rice granary with rat-guard discs, spoked wooden oxcart with curved prow, gilded spirit house, blooming lotus pond with normal-mapped calm olive-jade PBR water, bobbing wooden sampan rowboat, split-bamboo fence, banana trees, and 18 ringed Cambodian sugar palms framing terraced rice paddies.

## Interactive Features

- **3 Lighting Moods**: **ព្រឹកថ្ងៃថ្លា (Morning)**, **ថ្ងៃលិច (Golden Sunset)**, and **យប់ភូមិខ្មែរ (Lantern Night)** with six warm flickering point-light lanterns (`ចង្កៀង`) illuminating the stilt houses, spirit shrine, and lotus pond.
- **Live Filament Controls (`ពន្លឺ`)**: Adjust sun azimuth, exposure, ACES / Filmic tone mapping, and toggle SSAO, HDR Bloom, and tropical mist.
- **5 Guided Viewpoints & Orbit Navigation**: Smooth fly-to presets (`ទិដ្ឋភាពរួម`, `ផ្ទះខ្មែរ`, `ស្រះឈូក និងសាលា`, `រោងដោល និងរទេះគោ`, `ដើមត្នោត និងវាលស្រែ`) plus mouse/touch orbit, pan, zoom, and WASD / Arrow keys.
- **GPU Object Picking**: Click any landmark in the 3D scene to inspect its bilingual Khmer/English story card and matching real photograph.
- **Real Reference Comparison (`រូបភាពពិតយោង`)**: Browse all five real reference photographs side by side, click **Match Angle** to align the 3D Filament camera, or upload your own photo locally to compare against the live render.

## Project Structure

```text
phum-khmer-filament/
├── index.html                    # Main web app shell (bilingual Khmer/English UI)
├── styles.css                    # Forest-tamarind, palm-ivory & saffron-amber theme
├── app.js                        # Google Filament v1.82.0 WebGL2/WASM engine controller
├── serve.py                      # Local HTTP server with WASM/GLB/KTX MIME types
├── scripts/
│   └── build_phum_khmer.py       # Procedural PBR texture synthesizer & GLB exporter
├── assets/
│   ├── phum_khmer.glb            # Self-contained binary glTF 2.0 scene (4.73 MB, 11 landmarks)
│   ├── village_metadata.json     # Viewpoints, lantern lights, landmarks & reference mappings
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

To modify the village layout, textures, or materials and regenerate `assets/phum_khmer.glb` and `assets/village_metadata.json`:

```bash
pip install numpy pillow
python3 scripts/build_phum_khmer.py
```

The exporter embeds all procedurally synthesized PBR texture sets (baseColor, normal, metallic-roughness PNGs) inside the single `.glb` binary chunk along with normalized normals, guaranteed-finite orthonormal `VEC4` tangents, and `uint16` indices.

## Credits & Licenses

- **Google Filament (`v1.82.0`)** in `vendor/` — [google/filament](https://github.com/google/filament), licensed under the **Apache License 2.0**.
- **gl-matrix (`v2.7.0`)** — bundled in `vendor/gl-matrix-min.js`, licensed under the **MIT License**.
- **Reference Photographs** in `assets/references/` — sourced from **Wikimedia Commons** for architectural study and side-by-side comparison (`Cambodian_Cultural_Village_(5633773562).jpg`, `Cambo_161.jpg`, `Cambo_167.jpg`, `Khmer_house_at_Angkor_Angkor_Wat.jpg`, and `Khmer_roofing_concept.jpg`). Please consult Wikimedia Commons for each photograph's individual license and author attribution.
