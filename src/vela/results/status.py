"""Strateji pozisyon durumu ve özet istatistikleri modülü (G-125).

Bu modül, strateji sonuçlarını (pozisyon serisi ve fiyat serisi) analiz ederek 
mevcut durumu, değişim zamanını ve girişten bu yana getiriyi hesaplar.
"""

from typing import Any
import pandas as pd
import numpy as np

def position_status(positions: pd.Series, close: pd.Series) -> dict[str, Any]:
    """Pozisyon ve fiyat serisinden güncel durumu hesaplar."""
    if positions.empty or close.empty:
        raise ValueError("Veri serisi boş olamaz.")
    
    if not positions.index.equals(close.index):
        raise ValueError("Pozisyon ve fiyat serilerinin tarih indeksleri aynı olmalıdır.")
    
    # Geçerli değer kontrolü
    unique_vals = positions.unique()
    for val in unique_vals:
        if val not in [1, 0, -1, 1.0, 0.0, -1.0]:
            raise ValueError("Geçersiz pozisyon değeri.")

    last_idx = len(positions) - 1
    last_val = float(positions.iloc[last_idx])
    
    state_map = {1.0: "uzun", -1.0: "kisa", 0.0: "nakit"}
    state = state_map[last_val]
    
    # Değişim noktalarını bul
    # Sondan geriye doğru bakarak son değerden farklı olan ilk indeksi bulalım
    pos_values = positions.values.astype(float)
    last_change_idx = 0
    for i in range(len(pos_values) - 1, -1, -1):
        if pos_values[i] != last_val:
            last_change_idx = i + 1
            break
            
    since_date = positions.index[last_change_idx]
    bars = int(len(positions) - last_change_idx)
    
    previous_state = None
    if last_change_idx > 0:
        prev_val = float(pos_values[last_change_idx - 1])
        previous_state = state_map[prev_val]
        
    changed_today = False
    if len(positions) > 1:
        changed_today = bool(pos_values[-1] != pos_values[-2])
        
    last_date = str(positions.index[-1].strftime("%Y-%m-%d"))
    since_str = str(since_date.strftime("%Y-%m-%d"))
    
    entry_price = None
    change = None
    
    if state != "nakit":
        e_price = close.iloc[last_change_idx]
        l_price = close.iloc[-1]
        
        if not pd.isna(e_price) and not pd.isna(l_price):
            entry_price = float(e_price)
            raw_change = float(l_price / e_price - 1)
            change = float(raw_change if last_val == 1.0 else -raw_change)
            
    return {
        "state": state,
        "since": since_str,
        "bars": bars,
        "previous_state": previous_state,
        "changed_today": changed_today,
        "last_date": last_date,
        "entry_price": entry_price,
        "change": change
    }

def summarize(rows: list[dict]) -> dict[str, int]:
    """Birden fazla sembolün durumlarından özet sayılar çıkarır."""
    summary = {"uzun": 0, "kisa": 0, "nakit": 0, "changed_today": 0, "errors": 0}
    
    for row in rows:
        status = row.get("status")
        if status is None:
            summary["errors"] += 1
            continue
            
        state = status.get("state")
        if state in summary:
            summary[state] += 1
            
        if status.get("changed_today"):
            summary["changed_today"] += 1
            
    return summary
