# backend/app.py
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, JSONResponse
import uvicorn
import cv2
import threading
import time

# import detection module as a class for reuse
from DriverFatigue import FaceMeshDetector  # see refactor below

app = FastAPI(title="Driver Fatigue API", version="1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

detector = FaceMeshDetector()   # holds cv2 capture, EAR, status

def mjpeg_generator():
    while detector.running:
        frame = detector.read_and_annotate()
        if frame is None:
            time.sleep(0.01)
            continue
        ret, jpg = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
        if not ret:
            continue
        yield (b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + jpg.tobytes() + b"\r\n")

@app.get("/video")
def video_feed():
    return StreamingResponse(mjpeg_generator(), media_type="multipart/x-mixed-replace; boundary=frame")

@app.get("/status")
def status():
    s = detector.get_status()  # {"ear": float, "threshold": float, "counter": int, "state": str, "fps": float}
    return JSONResponse(s)

@app.post("/start")
def start():
    detector.start()
    return {"ok": True}

@app.post("/stop")
def stop():
    detector.stop()
    return {"ok": True}

if __name__ == "__main__":
    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=False)
