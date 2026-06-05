#!/usr/bin/env python3
"""
Web Server
Flask server with HTML UI for camera control
"""

import sys
import os
import threading
import time
from datetime import datetime
from flask import Flask, render_template_string, Response, jsonify
from Hardware.camera import Camera
from Hardware.audio import AudioRecorder
import cv2
import logging

# Suppress Flask logs
log = logging.getLogger('werkzeug')
log.setLevel(logging.ERROR)

app = Flask(__name__)

# Global objects
camera = None
audio_recorder = None
video_writer = None
video_writer_lock = threading.Lock()
video_recording_thread = None
video_recording_filename = None
video_writer_size = None
is_recording_video = False
VIDEO_RECORDING_FPS = 15

def init_camera():
    global camera
    try:
        camera = Camera(width=640, height=480, fps=30)
        print(f"✅ Camera initialized!")
        print(f"   Resolution: {camera.width}x{camera.height}")
        return True
    except RuntimeError as e:
        print(f"❌ Error: {e}")
        return False

def generate_frames():
    """Generate MJPEG stream"""
    while True:
        try:
            frame = camera.get_frame()
            if frame is None:
                continue
            
            ret, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
            if not ret:
                continue
            
            frame_bytes = buffer.tobytes()
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n'
                   b'Content-Length: ' + f'{len(frame_bytes)}'.encode() + b'\r\n\r\n' 
                   + frame_bytes + b'\r\n')
        except Exception as e:
            print(f"❌ Error in frame generation: {e}")
            continue

def _write_video_frame(frame):
    """Write a frame using the fixed size expected by the active VideoWriter."""
    global video_writer

    if frame is None or video_writer_size is None:
        return

    writer_w, writer_h = video_writer_size
    frame_h, frame_w = frame.shape[:2]

    if (frame_w, frame_h) != video_writer_size:
        frame = cv2.resize(frame, (writer_w, writer_h))

    with video_writer_lock:
        if video_writer is not None:
            video_writer.write(frame)

def _video_recording_loop():
    frame_interval = 1.0 / VIDEO_RECORDING_FPS
    next_frame_at = time.monotonic()

    while is_recording_video:
        frame = camera.get_frame() if camera else None
        _write_video_frame(frame)

        next_frame_at += frame_interval
        sleep_for = next_frame_at - time.monotonic()
        if sleep_for > 0:
            time.sleep(sleep_for)
        else:
            next_frame_at = time.monotonic()

def stop_video_recording():
    global is_recording_video, video_writer, video_recording_thread
    global video_recording_filename, video_writer_size

    filename = video_recording_filename
    is_recording_video = False

    if video_recording_thread:
        video_recording_thread.join(timeout=2.0)
        video_recording_thread = None

    with video_writer_lock:
        if video_writer:
            video_writer.release()
            video_writer = None

    video_writer_size = None
    print("⏹ Video recording stopped")
    return filename

