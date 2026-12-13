# Indicator matrix: social status, cultural status, deprivation

Region 12, Tehran. All 20 official mahalles.
Built from the files in `out/`; no Google Maps data.

## How to read this matrix

- **Direction `+`**: a higher value means a better cultural or social status.
- **For deprivation, `+`**: a higher value means **more deprived**.
- Weights sum to 1.00 inside each dimension.
- A weight marked `needed` cannot be computed yet. The score re-weights
  the available indicators and reports the covered weight in `*_weight_covered`.
- `polygon_exact`: OSM boundary area. `anchor_approx`: 240-380 m circle
  around the anchor point, because these 7 historic mahalles have no polygon.
  Their counts are records assigned to the anchor, so their densities are an
  upper bound. **Rank them only inside their own group.**

## Cultural status indicators

| ID | Indicator | Source | Current column / needed dataset | Dir. | Weight |
|---|---|---|---|---|---|
| c1 | Heritage sites per km2 | Wikidata / national register (out/region12_neighborhood_profile.csv) | `profile: 'ثبت ملی' / area_km2` | + | 0.14 |
| c2 | Wikipedia-notable places per km2 | Wikipedia / Wikidata (out/region12_neighborhood_profile.csv) | `profile: 'مقاله ویکی‌پدیا' / area_km2` | + | 0.10 |
| c3 | Cultural venues per km2 | OpenStreetMap (out/region12_pois.csv) | `pois.category in cultural set / area_km2` | + | 0.14 |
| c4 | Museums and attractions per km2 | OpenStreetMap (out/region12_pois.csv) | `pois.category in attraction set / area_km2` | + | 0.10 |
| c5 | Cultural POI share (%) | OpenStreetMap (out/region12_pois.csv) | `pois.group / pois` | + | 0.08 |
| c6 | Places of worship per km2 | OpenStreetMap (out/region12_pois.csv) | `pois.group = 'مذهبی' / area_km2` | + | 0.09 |
| c7 | Tourism and accommodation share (%) | OpenStreetMap (out/region12_pois.csv) | `pois.group in ('گردشگری','اقامت') / pois` | + | 0.05 |
| c8 | Heritage sites with photo (%) | Wikimedia Commons / Wikidata (out/region12_extra_landmarks.csv) | `landmarks.image not empty / landmarks.heritage not empty` | + | 0.05 |
| c9 | Cultural participation per 1,000 residents | Ministry of Culture and Islamic Guidance / city survey | `NEEDED: participation counts per mahalle` | + | 0.10 |
| c10 | Libraries and bookshops per 10,000 residents | OSM + population register | `NEEDED: population by mahalle` | + | 0.05 |
| c11 | Cultural budget per capita | District 12 municipality budget | `NEEDED: budget lines per mahalle` | + | 0.05 |
| c12 | Heritage buildings in good condition (%) | Cultural Heritage Directorate inspection | `NEEDED: condition survey per building` | + | 0.05 |

## Social status indicators

| ID | Indicator | Source | Current column / needed dataset | Dir. | Weight |
|---|---|---|---|---|---|
| s1 | Education facilities per km2 | OpenStreetMap (out/region12_pois.csv) | `pois.group = 'آموزش' / area_km2` | + | 0.14 |
| s2 | Health facilities per km2 | OpenStreetMap (out/region12_pois.csv) | `pois.group = 'سلامت و درمان' / area_km2` | + | 0.14 |
| s3 | 400 m access to key services (%) | OSM (out/region12_access.csv) | `access.any_pct_400` | + | 0.14 |
| s4 | Walkability index | OSM (out/region12_walkability.csv) | `walkability.walkability_index` | + | 0.10 |
| s5 | Service density per km2 | OSM (out/region12_gap.csv) | `gap.service_per_km2` | + | 0.10 |
| s6 | Public and financial services per km2 | OpenStreetMap (out/region12_pois.csv) | `pois.group in ('اداری و عمومی','خدمات شهری و مالی') / area_km2` | + | 0.08 |
| s7 | Social facilities per 10,000 residents | OSM + population register | `NEEDED: population by mahalle` | + | 0.05 |
| s8 | Residential density (residents/km2) | Population register / census | `NEEDED: population by mahalle` | + | 0.05 |
| s9 | Working-age share (%) | Census 1395, Statistics Centre of Iran | `NEEDED: age structure by mahalle` | + | 0.05 |
| s10 | Social trust index | City social survey / university panel | `NEEDED: survey sample by mahalle` | + | 0.05 |
| s11 | Volunteer participation (%) | City social survey / NGO registry | `NEEDED: survey or registry by mahalle` | + | 0.05 |
| s12 | Voter turnout (%) | Ministry of Interior, per polling station | `NEEDED: polling-station results mapped to mahalle` | + | 0.05 |

## Deprivation indicators

