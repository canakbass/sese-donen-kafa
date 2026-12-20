# Telefon kayıt protokolü (Adım 1 — Phyphox keşfi)

Araç: Phyphox özel deneyi "Ses Olaylari v2" (phyphox/ses_olaylari_v2.phyphox).
Her ~70 ms'lik döngüde, önceki döngüden beri gelen sesin TAMAMI üzerinden:
rms, tepe, sıfır geçiş sayısı; son 2048 örnek (42,7 ms) üzerinden FFT zirve frekansı.
Doğrulama (9 Aralık 2026, test2): toplam örnek / (süre × 48 kHz) = 1,002 → boşluksuz;
5 alkış + 5 ıslığın 10'u da yakalandı.

## Düzenek
- Sessiz oda; tüm oturumlar aynı odada, aynı gün.
- Telefon masada, ekran yukarı, ÜST kenarı "ön" işaretine bakıyor. Oturumlar arasında telefon kımıldamaz.
- Yerde/masada kâğıt bantla 3 işaret, telefona 1 m uzaklıkta:
  - ÖN: telefonun üst kenarının tam karşısı
  - SOL: telefonun sol yanı (90°)
  - SAĞ: telefonun sağ yanı (90°)
- Ses kaynağı işaretin üzerinde, hep aynı duruşta (ayakta, eller göğüs hizasında; ıslıkta yüz telefona dönük).
- Bant işaretleri Arduino kayıtlarına kadar kalır: kafa aynı noktaya konacak.

## Oturumlar (bu sırayla)
| # | Yön | Ses | Olay |
|---|-----|-----|------|
| 1 | sol | alkış | 20 |
| 2 | sol | ıslık | 20 |
| 3 | sağ | alkış | 20 |
| 4 | sağ | ıslık | 20 |
| 5 | ön  | alkış | 20 |
| 6 | ön  | ıslık | 20 |

Her oturum: başlat → 2 s sessizlik → 20 olay (aralarında ~2 s; ıslık ~0,5–1 s) → 2 s sessizlik → durdur → CSV (Comma, decimal point) dışa aktar.
Doğal çeşitlilik serbest (alkış şiddeti, ıslık uzunluğu biraz değişebilir). Bir oturum bozulursa baştan alınır ve not edilir.

Sınıf başına olay: yön 40, tür 60 (yönerge alt sınırı 30).
Dosyalar zaman damgası sırasıyla oturum 1–6'ya eşlenir.

## Gerçekleşen kayıt (12 Aralık 2026, 08:20–08:29)
| Oturum | Phyphox dosyası | Bulunan olay |
|---|---|---|
| 1_sol_alkis | 2026-12-12 08-20-40 | 20 |
| 2_sol_islik | 2026-12-12 08-22-15 | 19 (oturum 49,7 s'de duraklatılıp 3 s daha sürdü) |
| 3_sag_alkis | 2026-12-12 08-23-36 | 20 |
| 4_sag_islik | 2026-12-12 08-24-51 | 18 |
| 5_on_alkis  | 2026-12-12 08-25-48 | 20 |
| 6_on_islik  | 2026-12-12 08-28-18 | 23 |

Toplam 120 olay. Yön: sol 39, sağ 38, ön 43. Tür: alkış 60, ıslık 60.
Islık oturumlarındaki 19/18/23, bölünme ya da birleşme değil: olaylar arası süre 1,2–3,8 s,
her olay tek ve düzgün; sayım kayıt sırasında farklı tutulmuş. Olay ayırma: kod/telefon_olaylar.py.
