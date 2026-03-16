import os
import json
import threading
from flask import (
    Flask,
    redirect,
    request,
    session,
    url_for,
    render_template,
    jsonify,
)
from dotenv import load_dotenv

from modules.google_auth import (
    create_flow,
    credentials_to_dict,
    dict_to_credentials,
)
from modules.photos_api import (
    list_all_media_items,
    download_thumbnails_parallel,
    delete_media_items,
)
from modules.duplicate_finder import find_duplicate_groups
from modules.blur_detector import find_blurry_photos

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "dev-secret-change-me")

BLUR_THRESHOLD = float(os.getenv("BLUR_THRESHOLD", "100"))
DUPLICATE_THRESHOLD = int(os.getenv("DUPLICATE_THRESHOLD", "10"))

# In-memory scan state (per session via session id key)
scan_jobs: dict[str, dict] = {}


def _scan_worker(job_id: str, token: str, blur_threshold: float, dup_threshold: int):
    job = scan_jobs[job_id]
    try:
        job["status"] = "fetching"
        job["message"] = "Recupero lista foto da Google Photos..."

        def on_fetch(count):
            job["message"] = f"Scaricate {count} foto..."

        items = list_all_media_items(token, progress_callback=on_fetch)
        # Filter only photos (exclude videos)
        photos = [
            it for it in items if "image" in it.get("mimeType", "").lower()
        ]
        job["total"] = len(photos)
        job["message"] = f"Trovate {len(photos)} foto. Download thumbnail..."
        job["status"] = "downloading"

        downloaded = [0]

        def on_download(done, total):
            downloaded[0] = done
            job["message"] = f"Download thumbnail {done}/{total}..."
            job["progress"] = int(done / total * 100) if total else 0

        thumbnails = download_thumbnails_parallel(
            photos,
            token,
            size=256,
            max_workers=15,
            progress_callback=on_download,
        )

        job["status"] = "analyzing"
        job["message"] = "Ricerca duplicati..."
        dup_groups = find_duplicate_groups(photos, thumbnails, threshold=dup_threshold)

        job["message"] = "Rilevamento foto sfocate..."
        blurry = find_blurry_photos(photos, thumbnails, threshold=blur_threshold)

        # Convert thumbnail bytes to base64 for JSON transport
        import base64

        def thumb_b64(item_id: str) -> str:
            data = thumbnails.get(item_id)
            if data:
                return "data:image/jpeg;base64," + base64.b64encode(data).decode()
            return ""

        # Build duplicate groups result
        dup_result = []
        for group in dup_groups:
            dup_result.append(
                [
                    {
                        "id": it["id"],
                        "filename": it.get("filename", ""),
                        "creationTime": it.get("mediaMetadata", {}).get("creationTime", ""),
                        "width": it.get("mediaMetadata", {}).get("width", ""),
                        "height": it.get("mediaMetadata", {}).get("height", ""),
                        "productUrl": it.get("productUrl", ""),
                        "thumb": thumb_b64(it["id"]),
                    }
                    for it in group
                ]
            )

        # Build blurry result
        blurry_result = [
            {
                "id": it["id"],
                "filename": it.get("filename", ""),
                "creationTime": it.get("mediaMetadata", {}).get("creationTime", ""),
                "width": it.get("mediaMetadata", {}).get("width", ""),
                "height": it.get("mediaMetadata", {}).get("height", ""),
                "productUrl": it.get("productUrl", ""),
                "blur_score": it["blur_score"],
                "thumb": thumb_b64(it["id"]),
            }
            for it in blurry
        ]

        job["result"] = {
            "duplicates": dup_result,
            "blurry": blurry_result,
            "total_photos": len(photos),
            "duplicate_groups": len(dup_result),
            "blurry_count": len(blurry_result),
        }
        job["status"] = "done"
        job["message"] = "Scansione completata!"
        job["progress"] = 100

    except Exception as e:
        job["status"] = "error"
        job["message"] = f"Errore: {str(e)}"


# ─── Routes ───────────────────────────────────────────────────────────────────


@app.route("/")
def index():
    logged_in = "credentials" in session
    return render_template("index.html", logged_in=logged_in)


@app.route("/login")
def login():
    flow = create_flow(url_for("oauth2callback", _external=True))
    auth_url, state = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        prompt="consent",
    )
    session["oauth_state"] = state
    return redirect(auth_url)


@app.route("/oauth2callback")
def oauth2callback():
    state = session.get("oauth_state")
    flow = create_flow(url_for("oauth2callback", _external=True))
    flow.fetch_token(authorization_response=request.url)
    credentials = flow.credentials
    session["credentials"] = credentials_to_dict(credentials)
    return redirect(url_for("index"))


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))


@app.route("/scan", methods=["POST"])
def scan():
    if "credentials" not in session:
        return redirect(url_for("login"))

    creds = dict_to_credentials(session["credentials"])
    session["credentials"] = credentials_to_dict(creds)

    import uuid
    job_id = str(uuid.uuid4())
    session["job_id"] = job_id
    scan_jobs[job_id] = {
        "status": "starting",
        "message": "Avvio scansione...",
        "progress": 0,
        "total": 0,
        "result": None,
    }

    thread = threading.Thread(
        target=_scan_worker,
        args=(job_id, creds.token, BLUR_THRESHOLD, DUPLICATE_THRESHOLD),
        daemon=True,
    )
    thread.start()

    return render_template("scan.html", job_id=job_id)


@app.route("/api/scan-progress")
def scan_progress():
    job_id = session.get("job_id")
    if not job_id or job_id not in scan_jobs:
        return jsonify({"status": "error", "message": "Nessuna scansione attiva"})
    job = scan_jobs[job_id]
    return jsonify({
        "status": job["status"],
        "message": job["message"],
        "progress": job.get("progress", 0),
        "total": job.get("total", 0),
    })


@app.route("/review")
def review():
    if "credentials" not in session:
        return redirect(url_for("login"))
    job_id = session.get("job_id")
    if not job_id or job_id not in scan_jobs:
        return redirect(url_for("index"))
    job = scan_jobs[job_id]
    if job["status"] != "done":
        return redirect(url_for("index"))
    return render_template("review.html", result=json.dumps(job["result"]))


@app.route("/api/delete", methods=["POST"])
def api_delete():
    if "credentials" not in session:
        return jsonify({"error": "Non autenticato"}), 401

    data = request.get_json()
    ids_to_delete = data.get("ids", [])
    if not ids_to_delete:
        return jsonify({"error": "Nessun ID fornito"}), 400

    creds = dict_to_credentials(session["credentials"])
    session["credentials"] = credentials_to_dict(creds)

    result = delete_media_items(creds.token, ids_to_delete)
    return jsonify(result)


if __name__ == "__main__":
    os.environ.setdefault("OAUTHLIB_INSECURE_TRANSPORT", "1")
    app.run(debug=True, port=5000)
