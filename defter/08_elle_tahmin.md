# Elle tek tahmin

Okuma: saha testinin 17. denemesi (2026-12-20 13:30). Önden alkış çaldım.
Kart seri porttan şu kararı yazdı: **yön = ön, tür = alkış**. Aşağıda aynı kararı kâğıtta buluyorum.
Sayıları 3 ondalığa yuvarladım.

## 1. Kartın ölçtüğü 11 sayı ve ölçekleme

Sinir ağı her sayıyı önce ölçekler: s = (x − μ) / σ. μ ve σ eğitim verisinden gelir ve kartın içine sabit olarak yazılıdır.

| i | öznitelik | x (kart) | μ | σ | s = (x − μ)/σ |
|---|---|---|---|---|---|
| 0 | sure_ms | 150,000 | 258,733 | 224,411 | **-0,485** |
| 1 | seviye_db | 29,295 | 18,129 | 9,188 | **1,215** |
| 2 | ort_seviye_db | 18,704 | 12,600 | 5,939 | **1,028** |
| 3 | tepe_faktor | 19,039 | 8,269 | 6,825 | **1,578** |
| 4 | zcr_hz | 2013,333 | 1534,719 | 295,979 | **1,617** |
| 5 | ilk_fark_db | -0,171 | 1,575 | 4,938 | **-0,354** |
| 6 | fark_db | -1,478 | 1,155 | 3,805 | **-0,692** |
| 7 | tepe_fark_db | -2,880 | 0,808 | 4,299 | **-0,858** |
| 8 | gecikme_us | -108,389 | -100,310 | 167,459 | **-0,048** |
| 9 | ilinti_egim | -1,338 | -0,345 | 0,780 | **-1,273** |
| 10 | ilinti | 0,695 | 0,787 | 0,142 | **-0,653** |

## 2. Gizli katman, 0. nöron

z_j = Σ w_ji · x_i + b_j ,  a_j = max(0, z_j)  (x yerine ölçeklenmiş s kullanılır)

| i | w | s | w · s |
|---|---|---|---|
| 0 | -0,011 | -0,485 | 0,005 |
| 1 | 0,357 | 1,215 | 0,434 |
| 2 | 0,436 | 1,028 | 0,448 |
| 3 | 0,628 | 1,578 | 0,991 |
| 4 | 0,394 | 1,617 | 0,637 |
| 5 | 0,442 | -0,354 | -0,156 |
| 6 | 0,026 | -0,692 | -0,018 |
| 7 | -0,135 | -0,858 | 0,116 |
| 8 | -0,472 | -0,048 | 0,023 |
| 9 | -0,560 | -1,273 | 0,713 |
| 10 | 0,104 | -0,653 | -0,068 |

Toplam Σ w·s = 3,125
b = 0,121
z_0 = 3,125 + (0,121) = **3,246**
a_0 = max(0, 3,246) = **3,246**  → nöron çalışıyor

## 3. Gizli katman, 3. nöron

z_j = Σ w_ji · x_i + b_j ,  a_j = max(0, z_j)  (x yerine ölçeklenmiş s kullanılır)

| i | w | s | w · s |
|---|---|---|---|
| 0 | -0,985 | -0,485 | 0,478 |
| 1 | -0,297 | 1,215 | -0,361 |
| 2 | -0,927 | 1,028 | -0,953 |
| 3 | -0,175 | 1,578 | -0,276 |
| 4 | 0,007 | 1,617 | 0,011 |
| 5 | -1,074 | -0,354 | 0,380 |
| 6 | -0,469 | -0,692 | 0,325 |
| 7 | 0,174 | -0,858 | -0,149 |
| 8 | 0,020 | -0,048 | -0,001 |
| 9 | -0,175 | -1,273 | 0,223 |
| 10 | 0,863 | -0,653 | -0,564 |

Toplam Σ w·s = -0,887
b = -1,356
z_3 = -0,887 + (-1,356) = **-2,243**
a_3 = max(0, -2,243) = **0,000**  → ReLU sıfırladı, bu nöron karara katkı vermiyor

## 4. Kalan nöronlar ve çıkış

Diğer 6 nöron aynı yolla hesaplanır (kartın sonucu):
a = [3,245; 1,002; 1,238; 0,000; 0,252; 1,703; 0,000; 3,851]

Çıkış katmanı her yön için bir puan verir: c_k = Σ W2_kj · a_j + B2_k

| yön | puan c |
|---|---|
| ön | **5,137** |
| sağ | -4,752 |
| sol | -1,251 |

En büyük puan **ön** → kart da "ön" dedi. ✔

## 5. Tür: karar ağacı

Ağaç yalnız tepe_faktor'a bakıyor: x₃ = 19,039

1. tepe_faktor ≤ 3,888 mi? 19,039 > 3,888 → **hayır**, sağ dala git
2. tepe_faktor ≤ 4,281 mi? 19,039 > 4,281 → **hayır** → **alkış**

Kart da "alkış" dedi. ✔ Alkış ani bir patlama olduğundan tepesi ortalamasının çok üstündedir (≈19 kat). Islık düz bir ses olduğu için bu oran 3 civarında kalır.
