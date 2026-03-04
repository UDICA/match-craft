"""Utilities for exporting trained LightGBM models for later reuse."""

from __future__ import annotations

import json
import shutil
from datetime import UTC, datetime
from pathlib import Path


def export_model(
    model_path: str,
    feature_names: list[str],
    output_path: Path,
) -> Path:
    """Copy a trained model file to *output_path* and write a JSON sidecar.

    The sidecar describes the feature schema and includes provenance metadata
    so that the model can be safely applied to future data from the same
    source without re-training.

    The sidecar file is written at the same location as *output_path* but
    with a ``.json`` extension replacing whatever extension *output_path*
    already has (e.g. ``model.pkl`` → ``model.json``).

    Args:
        model_path: Filesystem path to the serialised model file (pickle).
        feature_names: Ordered list of feature column names that the model
            expects at prediction time. The order must match the column order
            used during training.
        output_path: Destination path for the copied model file. Parent
            directories are created automatically if they do not exist.

    Returns:
        The resolved *output_path* where the model was written.

    Raises:
        FileNotFoundError: If *model_path* does not exist.
        OSError: If the destination cannot be written.
    """
    src = Path(model_path)
    if not src.exists():
        raise FileNotFoundError(f"Model file not found: {model_path}")

    dest = Path(output_path)
    dest.parent.mkdir(parents=True, exist_ok=True)

    shutil.copy2(src, dest)

    sidecar_path = dest.with_suffix(".json")
    metadata = {
        "feature_names": feature_names,
        "num_features": len(feature_names),
        "source_model_file": src.name,
        "exported_at": datetime.now(tz=UTC).isoformat(),
        "format": "lightgbm_pickle",
        "usage": (
            "Load with pickle.load(open(model_file, 'rb')). "
            "Ensure input features match 'feature_names' in this order."
        ),
    }
    sidecar_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    return dest
