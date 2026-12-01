"""Atölye (Workshop) fonksiyonları: işlem listesi ve strateji kartları (G-070).

Bu modül, bir stratejinin işlemlerini analiz etmek ve formülle tanımlanan
stratejileri dosya sistemine kaydedip yüklemek için yardımcı fonksiyonlar içerir.
"""

import json
import os
from pathlib import Path
from typing import List, Dict, Optional, Union

import pandas as pd
import numpy as np

from stratlab.indicators.formula import parse_formula

def trade_list(prices: pd.DataFrame, positions: pd.Series) -> pd.DataFrame:
    """Pozisyon serisinden işlem listesi üretir.

    Her işlem bir satırdır. Sütunlar: giris_tarihi, giris_fiyati, cikis_tarihi,
    cikis_fiyati, yon (uzun/kisa), getiri, gun.

    İşlem, pozisyonun 0'dan çıktığı günün kapanışında açılır; 0'a döndüğü
    ya da yön değiştirdiği günün kapanışında kapanır.
    """
    if positions.empty:
        return pd.DataFrame(columns=["giris_tarihi", "giris_fiyati", "cikis_tarihi", "cikis_fiyati", "yon", "getiri", "gun"])

    close = prices["close"]
    trades = []
    active_trade = None
    
    # Pozisyon değerleri: NaN -> 0.0
    pos = positions.fillna(0.0).astype(float)
    
    for i in range(len(pos)):
        current_pos = pos.iloc[i]
        prev_pos = pos.iloc[i-1] if i > 0 else 0.0
        
        # İşlem kapama veya yön değişimi (1 -> -1 gibi)
        if active_trade is not None:
            # Kapama koşulu: pozisyonun 0 olması veya yönün (işaretin) değişmesi
            if current_pos == 0 or np.sign(current_pos) != np.sign(prev_pos):
                active_trade["cikis_tarihi"] = pos.index[i]
                active_trade["cikis_fiyati"] = float(close.iloc[i])
                
                entry_px = active_trade["giris_fiyati"]
                exit_px = active_trade["cikis_fiyati"]
                
                if active_trade["yon"] == "uzun":
                    active_trade["getiri"] = exit_px / entry_px - 1.0
                else:
                    active_trade["getiri"] = 1.0 - exit_px / entry_px
                
                # İşlem günü sayısı (indeksler arasındaki fark)
                entry_idx = pos.index.get_loc(active_trade["giris_tarihi"])
                active_trade["gun"] = i - entry_idx
                
                trades.append(active_trade)
                active_trade = None

        # İşlem açma (0'dan çıkış veya yön değişimi)
        if current_pos != 0 and active_trade is None:
            active_trade = {
                "giris_tarihi": pos.index[i],
                "giris_fiyati": float(close.iloc[i]),
                "cikis_tarihi": pd.NaT,
                "cikis_fiyati": np.nan,
                "yon": "uzun" if current_pos > 0 else "kisa",
                "getiri": 0.0,
                "gun": 0
            }

    # Açık kalan işlem varsa ekle
    if active_trade is not None:
        # Bitme şartı: "getiri ve gun son kapanışla"
        entry_idx = pos.index.get_loc(active_trade["giris_tarihi"])
        last_idx = len(pos) - 1
        active_trade["gun"] = last_idx - entry_idx
        
        entry_px = active_trade["giris_fiyati"]
        last_px = float(close.iloc[last_idx])
        if active_trade["yon"] == "uzun":
            active_trade["getiri"] = last_px / entry_px - 1.0
        else:
            active_trade["getiri"] = 1.0 - last_px / entry_px
            
        trades.append(active_trade)

    df = pd.DataFrame(trades)
    if df.empty:
        return pd.DataFrame(columns=["giris_tarihi", "giris_fiyati", "cikis_tarihi", "cikis_fiyati", "yon", "getiri", "gun"])
        
    return df[["giris_tarihi", "giris_fiyati", "cikis_tarihi", "cikis_fiyati", "yon", "getiri", "gun"]]

def _get_storage_dir(directory: Optional[Union[str, Path]] = None) -> Path:
    if directory:
        return Path(directory)
    env_dir = os.environ.get("STRATLAB_STRATEJI_DIR")
    if env_dir:
        return Path(env_dir)
    return Path("veri/stratejiler")

def save_card(name: str, giris: str, cikis: str, yon: str, hypothesis: str, directory: Optional[Union[str, Path]] = None) -> Path:
    """Strateji kartını JSON olarak kaydeder.

    Ad boşsa veya geçersiz karakter içeriyorsa, yön geçersizse ya da aynı isimde
    kart varsa ValueError fırlatır. Kayıt öncesi formülleri doğrular.
    """
    # Windows'un dosya adında kabul etmediği karakterler de yasak (StratejiLab.exe; Claude incelemesi).
    if not name.strip() or any(c in name for c in '/\\:*?"<>|') or ".." in name:
        raise ValueError("Geçersiz kart adı.")
    if yon not in ("uzun", "kisa"):
        raise ValueError("Geçersiz yön: 'uzun' veya 'kisa' olmalı.")

    dir_path = _get_storage_dir(directory)
    file_path = dir_path / f"{name}.json"

    if file_path.exists():
        raise ValueError(f"Bu isimle bir kart zaten var: {name}")

    # Formül doğrulaması
    try:
        parse_formula(giris)
        parse_formula(cikis)
    except Exception as e:
        raise ValueError(f"Geçersiz formül: {e}")

    dir_path.mkdir(parents=True, exist_ok=True)

    card_data = {
        "name": name,
        "giris": giris,
        "cikis": cikis,
        "yon": yon,
        "hypothesis": hypothesis
    }

    file_path.write_text(json.dumps(card_data, ensure_ascii=False, indent=2), encoding="utf-8")
    return file_path

def load_cards(directory: Optional[Union[str, Path]] = None) -> List[Dict]:
    """Dosya sistemindeki bütün strateji kartlarını yükler.
    """
    dir_path = _get_storage_dir(directory)
    if not dir_path.is_dir():
        return []

    cards = []
    for f in sorted(dir_path.glob("*.json")):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            required = {"name", "giris", "cikis", "yon", "hypothesis"}
            if all(k in data for k in required):
                cards.append(data)
        except (json.JSONDecodeError, OSError):
            continue
    return cards
