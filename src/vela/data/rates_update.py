"""Faiz kararları serileri için değişim noktası hesaplama ve birleştirme (G-124).

Bu modül, günlük faiz verilerini sadece değerin değiştiği günleri içeren
kompakt bir yapıya dönüştürür ve mevcut veri dosyalarına güvenle ekler.
"""

import numpy as np
import pandas as pd

def change_points(daily: pd.Series) -> pd.DataFrame:
    """Günlük faiz serisinden sadece değişim noktalarını (değerin değiştiği ilk günleri) döner.

    - NaN değerleri atar.
    - Değerleri 4 ondalığa yuvarlar.
    - Tarih sırasına göre dizer.
    - İlk geçerli günü ve değerin bir önceki geçerli değerden farklı olduğu günleri seçer.
    - Aynı tarih birden fazla kez bulunuyorsa ValueError verir.
    """
    if daily.index.has_duplicates:
        raise ValueError("Girdi serisinde aynı tarih birden fazla kez bulunuyor.")

    # Temizlik: NaN at, sırala ve yuvarla
    s = daily.dropna().sort_index().round(4)

    if s.empty:
        return pd.DataFrame(columns=["date", "annual_pct"])

    # Değişim noktalarını belirle (bir önceki değerden farklı olanlar)
    # s != s.shift(1) ilk satırı her zaman True yapar (shift(1) NaN olduğu için)
    mask = s != s.shift(1)
    cp_series = s[mask]

    return pd.DataFrame({
        "date": cp_series.index.strftime("%Y-%m-%d"),
        "annual_pct": cp_series.values.astype(float)
    }).reset_index(drop=True)

def midpoint(upper: pd.Series, lower: pd.Series) -> pd.Series:
    """İki serinin (ör. Fed hedef aralığı üst ve alt sınırı) orta noktasını hesaplar.

    Sadece iki serinin de o gün için değeri varsa (ve NaN değilse) hesaplanır.
    """
    common_idx = upper.index.intersection(lower.index)
    res = (upper.loc[common_idx] + lower.loc[common_idx]) / 2.0
    return res.dropna()

def merge_rates(existing: pd.DataFrame, update: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    """Mevcut faiz tablosuna yeni değişim noktalarını ekler.

    existing ve update: 'date' (metin, YYYY-AA-GG) ve 'annual_pct' (float) sütunlarını içerir.
    Dosyadaki satırlar aynen kalır; kaynaktan sadece dosyanın son tarihinden sonraki satırlar eklenir.
    """
    if existing.empty:
        if update.empty:
            return pd.DataFrame(columns=["date", "annual_pct"]), []
        # Seri olarak dönüştürüp change_points çağırıyoruz
        up_s = pd.Series(update["annual_pct"].values, index=pd.to_datetime(update["date"]))
        return change_points(up_s), []

    # Mevcut dosyanın son durumu
    last_row = existing.iloc[-1]
    last_date_str = str(last_row["date"])
    last_val = float(last_row["annual_pct"])

    notes = []
    # Çakışma kontrolü: Kaynağın dosya son tarihindeki değeri (o güne kadarki son satır) farklı mı?
    update_upto = update[update["date"] <= last_date_str]
    if not update_upto.empty:
        source_val = float(update_upto.iloc[-1]["annual_pct"])
        # Gürültüyü (4 ondalıktan fazlası) yok sayarak karşılaştır
        if round(source_val, 4) != round(last_val, 4):
            notes.append(f"Kaynağın {last_date_str} değeri ({source_val:g}) dosyadakinden ({last_val:g}) farklı.")

    # Yeni eklenecek satırlar: Son tarihten sonrakiler
    after_df = update[update["date"] > last_date_str].copy()
    if after_df.empty:
        return existing.copy(), notes

    # Yeni satırlar içinden değişim noktalarını seçmek için son dosya değerini tohum (seed) olarak kullan
    seed_and_after = pd.concat([
        pd.DataFrame({"date": [last_date_str], "annual_pct": [last_val]}),
        after_df
    ])
    
    proc_s = pd.Series(seed_and_after["annual_pct"].values, index=pd.to_datetime(seed_and_after["date"]))
    cp_df = change_points(proc_s)

    # Tohum değerini at (dosya sonrasındaki gerçek değişimleri al)
    actual_new = cp_df[cp_df["date"] > last_date_str]

    result = pd.concat([existing, actual_new], ignore_index=True)
    return result, notes
