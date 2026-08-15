"""
Semantik Eşleştirme Modülü (Adım 2)
------------------------------------
sentence-transformers ile malzemeler arasında anlamsal benzerlik kurar.
Örn: "biber" yazınca "dolmalık biber" veya "domates" yazınca "salça" içeren
tarifleri de yakalayabilir (Adım 1'deki katı string eşleşmesinin aksine).

SAĞLAMLIK PRENSİBİ:
Model yüklenemezse (internet yok, HuggingFace Hub erişilemiyor, disk dolu,
bozuk cache vs.) sistem ÇÖKMEMELİ. Bunun yerine Adım 1'deki kural tabanlı
(Jaccard) eşleştirmeye otomatik olarak düşer ve durumu loglar.
Bu sayede API her koşulda ayakta kalır - "graceful degradation".
"""

import logging
from functools import lru_cache
from typing import List, Optional

import numpy as np

logger = logging.getLogger("semantic_matcher")
logging.basicConfig(level=logging.INFO)

MODEL_NAME = "paraphrase-multilingual-MiniLM-L12-v2"
SIMILARITY_THRESHOLD = 0.55  # Bu eşiğin üstü "eşleşti" sayılır


class SemanticMatcher:
    """
    Semantik eşleştirmeyi kapsülleyen sınıf.
    is_available=False ise çağıran kod (main.py) otomatik olarak
    kural tabanlı yönteme dönmeli.
    """

    def __init__(self):
        self.model = None
        self.is_available = False
        self._load_model()

    def _load_model(self) -> None:
        try:
            from sentence_transformers import SentenceTransformer

            logger.info(f"Model yükleniyor: {MODEL_NAME} ...")
            self.model = SentenceTransformer(MODEL_NAME)
            self.is_available = True
            logger.info("Semantik model başarıyla yüklendi.")
        except Exception as e:
            # Kasıtlı olarak geniş except: network hatası, disk hatası,
            # bozuk model dosyası, eksik kütüphane - hiçbiri servisi
            # çökertmemeli. Sadece fallback moduna geçilir.
            self.is_available = False
            logger.warning(
                f"Semantik model yüklenemedi ({type(e).__name__}: {str(e)[:150]}). "
                f"Sistem kural tabanlı (Jaccard) eşleştirmeye geçiyor."
            )

    @lru_cache(maxsize=2048)
    def _embed_single(self, text: str) -> Optional[tuple]:
        """Tek bir metni embedding'e çevirir, tuple olarak cache'ler (lru_cache hashable ister)."""
        if not self.is_available:
            return None
        try:
            vec = self.model.encode(text, convert_to_numpy=True, show_progress_bar=False)
            return tuple(vec.tolist())
        except Exception as e:
            logger.warning(f"Embedding hatası ('{text}'): {e}")
            return None

    def similarity(self, text_a: str, text_b: str) -> Optional[float]:
        """İki metin arasında kosinüs benzerliği. Hata durumunda None döner."""
        vec_a = self._embed_single(text_a)
        vec_b = self._embed_single(text_b)
        if vec_a is None or vec_b is None:
            return None

        a = np.array(vec_a)
        b = np.array(vec_b)
        denom = np.linalg.norm(a) * np.linalg.norm(b)
        if denom == 0:
            return 0.0
        return float(np.dot(a, b) / denom)

    def best_match(self, query: str, candidates: List[str]) -> Optional[tuple]:
        """
        query'e en çok benzeyen candidate'ı döner: (candidate, score) ya da None.
        Hata durumunda None döner - çağıran kod fallback yapmalı.
        """
        if not self.is_available or not candidates:
            return None

        best_candidate = None
        best_score = -1.0
        for c in candidates:
            score = self.similarity(query, c)
            if score is None:
                return None  # Herhangi bir embedding hatasında güvenli çık
            if score > best_score:
                best_score = score
                best_candidate = c

        return (best_candidate, best_score)


# Modülü tek instance olarak paylaş (model tekrar tekrar yüklenmesin)
_matcher_instance: Optional[SemanticMatcher] = None


def get_matcher() -> SemanticMatcher:
    global _matcher_instance
    if _matcher_instance is None:
        _matcher_instance = SemanticMatcher()
    return _matcher_instance
