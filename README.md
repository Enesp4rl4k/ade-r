# ADE-R

**Keşif sonrası “saldır mı, savun mu?” kararını yazılımla veren motor.**

Drone veya kamera şart değil. Demo tamamen bilgisayarda çalışır.

---

## Ne işe yarar?

Bir bina / bölge temizliği senaryosunda:

- **Düşman** görülürse → saldırı **önerisi** (önce operatör onayı)
- **Dost** da varsa → saldırı **yasak** (dost ateşi riski)
- **Sivil** varsa → koruma modu
- **Kamera görmüyor, WiFi hareket var** → önce savunma, sonra (onaylı) ikinci adım

Bu bir **silah yazılımı değil**. Sadece komutana rapor ve öneri üretir.

---

## 3 komutla dene

```bash
pip install -e .
python scripts/run_demo.py
```

Çıkan dosyalar `outputs/` klasöründe:

- `status.txt` — özet durum
- `map.png` — harita (renkli kutular)
- `tactical.txt` — detaylı plan

Testler:

```bash
python -m unittest discover -s tests -p "test_*.py" -v
```

---

## KARGA ile farkı

| KARGA | ADE-R |
|-------|-------|
| Uçuş + keşif + drone | Sadece karar |
| Büyük proje | Küçük, açık kaynak modül |

---

## Lisans

MIT — ticari / akademik kullanım serbest (sorumluluk kullanıcıda).
