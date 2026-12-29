"""Safe ML strategy prediction interface with validation and rule-based fallback.

NOTE: ML prediction is NOT enabled as the default production strategy in DynaCompress.
Use this module explicitly for offline evaluation and guarded opt-in experiments.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..strategy import VALID_CODECS, CompressionPlan, choose_strategy

FEATURE_SCHEMA: tuple[str, ...] = (
    "file_size",
    "shannon_entropy",
    "sample_entropy",
    "text_ratio",
    "printable_ratio",
    "newline_frequency",
    "unique_byte_count",
    "byte_dist_max_freq",
    "byte_dist_std",
    "repetition_score",
    "chunk_count",
    "chunk_entropy_mean",
    "chunk_entropy_std",
    "chunk_entropy_min",
    "chunk_entropy_max",
    "alpha_ratio",
    "digit_ratio",
    "whitespace_ratio",
    "punctuation_ratio",
    "null_byte_ratio",
    "is_likely_text",
    "avg_line_length",
    "bigram_unique_ratio",
    "byte_entropy_ratio_to_max",
)

CODEC_LEVEL_BOUNDS: dict[str, tuple[int, int]] = {
    "zstd": (1, 22),
    "gzip": (0, 9),
    "bz2": (1, 9),
    "lzma": (0, 9),
    "brotli": (0, 11),
    "store": (0, 0),
}


@dataclass(frozen=True)
class StrategyPrediction:
    """Validated strategy recommendation with provenance and fallback flag."""

    codec: str
    level: int
    confidence: float
    used_fallback: bool
    source: str
    reason: str


def extract_feature_vector(features: dict[str, Any]) -> list[float]:
    """Convert a feature dict into an ordered numeric vector matching FEATURE_SCHEMA."""
    vec: list[float] = []
    for name in FEATURE_SCHEMA:
        if name not in features:
            raise ValueError(f"Missing required ML input feature: '{name}'.")
        val = features[name]
        if isinstance(val, bool):
            vec.append(1.0 if val else 0.0)
        elif isinstance(val, str) and val.lower() in {"true", "false"}:
            vec.append(1.0 if val.lower() == "true" else 0.0)
        elif val is None or val == "":
            vec.append(0.0)
        else:
            vec.append(float(val))
    return vec


def parse_strategy_label(label: str) -> tuple[str, int] | None:
    """Parse a `<codec>:<level>` label and validate against supported bounds."""
    if not isinstance(label, str) or ":" not in label:
        return None
    codec_raw, level_raw = label.split(":", 1)
    codec = codec_raw.strip().lower()
    if codec not in VALID_CODECS:
        return None
    try:
        level = int(level_raw.strip())
    except ValueError:
        return None
    lo, hi = CODEC_LEVEL_BOUNDS[codec]
    if not (lo <= level <= hi):
        return None
    return codec, level


class MLStrategyPredictor:
    """Loads a trained sklearn classifier artifact and enforces safe rule-based fallback."""

    def __init__(
        self,
        model_path: str | Path | None = None,
        *,
        min_confidence: float = 0.35,
    ) -> None:
        self.min_confidence = min_confidence
        self.model: Any | None = None
        self.metadata: dict[str, Any] = {}
        if model_path is not None:
            self.load(model_path)

    def load(self, model_path: str | Path) -> None:
        """Load a serialized joblib model and optional sidecar metadata JSON."""
        import joblib

        path = Path(model_path)
        if not path.is_file():
            raise FileNotFoundError(f"Model artifact not found: '{path}'.")
        self.model = joblib.load(path)
        meta_path = path.with_suffix(".meta.json")
        if meta_path.is_file():
            self.metadata = json.loads(meta_path.read_text(encoding="utf-8"))

    def predict(
        self,
        features: dict[str, Any],
        *,
        file_path: str | Path | None = None,
        mode: str = "balanced",
    ) -> StrategyPrediction:
        """Predict a validated `(codec, level)` strategy or fall back to rule-based strategy."""
        if self.model is not None:
            try:
                vec = [extract_feature_vector(features)]
                if hasattr(self.model, "predict_proba"):
                    probs = self.model.predict_proba(vec)[0]
                    best_idx = int(max(range(len(probs)), key=lambda i: probs[i]))
                    label = str(self.model.classes_[best_idx])
                    conf = float(probs[best_idx])
                else:
                    label = str(self.model.predict(vec)[0])
                    conf = 1.0

                parsed = parse_strategy_label(label)
                if parsed is not None and conf >= self.min_confidence:
                    codec, level = parsed
                    return StrategyPrediction(
                        codec=codec,
                        level=level,
                        confidence=round(conf, 4),
                        used_fallback=False,
                        source=f"ml:{self.metadata.get('model_name', 'classifier')}",
                        reason=f"Validated ML prediction {codec}:{level} (conf={conf:.3f}).",
                    )
            except Exception as exc:
                fallback_reason = f"ML prediction failed ({exc}); fell back to rule-based."
            else:
                fallback_reason = "Low ML confidence or invalid label; fell back to rule-based."
        else:
            fallback_reason = "No ML model loaded; using rule-based strategy."

        if file_path is not None:
            plan, _profile = choose_strategy(file_path, mode=mode)
            return StrategyPrediction(
                codec=plan.codec,
                level=plan.level,
                confidence=0.0,
                used_fallback=True,
                source="rule_based",
                reason=f"{fallback_reason} Rule selected {plan.codec}:{plan.level}.",
            )

        # Pure-feature fallback when no file path is provided.
        default_plan = CompressionPlan(codec="zstd", level=6, chunk_size=2 * 1024 * 1024)
        return StrategyPrediction(
            codec=default_plan.codec,
            level=default_plan.level,
            confidence=0.0,
            used_fallback=True,
            source="rule_based_default",
            reason=f"{fallback_reason} Defaulted to zstd:6.",
        )
