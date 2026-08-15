"""
Yemek Tarifi & Beslenme Optimizasyonu - Adım 3
Adım 2'deki hibrit eşleştirmeye ek olarak BESLENME/KALORİ hesaplaması eklendi.
Her tarifin gram cinsinden malzeme miktarları (ingredient_amounts) ve
100g başına besin değerleri (nutrition_db.json) kullanılarak porsiyon
başına kalori/protein/karbonhidrat/yağ hesaplanır.

Aynı sağlamlık felsefesi burada da geçerli: besin verisi eksikse
(bkz. nutrition.py) sistem çökmez, eksik veriyi raporlayıp devam eder.
"""

import json
from pathlib import Path
from typing import List, Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from semantic_matcher import get_matcher, SIMILARITY_THRESHOLD
from nutrition import compute_recipe_nutrition

app = FastAPI(
    title="Yemek Tarifi Öneri Sistemi",
    description="Elindeki malzemelere göre tarif önerir",
    version="0.3.0",
)

# Model uygulama başlarken bir kez yüklenir (her istekte değil)
matcher = get_matcher()

# --- Veri yükleme ---
RECIPES_PATH = Path(__file__).parent / "recipes.json"

with open(RECIPES_PATH, "r", encoding="utf-8") as f:
    RECIPES = json.load(f)


# --- Şemalar ---
class IngredientRequest(BaseModel):
    ingredients: List[str] = Field(
        ..., description="Kullanıcının elindeki malzemeler", min_length=1
    )
    top_k: int = Field(default=3, ge=1, le=10, description="Kaç tarif önerilsin")


class NutritionSummary(BaseModel):
    servings: int
    total: dict
    per_serving: dict
    missing_data: List[str] = Field(
        default_factory=list,
        description="Besin veritabanında bulunamayan malzemeler (varsa hesap kısmi doğrudur)",
    )


class RecipeMatch(BaseModel):
    id: int
    name: str
    match_score: float
    matched_ingredients: List[str]
    missing_ingredients: List[str]
    prep_time_minutes: int
    instructions: str
    nutrition: Optional[NutritionSummary] = None


class RecipeSuggestionResponse(BaseModel):
    suggestions: List[RecipeMatch]


# --- Eşleştirme mantığı ---
def normalize(text: str) -> str:
    """Türkçe karakter ve büyük/küçük harf normalizasyonu (basit)."""
    replacements = {
        "İ": "i", "I": "ı", "Ğ": "ğ", "Ü": "ü", "Ş": "ş", "Ö": "ö", "Ç": "ç",
    }
    for src, tgt in replacements.items():
        text = text.replace(src, tgt)
    return text.strip().lower()


def ingredient_matches(user_ing: str, recipe_ing: str) -> tuple:
    """
    Bir kullanıcı malzemesi ile bir tarif malzemesi eşleşiyor mu?
    Dönüş: (eşleşti_mi: bool, yöntem: str)
    Öncelik sırası - en güvenilirden en riskliye:
      1. exact  : tam string eşleşmesi
      2. substr : biri diğerini içeriyor (örn. "biber" in "dolmalık biber")
      3. semantic: model varsa kosinüs benzerliği eşik üstü
    """
    if user_ing == recipe_ing:
        return True, "exact"

    if user_ing in recipe_ing or recipe_ing in user_ing:
        return True, "substring"

    if matcher.is_available:
        score = matcher.similarity(user_ing, recipe_ing)
        if score is not None and score >= SIMILARITY_THRESHOLD:
            return True, f"semantic ({score:.2f})"

    return False, ""


def find_matching_recipes(user_ingredients: List[str], top_k: int) -> List[RecipeMatch]:
    user_set = {normalize(i) for i in user_ingredients}
    scored = []

    for recipe in RECIPES:
        recipe_set = {normalize(i) for i in recipe["ingredients"]}

        matched = []
        missing = []
        for recipe_ing in recipe_set:
            found = False
            for user_ing in user_set:
                is_match, _method = ingredient_matches(user_ing, recipe_ing)
                if is_match:
                    found = True
                    break
            if found:
                matched.append(recipe_ing)
            else:
                missing.append(recipe_ing)

        # Skor: tarifin ne kadarının elde olduğu (kapsama oranı)
        score = len(matched) / len(recipe_set) if recipe_set else 0.0

        nutrition_data = compute_recipe_nutrition(recipe)
        nutrition_summary = NutritionSummary(**nutrition_data) if nutrition_data else None

        scored.append(
            RecipeMatch(
                id=recipe["id"],
                name=recipe["name"],
                match_score=round(score, 3),
                matched_ingredients=sorted(matched),
                missing_ingredients=sorted(missing),
                prep_time_minutes=recipe["prep_time_minutes"],
                instructions=recipe["instructions"],
                nutrition=nutrition_summary,
            )
        )

    scored.sort(key=lambda r: r.match_score, reverse=True)
    return scored[:top_k]


# --- Endpoint'ler ---
@app.get("/")
def root():
    return {"status": "ok", "message": "Yemek Tarifi Öneri Sistemi çalışıyor"}


@app.get("/health")
def health():
    """Sistemin hangi modda çalıştığını gösterir - debugging için önemli."""
    return {
        "status": "ok",
        "semantic_matching_available": matcher.is_available,
        "mode": "hybrid (exact + substring + semantic)" if matcher.is_available
                else "fallback (exact + substring only)",
    }


@app.get("/recipes")
def list_recipes():
    return {"count": len(RECIPES), "recipes": [{"id": r["id"], "name": r["name"]} for r in RECIPES]}


@app.get("/nutrition/{recipe_id}")
def get_recipe_nutrition(recipe_id: int):
    recipe = next((r for r in RECIPES if r["id"] == recipe_id), None)
    if recipe is None:
        raise HTTPException(status_code=404, detail=f"id={recipe_id} bulunamadı")

    nutrition_data = compute_recipe_nutrition(recipe)
    if nutrition_data is None:
        raise HTTPException(
            status_code=422,
            detail=f"'{recipe['name']}' için henüz miktar/porsiyon verisi tanımlı değil",
        )

    return {
        "id": recipe["id"],
        "name": recipe["name"],
        **nutrition_data,
    }


@app.post("/suggest", response_model=RecipeSuggestionResponse)
def suggest_recipes(request: IngredientRequest):
    if not request.ingredients:
        raise HTTPException(status_code=400, detail="En az bir malzeme girmelisiniz")

    matches = find_matching_recipes(request.ingredients, request.top_k)
    return RecipeSuggestionResponse(suggestions=matches)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
