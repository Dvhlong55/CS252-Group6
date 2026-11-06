# Vietnamese Vehicle Flood Clearance Dataset (138 Models)

> **Dataset Module:** `src/smartroute/crowd_consensus/dataset.py`  
> **Maintainer:** Phạm Trung Duy (`25125010`)  
> **Coverage:** 138 vehicle models commonly registered and operated in Ho Chi Minh City.  

---

## 1. Category Breakdown

### Category 1: Xe máy tay ga phổ biến (Scooter Auto - Tier 1: $H_{\text{safe}} = 0.20\text{ m}$)
- **Honda (13 models):** Vision (120mm), Lead 125 (138mm), Air Blade 125 (125mm), Air Blade 160 (125mm), SH 125i (146mm), SH 150i (146mm), SH 160i (146mm), SH 350i (146mm), SH Mode (130mm), Vario 125 (132mm), Vario 160 (140mm), PCX 160 (137mm), ADV 160 (165mm).
- **Yamaha (5 models):** Grande (125mm), Janus (135mm), Latte (125mm), NVX 155 (145mm), FreeGo (135mm).
- **Piaggio / Vespa (8 models):** Vespa Sprint 125/150 (140mm), Vespa Primavera (140mm), Vespa GTS 150/300 (155mm), Piaggio Liberty 125 (140mm), Piaggio Medley 125/150 (155mm).
- **Other (2 models):** Suzuki Burgman Street (160mm), SYM Attila (130mm).

### Category 2: Xe máy số & Côn tay (Manual Motorbike - Tier 3: $H_{\text{safe}} = 0.30\text{ m}$)
- **Honda (9 models):** Wave Alpha (138mm), Wave RSX (135mm), Future 125 (133mm), Blade 110 (141mm), Winner X (150mm), Super Cub C125 (136mm), Monkey 125 (160mm), CB150R (151mm), CRF150L (285mm).
- **Yamaha (7 models):** Sirius (130mm), Sirius FI (155mm), Jupiter Finn (152mm), Exciter 150 (155mm), Exciter 155 VVA (150mm), PG-1 (190mm), XS155R (170mm).
- **Suzuki (3 models):** Raider R150 (150mm), Satria F150 (150mm), GSX-R150 (160mm).
- **SYM (4 models):** Elegant 50 (130mm), Elegant 110 (130mm), Galaxy 115 (130mm), Star SR 170 (140mm).

### Category 3: Xe 2 bánh điện (Electric Two-Wheelers - IP67 Motor: $H_{\text{safe}} = 0.25 - 0.35\text{ m}$)
- **VinFast (6 models):** Evo 200 (150mm), Evo 200 Lite (150mm), Feliz S (135mm), Klara S (145mm), Vento S (145mm), Theon S (160mm).
- **Dat Bike (2 models):** Weaver++ (165mm), Quantum (160mm).
- **Yadea (4 models):** G5 (160mm), BuyE (155mm), Voltguard (150mm), Odora (150mm).
- **Pega (3 models):** Aura (140mm), NewTech (160mm), Cap A (150mm).

### Category 4: Ô tô Sedan & Hatchback (Compact Cars - Tier 2: $H_{\text{safe}} = 0.25\text{ m}$)
- **Toyota (5 models):** Vios (133mm), Camry (140mm), Corolla Altis (147mm), Yaris (135mm), Wigo (160mm).
- **Hyundai (4 models):** Accent (160mm), Grand i10 (157mm), Elantra (150mm), Sonata (135mm).
- **Kia (4 models):** Morning (152mm), Soluto (150mm), K3 (150mm), K5 (135mm).
- **Honda (4 models):** City (134mm), Civic (134mm), Accord (131mm), Brio (154mm).
- **Mazda (3 models):** Mazda 2 (140mm), Mazda 3 (145mm), Mazda 6 (165mm).
- **VinFast (2 models):** Fadil (150mm), Lux A2.0 (150mm).
- **Others (2 models):** Nissan Almera (155mm), MG 5 (138mm).

### Category 5: Ô tô Crossover, SUV, MPV & Bán tải (High Clearance - Tier 4: $H_{\text{safe}} = 0.35 - 0.50\text{ m}$)
- **Toyota (9 models):** Fortuner (279mm), Hilux (286mm), Land Cruiser (235mm), Land Cruiser Prado (220mm), Corolla Cross (161mm), Veloz Cross (205mm), Raize (200mm), Avanza Premio (205mm), Innova Cross (170mm).
- **Ford (4 models):** Ranger (235mm), Ranger Raptor (272mm), Everest (227mm), Territory (190mm).
- **Hyundai (6 models):** Santa Fe (185mm), Tucson (181mm), Creta (200mm), Custin (170mm), Stargazer (195mm), Palisade (203mm).
- **Kia (5 models):** Seltos (190mm), Sonet (205mm), Sportage (190mm), Sorento (176mm), Carnival (172mm).
- **Mazda (5 models):** CX-5 (200mm), CX-8 (200mm), CX-3 (160mm), CX-30 (175mm), BT-50 (240mm).
- **Mitsubishi (6 models):** Xpander (225mm), Xpander Cross (225mm), Xforce (222mm), Triton (220mm), Pajero Sport (218mm), Outlander (190mm).
- **Honda (3 models):** CR-V (198mm), HR-V (181mm), BR-V (207mm).
- **VinFast EV (7 models):** VF 3 (191mm), VF 5 Plus (182mm), VF e34 (165mm), VF 6 (170mm), VF 7 (190mm), VF 8 (179mm), VF 9 (197mm).
- **Others (3 models):** Subaru Forester (220mm), Isuzu D-Max (240mm), Isuzu Mu-X (235mm).

---

## 2. Unlisted Vehicle Feedback Loop (Self-Learning Outbox)

When a driver enters a vehicle not currently indexed:
1. The system attempts exact matching, then fuzzy sequence matching (ratio $\ge 0.85$).
2. If unresolved, the user picks one of the 4 design tiers or specifies a custom threshold in centimeters.
3. The query is serialized to `unlisted_vehicles_queue.json`:
   ```json
   {
     "query": "Thaco Towner 800",
     "chosen_tier": "SUV",
     "h_safe_m": 0.50,
     "first_seen": 1730912400.0,
     "last_seen": 1730912400.0,
     "count": 1
   }
   ```
4. Calling `sync_unlisted_queue()` uploads the telemetry batches to the cloud catalog updater, expanding future dataset releases.