@app.route('/')
def index():
    html = '''
    <!DOCTYPE html>
    <html>
    <head>
        <title>Camera Control</title>
        <style>
            * { margin: 0; padding: 0; box-sizing: border-box; }
            body {
                font-family: Arial, sans-serif;
                background: #1a1a1a;
                color: #fff;
                min-height: 100vh;
                display: flex;
                justify-content: center;
                align-items: center;
                padding: 20px;
            }
            .container {
                max-width: 900px;
                width: 100%;
                background: #222;
                border-radius: 10px;
                padding: 20px;
                box-shadow: 0 8px 32px rgba(0, 0, 0, 0.5);
            }
            h1 {
                text-align: center;
                margin-bottom: 20px;
                color: #4CAF50;
            }
            .video-container {
                text-align: center;
                background: #000;
                border-radius: 8px;
                overflow: hidden;
                margin-bottom: 20px;
            }
            img {
                max-width: 100%;
                height: auto;
                display: block;
            }
            .controls {
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(110px, 1fr));
                gap: 10px;
                margin-bottom: 20px;
            }
            button {
                padding: 12px;
                font-size: 13px;
                border: none;
                border-radius: 5px;
                cursor: pointer;
                font-weight: bold;
                transition: 0.3s;
                background: #4CAF50;
                color: white;
            }
            button:hover {
                background: #45a049;
                transform: scale(1.05);
            }
            button.active {
                background: #ff5722;
            }
            .status {
                text-align: center;
                padding: 10px;
                background: #333;
                border-radius: 5px;
                margin-top: 10px;
            }
            .status-item {
                display: inline-block;
                margin: 0 10px;
                font-weight: bold;
                font-size: 13px;
            }
        </style>
    </head>
    <body>
        <div class="container">
            <h1>🎥 Camera Control</h1>
            
            <div class="video-container">
                <img src="/video_feed" alt="Live Stream" />
            </div>
            
            <div class="controls">
                <button onclick="rotate(90)">↺ 90°</button>
                <button onclick="rotate(180)">↻ 180°</button>
                <button onclick="rotate(270)">↷ 270°</button>
                <button onclick="rotate(0)">◯ Reset</button>
                
                <button onclick="zoomIn()">🔍+ Zoom</button>
                <button onclick="zoomOut()">🔍-</button>
                <button onclick="resetZoom()">◯ Zoom</button>
                
                <button onclick="takePhoto()">📷 Photo</button>
                <button id="videoBtn" onclick="toggleVideo()">🎬 Video</button>
                <button id="audioBtn" onclick="toggleAudio()">🎤 Audio</button>
            </div>
            
            <div class="status">
                <span class="status-item">Rotate: <span id="rotStatus">0°</span></span>
                <span class="status-item">Zoom: <span id="zoomStatus">1.0x</span></span>
                <span class="status-item">Video: <span id="vidStatus">OFF</span></span>
                <span class="status-item">Audio: <span id="audStatus">OFF</span></span>
            </div>
        </div>
        
        <script>
            let videoRecording = false;
            let audioRecording = false;
            
            function rotate(angle) {
                fetch(`/rotate/${angle}`).then(() => updateStatus());
            }
            function zoomIn() {
                fetch('/zoom/in').then(() => updateStatus());
            }
            function zoomOut() {
                fetch('/zoom/out').then(() => updateStatus());
            }
            function resetZoom() {
                fetch('/zoom/reset').then(() => updateStatus());
            }
            function takePhoto() {
                fetch('/photo').then(r => r.json()).then(data => {
                    alert('📷 Photo saved: ' + data.filename);
                });
            }
            function toggleVideo() {
                fetch('/video/toggle').then(r => r.json()).then(data => {
                    videoRecording = data.recording;
                    const btn = document.getElementById('videoBtn');
                    if (videoRecording) {
                        btn.textContent = '⏹ Stop Video';
                        btn.classList.add('active');
                    } else {
                        btn.textContent = '🎬 Video';
                        btn.classList.remove('active');
                        alert('Video saved: ' + data.filename);
                    }
                    updateStatus();
                });
            }
            function toggleAudio() {
                fetch('/audio/toggle').then(r => r.json()).then(data => {
                    audioRecording = data.recording;
                    const btn = document.getElementById('audioBtn');
                    if (audioRecording) {
                        btn.textContent = '⏹ Stop Audio';
                        btn.classList.add('active');
                    } else {
                        btn.textContent = '🎤 Audio';
                        btn.classList.remove('active');
                        alert('Audio saved: ' + data.filename);
                    }
                    updateStatus();
                });
            }
            function updateStatus() {
                fetch('/status').then(r => r.json()).then(data => {
                    document.getElementById('rotStatus').textContent = data.rotation + '°';
                    document.getElementById('zoomStatus').textContent = data.zoom.toFixed(1) + 'x';
                    document.getElementById('vidStatus').textContent = data.video_recording ? 'ON' : 'OFF';
                    document.getElementById('audStatus').textContent = data.audio_recording ? 'ON' : 'OFF';
                });
            }
            updateStatus();
            setInterval(updateStatus, 1000);
        </script>
    </body>
    </html>
    '''
    return render_template_string(html)

