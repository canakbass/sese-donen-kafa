# Elle tek tahmin — boş çalışma kâğıdı

Okuma: saha testinin 17. denemesi (2026-12-20 13:30), önden alkış. Kart seri porttan
**yön = ön, tür = alkış** yazdı. Boş kutuları hesap makinesiyle doldur, 3 ondalık yeter.
x, μ, σ, w ve b kartın içindeki sayılar (model.h).

## 1. Ölçekleme: s = (x − μ) / σ

| i | öznitelik | x (kart) | μ | σ | s |
|---|---|---|---|---|---|
| 0 | sure_ms | 150,000 | 258,733 | 224,411 | |
| 1 | seviye_db | 29,295 | 18,129 | 9,188 | |
| 2 | ort_seviye_db | 18,704 | 12,600 | 5,939 | |
| 3 | tepe_faktor | 19,039 | 8,269 | 6,825 | |
| 4 | zcr_hz | 2013,333 | 1534,719 | 295,979 | |
| 5 | ilk_fark_db | -0,171 | 1,575 | 4,938 | |
| 6 | fark_db | -1,478 | 1,155 | 3,805 | |
| 7 | tepe_fark_db | -2,880 | 0,808 | 4,299 | |
| 8 | gecikme_us | -108,389 | -100,310 | 167,459 | |
| 9 | ilinti_egim | -1,338 | -0,345 | 0,780 | |
| 10 | ilinti | 0,695 | 0,787 | 0,142 | |

## 2. Gizli katman, 0. nöron: z = Σ w·s + b , a = max(0, z)

| i | w | s (1. adımdan) | w · s |
|---|---|---|---|
| 0 | -0,011 | | |
| 1 | 0,357 | | |
| 2 | 0,436 | | |
| 3 | 0,628 | | |
| 4 | 0,394 | | |
| 5 | 0,442 | | |
| 6 | 0,026 | | |
| 7 | -0,135 | | |
| 8 | -0,472 | | |
| 9 | -0,560 | | |
| 10 | 0,104 | | |

Σ w·s = ............   b = 0,121
z = ............   a = max(0, z) = ............

## 3. Gizli katman, 3. nöron: z = Σ w·s + b , a = max(0, z)

| i | w | s (1. adımdan) | w · s |
|---|---|---|---|
| 0 | -0,985 | | |
| 1 | -0,297 | | |
| 2 | -0,927 | | |
| 3 | -0,175 | | |
| 4 | 0,007 | | |
| 5 | -1,074 | | |
| 6 | -0,469 | | |
| 7 | 0,174 | | |
| 8 | 0,020 | | |
| 9 | -0,175 | | |
| 10 | 0,863 | | |

Σ w·s = ............   b = -1,356
z = ............   a = max(0, z) = ............

## 4. Çıkış

Kalan 6 nöronu ve çıkış katmanını kart hesapladı. Kartın çıkış puanları: ön 5,137, sağ -4,752, sol -1,251.
En büyük puan hangisi? ............  Kartın kararıyla aynı mı? ............

## 5. Tür: karar ağacı (yalnız tepe_faktor'a bakıyor)

tepe_faktor = 19,039

1. tepe_faktor ≤ 3,888 mi? ............ → hangi dal? ............
2. tepe_faktor ≤ 4,281 mi? ............ → karar: ............

Neden alkışta tepe faktörü büyük, ıslıkta küçük? (bir cümle) ..........................................
