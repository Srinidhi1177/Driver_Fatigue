# backend/DriverFatigue.py
import cv2, math, threading, time
import mediapipe as mp
from playsound import playsound
from collections import deque

class FaceMeshDetector:
    def __init__(self):
        self.EAR_THRESHOLD = 0.25
        self.CONSEC_FRAMES = 20
        self.counter = 0
        self.alarm_on = False
        self.alarm_lock = threading.Lock()
        self.running = False

        self.mp_face_mesh = mp.solutions.face_mesh
        self.face_mesh = self.mp_face_mesh.FaceMesh(
            static_image_mode=False, max_num_faces=1, refine_landmarks=True,
            min_detection_confidence=0.5, min_tracking_confidence=0.5
        )
        self.mp_draw = mp.solutions.drawing_utils
        self.point_spec = self.mp_draw.DrawingSpec(color=(0,255,255), thickness=1, circle_radius=1)
        self.conn_spec  = self.mp_draw.DrawingSpec(color=(0,180,255), thickness=1)

        self.LEFT_EYE  = [33,160,158,133,153,144]
        self.RIGHT_EYE = [362,385,387,263,373,380]

        self.cap = None
        self.last_t = time.time()
        self.fps_hist = deque(maxlen=30)
        self.latest_state = {"ear": 0.0, "threshold": self.EAR_THRESHOLD, "counter": 0, "state": "IDLE", "fps": 0.0}

    def play_alarm(self):
        try:
            playsound("alarm.mp3")
        finally:
            with self.alarm_lock:
                self.alarm_on = False

    @staticmethod
    def dist(p1, p2):
        return math.hypot(p1[0]-p2[0], p1[1]-p2[1])

    def ear(self, lm, idx):
        p1,p2,p3,p4,p5,p6 = [lm[i] for i in idx]
        v1 = self.dist(p2,p6); v2 = self.dist(p3,p5); h = self.dist(p1,p4)
        return 0.0 if h == 0 else (v1+v2)/(2.0*h)

    def start(self):
        if self.running:
            return
        self.cap = cv2.VideoCapture(0)
        self.running = True

    def stop(self):
        self.running = False
        if self.cap:
            self.cap.release()
            self.cap = None

    def get_status(self):
        return self.latest_state

    def read_and_annotate(self):
        if not self.running or self.cap is None:
            return None
        ret, frame = self.cap.read()
        if not ret:
            return None

        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        res = self.face_mesh.process(rgb)

        avg_ear = self.latest_state["ear"]
        if res.multi_face_landmarks:
            h, w = frame.shape[:2]
            lm = [(int(p.x*w), int(p.y*h)) for p in res.multi_face_landmarks[0].landmark]
            left = self.ear(lm, self.LEFT_EYE)
            right = self.ear(lm, self.RIGHT_EYE)
            avg_ear = (left + right)/2.0

            # draw contours
            self.mp_draw.draw_landmarks(frame, res.multi_face_landmarks[0],
                                        self.mp_face_mesh.FACEMESH_CONTOURS,
                                        self.point_spec, self.conn_spec)

        # FPS
        now = time.time()
        dt = now - self.last_t
        self.last_t = now
        if dt > 0: self.fps_hist.append(1.0/dt)
        fps = sum(self.fps_hist)/len(self.fps_hist) if self.fps_hist else 0.0

        # states
        state = "AWARE"
        if avg_ear < self.EAR_THRESHOLD:
            self.counter += 1
            state = "BLINK/LOW"
            if self.counter >= self.CONSEC_FRAMES:
                state = "DROWSY!"
                with self.alarm_lock:
                    if not self.alarm_on:
                        self.alarm_on = True
                        threading.Thread(target=self.play_alarm, daemon=True).start()
        else:
            self.counter = 0

        # header
        h, w = frame.shape[:2]
        overlay = frame.copy()
        cv2.rectangle(overlay, (0,0), (w, 52), (20,20,20), -1)
        cv2.addWeighted(overlay, 0.6, frame, 0.4, 0, frame)
        cv2.putText(frame, "Driver Fatigue Detection", (14, 34), cv2.FONT_HERSHEY_DUPLEX, 0.8, (255,255,255), 2)

        cv2.putText(frame, f"EAR: {avg_ear:.3f}", (14, 80), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0,255,0), 2)
        cv2.putText(frame, f"FPS: {fps:4.1f}", (w-140, 34), cv2.FONT_HERSHEY_DUPLEX, 0.7, (180,255,180), 2)

        # EAR bar
        def bar(val):
            x,y,wid,ht = 14, 100, 260, 18
            cv2.rectangle(frame, (x,y), (x+wid,y+ht), (60,60,60), -1)
            pct = max(0,min(1,(val-0.10)/(0.40-0.10)))
            color = (0,220,0) if val >= self.EAR_THRESHOLD else ((0,120,255) if self.counter < self.CONSEC_FRAMES else (0,0,255))
            cv2.rectangle(frame, (x,y), (x+int(wid*pct), y+ht), color, -1)
            cv2.rectangle(frame, (x,y), (x+wid,y+ht), (30,30,30), 1)
        bar(avg_ear)

        if state == "DROWSY!":
            ov = frame.copy()
            cv2.rectangle(ov, (0, h-80), (w, h), (0,0,255), -1)
            cv2.addWeighted(ov, 0.35, frame, 0.65, 0, frame)
            cv2.putText(frame, "ALERT! Eyes closed too long", (30, h-32), cv2.FONT_HERSHEY_DUPLEX, 0.9, (255,255,255), 2)

        self.latest_state = {"ear": float(avg_ear), "threshold": float(self.EAR_THRESHOLD),
                             "counter": int(self.counter), "state": state, "fps": float(fps)}
        return frame