@app.route('/video_feed')
def video_feed():
    return Response(generate_frames(),
                    mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/rotate/<int:angle>')
def rotate_camera(angle):
    camera.rotation = angle % 360
    return jsonify({"rotation": camera.rotation})

@app.route('/zoom/in')
def zoom_in():
    camera.zoom = min(camera.zoom + 0.2, 3.0)
    return jsonify({"zoom": camera.zoom})

@app.route('/zoom/out')
def zoom_out():
    camera.zoom = max(camera.zoom - 0.2, 1.0)
    return jsonify({"zoom": camera.zoom})

@app.route('/zoom/reset')
def reset_zoom():
    camera.zoom = 1.0
    return jsonify({"zoom": camera.zoom})

@app.route('/photo')
def take_photo():
    filename = camera.take_photo()
    return jsonify({"filename": filename or "failed"})

@app.route('/video/toggle')
def toggle_video():
    global is_recording_video, video_writer, video_recording_thread
    global video_recording_filename, video_writer_size
    
    if not is_recording_video:
        # Start recording
        os.makedirs('Recordings', exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        video_recording_filename = f"Recordings/video_{timestamp}.mp4"

        first_frame = camera.get_current_frame()
        if first_frame is None:
            first_frame = camera.get_frame()
        if first_frame is None:
            return jsonify({"recording": False, "error": "No camera frame available"}), 503

        h, w = first_frame.shape[:2]
        video_writer_size = (w, h)
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        video_writer = cv2.VideoWriter(
            video_recording_filename,
            fourcc,
            VIDEO_RECORDING_FPS,
            video_writer_size
        )

        if not video_writer.isOpened():
            video_writer = None
            video_writer_size = None
            return jsonify({"recording": False, "error": "Could not open video writer"}), 500

        is_recording_video = True
        _write_video_frame(first_frame)
        video_recording_thread = threading.Thread(target=_video_recording_loop, daemon=True)
        video_recording_thread.start()

        print(f"🔴 Recording video: {video_recording_filename}")
        return jsonify({"recording": True, "filename": video_recording_filename})
    else:
        # Stop recording
        filename = stop_video_recording()
        return jsonify({"recording": False, "filename": filename or "video_saved.mp4"})

@app.route('/audio/toggle')
def toggle_audio():
    global audio_recorder
    
    if audio_recorder is None:
        audio_recorder = AudioRecorder()
    
    if not audio_recorder.is_recording:
        # Start recording
        audio_recorder.start_recording()
        print("🔴 Recording audio...")
        return jsonify({"recording": True})
    else:
        # Stop recording
        filename = audio_recorder.stop_recording()
        print(f"⏹ Audio saved: {filename}")
        return jsonify({"recording": False, "filename": filename or "audio_saved.wav"})

@app.route('/status')
def get_status():
    return jsonify({
        "rotation": camera.rotation,
        "zoom": camera.zoom,
        "video_recording": is_recording_video,
        "audio_recording": audio_recorder.is_recording if audio_recorder else False
    })

def run_server(port=5000):
    global camera
    
    print("\n" + "="*50)
    print("🎥 Camera Web Server")
    print("="*50)
    
    if not init_camera():
        sys.exit(1)
    
    import socket
    hostname = socket.gethostname()
    try:
        local_ip = socket.gethostbyname(hostname)
    except:
        local_ip = "127.0.0.1"
    
    print(f"\n📍 Access at:")
    print(f"   http://localhost:{port}")
    print(f"   http://{local_ip}:{port}")
    print(f"\n🛑 Press Ctrl+C to stop\n")
    
    try:
        app.run(host='0.0.0.0', port=port, debug=False, threaded=True)
    except KeyboardInterrupt:
        print("\n⏹️  Shutting down...")
    finally:
        if is_recording_video:
            stop_video_recording()
        if audio_recorder and audio_recorder.is_recording:
            audio_recorder.stop_recording()
        if camera:
            camera.release()
        print("✅ Done!")

if __name__ == '__main__':
    run_server()
