import requests
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Generator

PHOTOS_API_BASE = "https://photoslibrary.googleapis.com/v1"


def _auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def list_all_media_items(token: str, progress_callback=None) -> list[dict]:
    """Fetch all media items from Google Photos with pagination."""
    items = []
    page_token = None

    while True:
        params = {"pageSize": 100}
        if page_token:
            params["pageToken"] = page_token

        resp = requests.get(
            f"{PHOTOS_API_BASE}/mediaItems",
            headers=_auth_headers(token),
            params=params,
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()

        batch = data.get("mediaItems", [])
        items.extend(batch)

        if progress_callback:
            progress_callback(len(items))

        page_token = data.get("nextPageToken")
        if not page_token:
            break

    return items


def download_thumbnail(item: dict, token: str, size: int = 256) -> tuple[str, bytes | None]:
    """Download a photo thumbnail. Returns (id, image_bytes)."""
    base_url = item.get("baseUrl", "")
    if not base_url:
        return item["id"], None

    url = f"{base_url}=w{size}-h{size}-c"
    try:
        resp = requests.get(url, headers=_auth_headers(token), timeout=15)
        if resp.status_code == 200:
            return item["id"], resp.content
    except Exception:
        pass
    return item["id"], None


def download_thumbnails_parallel(
    items: list[dict],
    token: str,
    size: int = 256,
    max_workers: int = 10,
    progress_callback=None,
) -> dict[str, bytes]:
    """Download thumbnails for all items in parallel. Returns {id: bytes}."""
    results = {}
    done = 0

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {
            executor.submit(download_thumbnail, item, token, size): item["id"]
            for item in items
        }
        for future in as_completed(futures):
            item_id, data = future.result()
            if data:
                results[item_id] = data
            done += 1
            if progress_callback:
                progress_callback(done, len(items))

    return results


def delete_media_items(token: str, media_item_ids: list[str]) -> dict:
    """
    Note: The Photos Library API only allows deleting items created by the app.
    For user-uploaded photos, the API returns an error.
    We return the API response for proper error handling in the UI.
    """
    if not media_item_ids:
        return {"status": "ok", "deleted": 0}

    # Batch delete in chunks of 50 (API limit)
    chunk_size = 50
    total_deleted = 0
    errors = []

    for i in range(0, len(media_item_ids), chunk_size):
        chunk = media_item_ids[i : i + chunk_size]
        resp = requests.post(
            f"{PHOTOS_API_BASE}/mediaItems:batchDelete",
            headers={**_auth_headers(token), "Content-Type": "application/json"},
            json={"mediaItemIds": chunk},
            timeout=30,
        )
        if resp.status_code == 200:
            total_deleted += len(chunk)
        else:
            errors.append(resp.json())

    return {"deleted": total_deleted, "errors": errors}
