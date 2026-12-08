import os
import tempfile
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
import yt_dlp

app = FastAPI(title="Drip API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://mtheo3103-hash.github.io"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)

class MediaRequest(BaseModel):
    url: str
    format_id: str | None = None

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/api/info")
def get_info(req: MediaRequest):
    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "extractor_args": {
            "youtube": {
                "player_client": ["web_safari", "tv_embedded"]
            }
        },
    }
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(req.url, download=False)
            formats = []
            for f in info.get("formats", []):
                if f.get("ext") in ("mp4", "m4a") and f.get("acodec") != "none":
                    label = (
                        f"{f.get('resolution')} ({f.get('ext')})"
                        if f.get("vcodec") != "none"
                        else f"Audio only ({f.get('ext')})"
                    )
                    formats.append({
                        "format_id": f.get("format_id"),
                        "label": label,
                        "ext": f.get("ext"),
                    })
            return {
                "title": info.get("title"),
                "duration": info.get("duration"),
                "thumbnail": info.get("thumbnail"),
                "formats": formats,
            }
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))

def cleanup_file(path: str):
    if os.path.exists(path):
        os.remove(path)

@app.post("/api/download")
def download_media(req: MediaRequest, background_tasks: BackgroundTasks):
    tmp_dir = tempfile.mkdtemp()
    out_tmpl = os.path.join(tmp_dir, "%(title)s.%(ext)s")

    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "outtmpl": out_tmpl,
        "format": req.format_id if req.format_id else "best[ext=mp4]/best",
        "extractor_args": {
            "youtube": {
                "player_client": ["web_safari", "tv_embedded"]
            }
        },
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(req.url, download=True)
            filepath = ydl.prepare_filename(info)

        background_tasks.add_task(cleanup_file, filepath)
        return FileResponse(
            path=filepath,
            filename=os.path.basename(filepath),
            media_type="application/octet-stream",
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))
