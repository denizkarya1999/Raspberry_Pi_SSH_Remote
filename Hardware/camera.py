#!/usr/bin/env python3
"""
USB Camera Module
Handles video capture, photo capture, and recording with rotation/zoom
"""

import cv2
import threading
from datetime import datetime
import os

class Camera:
    def __init__(self, camera_index=0, width=640, height=480, fps=30):
        self.cap = cv2.VideoCapture(camera_index)
        
        if not self.cap.isOpened():
            raise RuntimeError(
                f"Failed to open USB camera at index {camera_index}.\n"
                "Make sure: USB camera connected, no other process using it"
            )
        
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        self.cap.set(cv2.CAP_PROP_FPS, fps)
        self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        
        self.width = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        self.height = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        self.fps = fps
        
        self.current_frame = None
        self.capture_lock = threading.Lock()
        self.lock = threading.Lock()
        self.rotation = 0
        self.zoom = 1.0
        
    def get_frame(self):
        with self.capture_lock:
            ret, frame = self.cap.read()
        if not ret:
            return None
        
        # Apply rotation
        if self.rotation == 90:
            frame = cv2.rotate(frame, cv2.ROTATE_90_CLOCKWISE)
        elif self.rotation == 180:
            frame = cv2.rotate(frame, cv2.ROTATE_180)
        elif self.rotation == 270:
            frame = cv2.rotate(frame, cv2.ROTATE_90_COUNTERCLOCKWISE)
        
        # Apply zoom
        if self.zoom != 1.0:
            h, w = frame.shape[:2]
            center_x, center_y = w // 2, h // 2
            new_w, new_h = int(w / self.zoom), int(h / self.zoom)
            x1 = max(0, center_x - new_w // 2)
            y1 = max(0, center_y - new_h // 2)
            x2 = min(w, x1 + new_w)
            y2 = min(h, y1 + new_h)
            cropped = frame[y1:y2, x1:x2]
            frame = cv2.resize(cropped, (w, h))
        
        # Add timestamp
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cv2.putText(frame, timestamp, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 
                   0.7, (0, 255, 0), 2)
        
        # Add status
        status = f"R:{self.rotation}° Z:{self.zoom:.1f}x"
        cv2.putText(frame, status, (10, frame.shape[0] - 10), cv2.FONT_HERSHEY_SIMPLEX,
                   0.5, (0, 255, 0), 1)
        
        with self.lock:
            self.current_frame = frame.copy()
        
        return frame

    def get_current_frame(self):
        """Return the latest processed frame without touching the camera."""
        with self.lock:
            if self.current_frame is None:
                return None
            return self.current_frame.copy()
    
    def take_photo(self):
        """Capture and save a photo"""
        if self.current_frame is None:
            return None
        
        import os
        os.makedirs('Recordings', exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"Recordings/photo_{timestamp}.jpg"
        cv2.imwrite(filename, self.current_frame)
        return filename
    
    def release(self):
        with self.capture_lock:
            self.cap.release()
