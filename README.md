# Yemek Tarifi & Beslenme Optimizasyonu

Elindeki malzemelere göre tarif öneren, porsiyon başına kalori/protein/
karbonhidrat/yağ hesaplayan bir FastAPI servisi.

## İçindekiler

- `main.py` — FastAPI uygulaması, tüm endpoint'ler
- `semantic_matcher.py` — HuggingFace (sentence-transformers) ile semantik
  malzeme eşleştirme; model yüklenemezse otomatik olarak kural tabanlı
  (exact + substring) eşleştirmeye düşen fallback mekanizması içerir
- `nutrition.py` — tarif başına beslenme hesaplama modülü
- `recipes.json` — 42 Türk/Avrupa tarifi (malzeme, miktar, porsiyon, tarif)
- `nutrition_db.json` — 63 malzeme için 100g başına besin değeri veritabanı
- `requirements.txt` — Python bağımlılıkları
- `Dockerfile`, `docker-compose.yml`, `.dockerignore` — containerization

## Çalıştırma

### Doğrudan (Docker'sız)
```bash
pip install -r requirements.txt
python3 main.py
```
Sunucu `http://localhost:8000` adresinde ayağa kalkar.
İnteraktif dokümantasyon: `http://localhost:8000/docs`

### Docker ile
```bash
docker compose up --build
```
İlk çalıştırmada HuggingFace modeli (~470MB) inecektir; sonraki
çalıştırmalarda `hf-cache` volume'u sayesinde tekrar inmez.

## Ana Endpoint'ler

| Endpoint | Açıklama |
|---|---|
| `POST /suggest` | Malzeme listesi gönder, en uygun tarifleri (beslenme bilgisiyle) al |
| `GET /recipes` | Tüm tariflerin listesi |
| `GET /nutrition/{id}` | Belirli bir tarifin detaylı beslenme dökümü |
| `GET /health` | Semantik model aktif mi, sistem hangi modda çalışıyor |

## Mimari Notlar

- **Hibrit eşleştirme:** exact → substring → semantic (model varsa).
  Öncelik sırası hata riskini azaltır; en güvenilir yöntem önce denenir.
- **Graceful degradation:** Semantik model veya beslenme verisi eksik/
  hatalı olsa bile servis çökmez, eksik olan kısmı raporlayıp devam eder.

## Sıradaki Adımlar (henüz yapılmadı)

- DeepSeek/LLM entegrasyonu ile "eksik malzeme yerine ne koyabilirsin"
  önerisi
- Daha fazla tarif (meze, ekmek/hamur işi kategorileri zayıf)
