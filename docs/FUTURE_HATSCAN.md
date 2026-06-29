# Planlanan: Hatscan (elektrik hattı / direk denetimi)

Ayrı açık kaynak depo olarak planlanıyor: **hatscan** veya **direk-ai**.

## Problem

- Elektrik iletim/dağıtım hatlarında direk eğimi, izolatör hasarı, iletken kopması / sarkması
- Manuel veya helikopter denetimi pahalı ve yavaş
- Drone veya sabit kamera görüntüsünden **otomatik anomali raporu**

## Yazılım-only MVP (donanım şart değil)

1. Kayıtlı drone/helikopter görüntüsü veya sokak seviyesi foto
2. YOLO / segmentasyon: direk, izolatör, iletken
3. Geometri: iletken açısı, direk dikey sapma, kopuk tel tespiti
4. Çıktı: `report.json` + işaretli görüntü (GIS koordinatı opsiyonel)

## Teknoloji taslağı

| Katman | Araç |
|--------|------|
| Tespit | YOLOv8 / RT-DETR (özel veri seti) |
| Çizgi analizi | OpenCV Hough / iletken segmentasyonu |
| Rapor | PDF/JSON + harita pini |
| Edge | TensorRT (ileride) |

## Veri

- Açık veri: insulator/pole dataset araştırması
- Sentetik: Blender/Unity ile tel sarkması simülasyonu

## KARGA / ADE-R ile ilişki

- **ADE-R**: taktik karar (savunma) — ayrı domain
- **Hatscan**: altyapı bakımı (enerji) — tamamen ayrı repo

Repo oluşturulunca bu dosya oraya taşınacak.
