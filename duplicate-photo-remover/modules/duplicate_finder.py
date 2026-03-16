import io
import imagehash
from PIL import Image


def compute_phash(image_bytes: bytes) -> imagehash.ImageHash | None:
    """Compute perceptual hash of an image."""
    try:
        img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        return imagehash.phash(img)
    except Exception:
        return None


def find_duplicate_groups(
    items: list[dict],
    thumbnails: dict[str, bytes],
    threshold: int = 10,
) -> list[list[dict]]:
    """
    Group photos by perceptual similarity.
    Returns list of groups, each group is a list of similar items.
    Items in each group are sorted by quality (resolution desc).
    threshold: max Hamming distance to consider two photos duplicates (0-64).
    """
    hashes: list[tuple[str, imagehash.ImageHash]] = []

    for item in items:
        img_bytes = thumbnails.get(item["id"])
        if img_bytes is None:
            continue
        h = compute_phash(img_bytes)
        if h is not None:
            hashes.append((item["id"], h))

    id_to_item = {item["id"]: item for item in items}

    # Union-Find to group similar photos
    parent = {item_id: item_id for item_id, _ in hashes}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(x, y):
        parent[find(x)] = find(y)

    for i in range(len(hashes)):
        for j in range(i + 1, len(hashes)):
            id_i, hash_i = hashes[i]
            id_j, hash_j = hashes[j]
            if (hash_i - hash_j) <= threshold:
                union(id_i, id_j)

    # Build groups
    groups: dict[str, list[str]] = {}
    for item_id, _ in hashes:
        root = find(item_id)
        groups.setdefault(root, []).append(item_id)

    # Keep only groups with more than 1 photo
    duplicate_groups = []
    for group_ids in groups.values():
        if len(group_ids) < 2:
            continue

        group_items = [id_to_item[gid] for gid in group_ids if gid in id_to_item]

        # Sort by resolution descending (keep best quality first)
        def quality_key(it):
            meta = it.get("mediaMetadata", {})
            w = int(meta.get("width", 0))
            h = int(meta.get("height", 0))
            return w * h

        group_items.sort(key=quality_key, reverse=True)
        duplicate_groups.append(group_items)

    # Sort groups by size descending
    duplicate_groups.sort(key=len, reverse=True)
    return duplicate_groups
