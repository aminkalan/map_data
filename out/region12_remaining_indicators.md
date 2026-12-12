# داده‌ها و شاخص‌های باقی‌ماندهٔ محله‌های منطقهٔ ۱۲ تهران

منبع تحلیل: مخزن `kimikianfar9999/map_data` (اسکریپت‌های `09_*` تا `26_*`).
مقایسه با خط لولهٔ فعلی منطقهٔ ۱۲ (`09_extract12.py` … `12_extra12.py` + `wikidata12.py`).

## ۰. وضعیت فعلی (قبلاً انجام شده)
- POIهای OSM + Overture (۹۸۰) + ویکی‌داده (۴۰۸)، گروه‌ها/دسته‌ها، نام فارسی
- خیابان‌ها (`region12_streets.csv`)
- ساختمان‌ها (`region12_buildings.csv`) و نقاط آدرس (`region12_addresses.csv`)
- محله‌های OSM (۱۳ چندضلعی) + ۷ محلهٔ تاریخی (anchor/radius)
- ۶ ناحیهٔ شهرداری (zone)
- پروفایل محله (`region12_neighborhood_profile.csv`)
- پلیگون‌های Overture microhood/macrohood (`محدوده Overture`)
- ثبت ملی/مقاله/تصویر ویکی‌داده در CSV/Excel/نقشه
- نقشه، Excel (۲۶ برگه)، گزارش HTML/MD

## ۱. دادهٔ پایهٔ خام که باید موجود باشد (بررسی)
| داده | فایل | وضعیت |
|---|---|---|
| قطعه‌های ساختمان | `data/d12/buildings.jsonl` | موجود |
| نقاط آدرس | `data/d12/addresses.jsonl` | موجود |
| معابر | `data/d12/raw_roads.jsonl` | موجود |
| چندضلعی محله/ناحیه | `data/d12/neighborhoods.json`, `zones.json` | موجود |
| گره‌های place | `data/d12/place_nodes.json` | موجود |
| گره‌های بزرگ‌مقیاس (بستن حلقه) | `data/d12/node_coords_big*.pkl` | **نبود** (در صورت نیاز برای چندضلعی‌ها) |
| چندضلعی‌های Overture divisions | `data/d12/extra/overture_divisions.geojson` | موجود |

## ۲. شاخص‌های مبتنی بر محله که باید محاسبه و اضافه شوند
هر مورد: اسکریپت مرجع در مخزن، خروجی‌های لازم، وابستگی.

### ۲.۱ ساختمان‌ها و نقاط آدرس (مرجع: `09_buildings_17.py`)
- **خروجی‌ها:** `region12_buildings.geojson`, `region12_addresses.geojson`
- **شاخص‌ها:** تعداد ساختمان، با نام، با آدرس، با تعداد طبقه، مساحت کل پی، میانهٔ مساحت، تعداد نقاط آدرس، نقاط آدرس با خیابان
- **وضعیت:** CSV موجود؛ GeoJSON و آمار JSON **نبود**

### ۲.۲ دسترسی خط‌مستقیم (مرجع: `10_access_17.py`)
- **خروجی:** `region12_access.csv`, `access.json`
- **شاخص‌ها (به ازای هر محله/ناحیه):** تعداد مدرسه/داروخانه/پارک/نانوایی؛ درصد مساحت در ۴۰۰ م و ۸۰۰ م؛ `any_pct_400`, `any_pct_800`
- **وابستگی:** POI + چندضلعی محله

### ۲.۳ شبکهٔ پیاده (مرجع: `11_walk_17.py`)
- **خروجی:** `region12_walk.geojson`, `walk_stats.json`, `region12_addresses.geojson` (با فاصله تا نزدیک‌ترین ساختمان و `has_building`)
- **شاخص‌ها:** طول پیاده‌رو (کل و به تفکیک نوع)، طول به ازای هر محله، تعداد ساختمان بدون محله، نقاط آدرس با/بدون ساختمان، درصد نقاط آدرس بدون ساختمان
- **وابستگی:** معابر خام

### ۲.۴ حرارت خدمات (مرجع: `12_heat_17.py`)
- **خروجی:** `region12_heat.geojson`, `heat_stats.json`
- **شاخص‌ها:** شبکهٔ ۲۰۰ متری با شمار خدمات، کل POI، در هر کیلومترمربع، گروه برتر؛ ردهٔ رنگی؛ سلول‌های خالی؛ به تفکیک محله
- **وابستگی:** POI

### ۲.۵ شکاف خدمات (مرجع: `13_gap_17.py`)
- **خروجی:** `region12_gap.csv`, `gap_stats.json`
- **شاخص‌ها:** مساحت، خدمات، خدمات/کیلومترمربع، شمار و درصد پوشش ۴۰۰ م، انواع/گروه‌های صفر، `gap_score`، سلول‌های سرد (q25)
- **وابستگی:** access + heat + POI

