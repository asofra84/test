import io
import cv2
import numpy as np
from PIL import Image


def compute_blur_score(image_bytes: bytes) -> float:
    """
    Compute sharpness score using Laplacian variance.
    Higher = sharper. Below threshold = blurry.
    Returns score in range [0, inf), typically 0-500+ for clear photos.
    """
    try:
        img = Image.open(io.BytesIO(image_bytes)).convert("L")
        arr = np.array(img, dtype=np.float32)
        laplacian = cv2.Laplacian(arr, cv2.CV_32F)
        score = float(laplacian.var())
        return round(score, 2)
    except Exception:
        return 0.0


def find_blurry_photos(
    items: list[dict],
    thumbnails: dict[str, bytes],
    threshold: float = 100.0,
) -> list[dict]:
    """
    Analyze all items and return those below the blur threshold.
    Each result includes the original item metadata plus 'blur_score'.
    """
    blurry = []
    for item in items:
        item_id = item["id"]
        img_bytes = thumbnails.get(item_id)
        if img_bytes is None:
            continue

        score = compute_blur_score(img_bytes)
        if score < threshold:
            blurry.append({**item, "blur_score": score})

    # Sort by score ascending (most blurry first)
    blurry.sort(key=lambda x: x["blur_score"])
    return blurry
