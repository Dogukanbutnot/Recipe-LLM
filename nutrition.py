"""
Beslenme Hesaplama Modülü (Adım 3)
------------------------------------
Bir tarifin ingredient_amounts (gram) ve nutrition_db.json (100g başına
değerler) verilerini kullanarak toplam ve porsiyon başına besin değerini
hesaplar.

SAĞLAMLIK PRENSİBİ (Adım 2'deki fallback felsefesiyle tutarlı):
- nutrition_db'de olmayan bir malzeme varsa sistem çökmez; o malzemeyi
  'missing_data' listesine ekler ve hesaba katmadan devam eder.
- 'servings' veya 'ingredient_amounts' alanı olmayan (henüz miktar
  eklenmemiş) bir tarif için None döner - çağıran kod bunu nazikçe
  ele almalı (örn. "beslenme verisi henüz mevcut değil" mesajı).
"""

import json
import logging
from pathlib import Path
from typing import Dict, List, Optional

logger = logging.getLogger("nutrition")

NUTRITION_DB_PATH = Path(__file__).parent / "nutrition_db.json"

with open(NUTRITION_DB_PATH, "r", encoding="utf-8") as f:
    _NUTRITION_DB = json.load(f)
    _NUTRITION_DB.pop("_meta", None)


def get_ingredient_nutrition(name: str) -> Optional[Dict[str, float]]:
    """100g başına besin değerlerini döner. Bulunamazsa None (fallback için)."""
    return _NUTRITION_DB.get(name)


def compute_recipe_nutrition(recipe: dict) -> Optional[dict]:
    """
    Bir tarif dict'i alır (recipes.json formatında), toplam ve porsiyon
    başına besin değerlerini hesaplar.

    Dönüş None ise: tarifte henüz miktar bilgisi (ingredient_amounts/servings)
    tanımlanmamış demektir.
    """
    amounts = recipe.get("ingredient_amounts")
    servings = recipe.get("servings")

    if not amounts or not servings:
        logger.info(f"id={recipe.get('id')} için miktar/porsiyon verisi yok, beslenme hesaplanamıyor.")
        return None

    total = {"kcal": 0.0, "protein_g": 0.0, "carbs_g": 0.0, "fat_g": 0.0}
    missing_data: List[str] = []

    for item in amounts:
        name = item["name"]
        grams = item["amount_g"]

        nutrition = get_ingredient_nutrition(name)
        if nutrition is None:
            missing_data.append(name)
            continue  # Bu malzemeyi atla, sistemi çökertme

        factor = grams / 100.0
        total["kcal"] += nutrition["kcal"] * factor
        total["protein_g"] += nutrition["protein_g"] * factor
        total["carbs_g"] += nutrition["carbs_g"] * factor
        total["fat_g"] += nutrition["fat_g"] * factor

    per_serving = {k: round(v / servings, 1) for k, v in total.items()}
    total_rounded = {k: round(v, 1) for k, v in total.items()}

    return {
        "servings": servings,
        "total": total_rounded,
        "per_serving": per_serving,
        "missing_data": missing_data,  # boşsa hesap %100 güvenilir demektir
    }