| ID | Indicator | Source | Current column / needed dataset | Dir. | Weight |
|---|---|---|---|---|---|
| d1 | Service gap score | OSM (out/region12_gap.csv) | `gap.gap_score` | + | 0.13 |
| d2 | Low service density | OSM (out/region12_gap.csv) | `gap.service_per_km2 (sign -)` | - | 0.09 |
| d3 | Low walkability | OSM (out/region12_walkability.csv) | `walkability.walkability_index (sign -)` | - | 0.08 |
| d4 | Dead-end street length (%) | OSM (out/region12_network_quality.csv) | `network_quality.dead_end_length_pct` | + | 0.07 |
| d5 | Unemployment rate (%) | Census 1395, Statistics Centre of Iran | `NEEDED: employment by mahalle` | + | 0.12 |
| d6 | Illiteracy rate (%) | Census 1395, Statistics Centre of Iran | `NEEDED: literacy by mahalle` | + | 0.10 |
| d7 | Adults without a diploma (%) | Census 1395, Statistics Centre of Iran | `NEEDED: education by mahalle` | + | 0.08 |
| d8 | Overcrowding (persons per room) | Census 1395, Statistics Centre of Iran | `NEEDED: housing by mahalle` | + | 0.08 |
| d9 | Households without a car (%) | Census 1395, Statistics Centre of Iran | `NEEDED: household assets by mahalle` | + | 0.06 |
| d10 | Old or deteriorated fabric (%) | Urban Renewal Company / District 12 municipality | `NEEDED: فرسوده polygon layer` | + | 0.10 |
| d11 | Dependency ratio | Census 1395, Statistics Centre of Iran | `NEEDED: age structure by mahalle` | + | 0.05 |
| d12 | Homes without piped water (%) | Census 1395, Statistics Centre of Iran | `NEEDED: housing by mahalle` | + | 0.04 |

## Formula

`z = (x - median) / (1.4826 * MAD)`, clipped to [-3, 3].

`score = sum(weight * direction * z) / sum(weight of available indicators)`

Then min-max to 0-100 for reading only. The z-score keeps the sign.

## Current scores (computed from existing data)

| Mahalle | Cultural | Cov. | Rank* | Social | Cov. | Rank* | Deprivation | Cov. | Rank* | Area |
|---|---|---|---|---|---|---|---|---|---|---|
| فردوسی | 76.2 | 0.75 | 1 | 54.2 | 0.70 | 6 | 38.3 | 0.37 | 5 | polygon_exact |
| بهارستان | 40.1 | 0.75 | 5 | 76.6 | 0.70 | 2 | 7.1 | 0.37 | 2 | polygon_exact |
| سنگلج | 40.2 | 0.75 | 4 | 61.6 | 0.70 | 5 | 40.2 | 0.37 | 7 | polygon_exact |
| سعدی | 8.8 | 0.70 | 7 | 25.3 | 0.36 | 6 | - | 0.00 | - | anchor_approx |
| پامنار | 38.1 | 0.75 | 6 | 73.3 | 0.70 | 3 | 0.0 | 0.37 | 1 | polygon_exact |
| بازار | 42.6 | 0.75 | 3 | 41.1 | 0.70 | 9 | 11.9 | 0.37 | 3 | polygon_exact |
| ارگ | 100.0 | 0.75 | 1 | 52.2 | 0.36 | 2 | - | 0.00 | - | anchor_approx |
| دروازه شمیران | 11.9 | 0.75 | 11 | 89.3 | 0.70 | 1 | 43.9 | 0.37 | 8 | polygon_exact |
| لاله‌زار | 78.8 | 0.75 | 2 | 47.9 | 0.36 | 3 | - | 0.00 | - | anchor_approx |
| هرندی | 22.1 | 0.70 | 7 | 25.4 | 0.70 | 13 | 68.9 | 0.37 | 10 | polygon_exact |
| ایران | 17.0 | 0.75 | 8 | 65.1 | 0.70 | 4 | 64.1 | 0.37 | 9 | polygon_exact |
| قیام | 0.0 | 0.70 | 13 | 48.8 | 0.70 | 7 | 37.8 | 0.37 | 4 | polygon_exact |
| تختی | 11.2 | 0.70 | 12 | 34.3 | 0.70 | 12 | 100.0 | 0.37 | 13 | polygon_exact |
| پانزده خرداد | 48.9 | 0.75 | 3 | 47.9 | 0.36 | 4 | - | 0.00 | - | anchor_approx |
| مولوی | 19.7 | 0.70 | 6 | 39.0 | 0.36 | 5 | - | 0.00 | - | anchor_approx |
| آبشار | 12.9 | 0.70 | 10 | 42.7 | 0.70 | 8 | 39.2 | 0.37 | 6 | polygon_exact |
| امامزاده یحیی | 70.2 | 0.75 | 2 | 36.4 | 0.70 | 11 | 81.1 | 0.37 | 11 | polygon_exact |
| کوثر | 15.3 | 0.70 | 9 | 38.2 | 0.70 | 10 | 85.4 | 0.37 | 12 | polygon_exact |
| امین‌حضور | 38.2 | 0.75 | 4 | 100.0 | 0.36 | 1 | - | 0.00 | - | anchor_approx |
| عودلاجان | 23.4 | 0.70 | 5 | 0.0 | 0.36 | 7 | - | 0.00 | - | anchor_approx |

\* Rank is inside the area_basis group only (13 polygon, 7 anchor).
A dash means the data cannot support that score yet.

Raw values for all 36 indicators are in `region12_indicator_matrix.csv`.

## Limits

1. Deprivation is 37% covered and only for the 13 polygon mahalles.
   Unemployment, literacy, housing and old fabric are the missing 63%.
2. The 7 anchor mahalles have no polygon and no population. Their scores
   are partial and not comparable with the 13 polygon mahalles.
3. OSM counts measure mapped services, not service quality or use.
   They are a proxy, not a direct measure of social or cultural status.
4. Weights are expert judgement. Test them with PCA or a Delphi panel
   before using the scores for budget decisions.
5. `c8` is left empty below 5 heritage sites, where the share is unstable.
