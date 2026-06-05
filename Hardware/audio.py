#!/usr/bin/env python3
"""
Audio Module
Handles audio recording
"""

import pyaudio
import wave
from datetime import datetime
import threading
import sys
from array import array

class AudioRecorder:
    def __init__(
        self,
        sample_rate=44100,
        channels=1,
        chunk=2048,
        recording_gain=2.0,
        noise_gate_threshold=350,
        noise_gate_attenuation=0.1,
    ):
        self.sample_rate = sample_rate
        self.channels = channels
        self.chunk = chunk
        self.sample_format = pyaudio.paInt16
        self.recording_gain = recording_gain
        self.noise_gate_threshold = noise_gate_threshold
        self.noise_gate_attenuation = noise_gate_attenuation
        self.is_recording = False
        self.audio = pyaudio.PyAudio()
        self.sample_width = self.audio.get_sample_size(self.sample_format)
        self.stream = None
        self.frames = []
        self.record_thread = None
    
    def start_recording(self):
        """Start recording audio in background"""
        if self.is_recording:
            return None
        
        self.is_recording = True
        self.frames = []
        
        self.stream = self.audio.open(
            format=self.sample_format,
            channels=self.channels,
            rate=self.sample_rate,
            input=True,
            frames_per_buffer=self.chunk
        )
        
        self.record_thread = threading.Thread(target=self._record_loop)
        self.record_thread.daemon = True
        self.record_thread.start()
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        return f"audio_{timestamp}"
    
    def _record_loop(self):
        """Background recording loop"""
        while self.is_recording:
            try:
                data = self.stream.read(self.chunk, exception_on_overflow=False)
                self.frames.append(self._process_audio(data))
            except Exception as e:
                print(f"Audio read error: {e}")

    def _process_audio(self, data):
        """Apply recording cleanup and gain before saving."""
        data = self._reduce_background_noise(data)
        return self._increase_recording_volume(data)

    def _increase_recording_volume(self, data):
        """Boost recorded audio while clipping safely to signed 16-bit samples."""
        if self.recording_gain <= 1.0 or not data:
            return data

        samples = array('h')
        samples.frombytes(data)
        if sys.byteorder == 'big':
            samples.byteswap()

        max_sample = 32767
        min_sample = -32768
        for i, sample in enumerate(samples):
            boosted = int(sample * self.recording_gain)
            samples[i] = max(min(boosted, max_sample), min_sample)

        if sys.byteorder == 'big':
            samples.byteswap()

        return samples.tobytes()

    def _reduce_background_noise(self, data):
        """Lightly attenuate very quiet chunks to reduce steady background hiss."""
        if self.noise_gate_threshold <= 0 or not data:
            return data

        samples = array('h')
        samples.frombytes(data)
        if sys.byteorder == 'big':
            samples.byteswap()

        if not samples:
            return data

        rms = (sum(sample * sample for sample in samples) / len(samples)) ** 0.5
        if rms >= self.noise_gate_threshold:
            return data

        for i, sample in enumerate(samples):
            samples[i] = int(sample * self.noise_gate_attenuation)

        if sys.byteorder == 'big':
            samples.byteswap()

        return samples.tobytes()
    
    def stop_recording(self):
        """Stop recording and save audio"""
        if not self.is_recording:
            return None
        
        self.is_recording = False
        
        if self.record_thread:
            self.record_thread.join()
        
        if self.stream:
            self.stream.stop_stream()
            self.stream.close()
        
        # Save audio file
        import os
        os.makedirs('Recordings', exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"Recordings/audio_{timestamp}.wav"
        
        try:
            with wave.open(filename, 'wb') as wf:
                wf.setnchannels(self.channels)
                wf.setsampwidth(self.sample_width)
                wf.setframerate(self.sample_rate)
                wf.writeframes(b''.join(self.frames))
            return filename
        except Exception as e:
            print(f"Error saving audio: {e}")
            return None
    
    def __del__(self):
        if self.audio:
            self.audio.terminate()