### ۲.۶ جمعیت و خدمات به ازای هر نفر (مرجع: `14_percapita_17.py`)
- **خروجی:** `region12_population.csv`, `region12_percapita.csv`, `percapita_stats.json`
- **شاخص‌ها:** جمعیت، تراکم جمعیت، خدمات، خدمات/۱۰۰۰ نفر، مدرسه/داروخانه/پارک/نانوایی به ازای ۱۰۰۰ نفر، خدمات/۱۰۰۰ به تفکیک گروه
- **وابستگی:** **جمعیت محله‌های منطقهٔ ۱۲** (منبع ایرانی: data.tehran.ir) — **بلوکه**

### ۲.۷ شاخص walkability (مرجع: `15_walkability_17.py`)
- **خروجی:** `region12_walkability.csv`, `walkability_stats.json`
- **شاخص‌ها:** طول پیاده‌رو/کیلومترمربع، تقاطع‌ها، تقاطع/کیلومترمربع، نزدیکی خدمات، نرم‌سازی min-max، `walkability_index` (۰٫۴/۰٫۳/۰٫۳)
- **وابستگی:** walk + access

### ۲.۸ کریدورهای تجاری (مرجع: `16_corridors_17.py`)
- **خروجی:** `region12_corridors.geojson`, `region12_corridors.csv`, `corridor_stats.json`
- **شاخص‌ها:** کریدورهای خیابان‌های اصلی با تجمع ≥۴ خدمت در ۵۰ م، طول، شمار خدمات، خدمات/۱۰۰ م، محله
- **وابستگی:** POI + معابر خام

### ۲.۹ تراکم ساختمان (مرجع: `17_building_density_17.py`)
- **خروجی:** `region12_building_density.csv`, `building_density_stats.json`
- **شاخص‌ها:** شمار ساختمان، مساحت پی، درصد پوشش، میانگین پی، پی/نفر، زیربنای تخمینی، ساختمان‌های با تعداد طبقه
- **وابستگی:** ساختمان‌های خام + جمعیت

### ۲.۱۰ مرکزیت شبکهٔ پیاده (مرجع: `18_walk_centrality_17.py`)
- **خروجی:** `region12_walk_centrality.geojson`, `region12_walk_centrality.csv`, `walk_centrality_stats.json`
- **شاخص‌ها:** betweenness گره‌های گراف پیاده (گلوگاه‌ها)، به تفکیک محله (تعداد یال، میانگین، بیشینه)
- **وابستگی:** walk

### ۲.۱۱ فضای سبز به ازای هر نفر (مرجع: `19_green_percapita_17.py`)
- **خروجی:** `region12_green_percapita.csv`, `green_stats.json`
- **شاخص‌ها:** مساحت فضای سبز (مترمربع/هکتار)، مترمربع/نفر، شمار سایت، سایت/۱۰۰۰ نفر، به تفکیک محله
- **وابستگی:** معابر/روابط خام (leisure/landuse سبز) + جمعیت

### ۲.۱۲ اعتبارسنجی فضای سبز (مرجع: `20_green_validation_17.py`)
- **خروجی:** `region12_green_validation.csv`, `green_validation.json`
- **شاخص‌ها:** مقایسهٔ OSM با ارقام شهرداری (مساحت، شمار پارک، جمعیت، مترمربع/نفر)، درصد پوشش OSM
- **وابستگی:** فضای سبز + **ارقام شهرداری منطقهٔ ۱۲** (پارک‌ها/مساحت) — **بلوکه**

### ۲.۱۳ عدالت دسترسی (مرجع: `21_equity_17.py`)
- **خروجی:** `region12_equity.csv`, `equity_stats.json`
- **شاخص‌ها:** سهم جمعیت، سهم خدمات، خدمات/۱۰۰۰، پوشش ۴۰۰/۸۰۰، ایزوکرون ۵ دقیقه، کمبود پوشش، کمبود per capita، `priority_score`، `services_to_median`، ضریب جینی
- **وابستگی:** percapita + access + isochrone

### ۲.۱۴ ایزوکرون شبکه (مرجع: `22_isochrone_17.py`)
- **خروجی:** `region12_isochrones.geojson`, `region12_isochrone_areas.csv`, `isochrone_stats.json`
- **شاخص‌ها:** گراف معابر قابل پیاده‌روی، دایکسترا چندمبدأ، پوشش ۵/۱۰/۱۵ دقیقه (۴۰۰/۸۰۰/۱۲۰۰ م) برای مدرسه/داروخانه/پارک/نانوایی و «همهٔ خدمات»، درصد پوشش هر محله
- **وابستگی:** معابر خام + POI

### ۲.۱۵ جمعیت در سطح ساختمان (مرجع: `23_building_population_17.py`)
- **خروجی:** `region12_building_population.geojson`, `region12_building_population.csv`, `region12_building_population_neighbourhoods.csv`, `building_population_stats.json`
- **شاخص‌ها:** توزیع جمعیت محله روی قطعه‌های مسکونی (زیربنا × طبقات ÷ ۳۰، سقف ۴۰۰ نفر)، پوشش پی، جمعیت توزیع‌نشده، باند جمعیت
- **وابستگی:** ساختمان‌ها + جمعیت محله

### ۲.۱۶ دسترسی حمل‌ونقل عمومی (مرجع: `24_transit_access_17.py`)
- **خروجی:** `region12_transit_stops.geojson`, `region12_transit_access.csv`, `transit_stats.json`
- **شاخص‌ها:** شمار ایستگاه اتوبوس، ایستگاه/۱۰۰۰ نفر، ایستگاه/کیلومترمربع، درصد مساحت در ۳۰۰/۵۰۰ م، ایستگاه با نام/سایه‌بان، دسترسی ترکیبی (خدمت یا ایستگاه در ۴۰۰ م)
- **وابستگی:** گره‌های خام (highway=bus_stop و public_transport) + POI + جمعیت

### ۲.۱۷ کامل‌بودن داده (مرجع: `25_data_completeness_17.py`)
- **خروجی:** `region12_completeness.csv`, `region12_contact_gaps.csv`, `completeness_stats.json`
- **شاخص‌ها:** درصد POI با تلفن/ساعت کاری/وبگاه/نام (به تفکیک گروه و محله)، فهرست خدمات کلیدی بدون تلفن/ساعت/نام، شمارش به تفکیک فیلد و گروه
- **وابستگی:** POI

### ۲.۱۸ کیفیت شبکهٔ معابر (مرجع: `26_network_quality_17.py`)
- **خروجی:** `region12_network_quality.csv`, `network_quality_stats.json`
- **شاخص‌ها:** گراف معابر (گره/یال)، مولفه‌ها، بزرگ‌ترین مولفه، cycle rank، میانگین درجه، طول معابر، بن‌بست‌ها (شمار، درصد گره، درصد طول، /کیلومترمربع)، معابر بی‌نام (درصد)، به تفکیک محله
- **وابستگی:** معابر خام + چندضلعی محله

## ۳. خروجی‌های ترکیبی که باید به‌روز شوند
- **نقشهٔ HTML:** لایه‌های جدید (ساختمان، پیاده‌رو، حرارت، کریدور، ایزوکرون، ایستگاه اتوبوس، مرکزیت، شکاف/جمعیت/عدالت، فضای سبز) + checkbox
- **Excel:** برگه‌های access، walk، heat (خلاصه)، gap، percapita، walkability، corridors، building_density، walk_centrality، green، equity، isochrone (خلاصه)، transit، completeness، network_quality
- **گزارش HTML/MD:** بخش‌های جدید برای هر شاخص

## ۴. داده‌های بیرونی مورد نیاز (بلوکه/در انتظار)
| داده | مصرف | وضعیت |
|---|---|---|
| جمعیت محله‌های منطقهٔ ۱۲ (data.tehran.ir، ~۱۳۹۵) | percapita, equity, building_population, green, transit, building_density | بلوکه — نیاز به دانلود از داخل ایران |
| فضای سبز شهرداری منطقهٔ ۱۲ (پارک‌ها/مساحت) | green_validation | بلوکه |
| چندضلعی ۷ محلهٔ تاریخی | تکمیل official_neighborhoods | بلوکه |
| Google Places API (اختیاری) | امتیاز/نظر | نیاز به کلید API |

## ۵. ترتیب پیشنهادی اجرا (وابستگی)
1. جمعیت محلات (بیرونی)
2. access (POI + چندضلعی)
3. walk (معابر)
4. heat (POI)
5. gap (access + heat + POI)
6. percapita (جمعیت + access)
7. walkability (walk + access)
8. corridors (POI + معابر)
9. building_density (ساختمان + جمعیت)
10. walk_centrality (walk)
11. green (معابر/روابط + جمعیت)
12. green_validation (green + شهرداری)
13. isochrone (معابر + POI)
14. equity (isochrone + percapita + access)
15. building_population (ساختمان + جمعیت)
16. transit_access (گره‌ها + POI + جمعیت)
17. completeness (POI)
18. network_quality (معابر + چندضلعی)

## ۶. نکتهٔ مقیاس
اسکریپت‌های مرجع برای منطقهٔ ۱۷ نوشته شده‌اند؛ برای منطقهٔ ۱۲ باید مسیرهای فایل (`region17_` → `region12_`, `areas_17` → `neighborhoods.json`/`zones.json`), نام محلات (۲۰ محلهٔ رسمی) و پارامترهای جمعیت/شهرداری تطبیق داده شوند. جمعیت محلات منطقهٔ ۱۲ در مخزن موجود نیست و باید از منبع ایرانی گرفته شود.