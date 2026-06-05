#!/usr/bin/env python3
"""
Binary Frequency Modulation Player
Plays high and low frequencies based on binary pattern (1 = high, 0 = low).
"""

import numpy as np
import sounddevice as sd

if __name__ == "__main__":
    # Binary pattern: 1 = high freq (1000 Hz), 0 = low freq (300 Hz)
    binary_pattern = "1010 1010 1010 1010"
    
    print("🎙️  Playing Voice")
    print(f"🔊 Pattern: {binary_pattern}")
    print("Press Ctrl+C to exit\n")
    
    # Remove spaces from the pattern for processing
    pattern = binary_pattern.replace(" ", "")
    
    # Audio configuration
    sample_rate = 44100  # CD-quality audio
    tone_duration = 0.1  # Each tone plays for 100ms
    samples_per_tone = int(sample_rate * tone_duration)
    high_freq = 1000  # Frequency for bit '1' (Hz)
    low_freq = 300    # Frequency for bit '0' (Hz)
    
    # Generate audio signal by creating sinusoidal tones for each bit
    audio_signal = []
    for bit in pattern:
        # Select frequency based on bit value
        freq = high_freq if bit == '1' else low_freq
        # Create time array for this tone
        t = np.linspace(0, tone_duration, samples_per_tone)
        # Generate sine wave with 0.3 amplitude to avoid clipping
        tone = np.sin(2 * np.pi * freq * t) * 0.3
        audio_signal.extend(tone)
    
    # Convert to numpy array with float32 format for audio playback
    audio_signal = np.array(audio_signal).astype(np.float32)
    
    # Play the audio pattern continuously
    try:
        while True:
            # Play audio and wait for it to finish before next iteration
            sd.play(audio_signal, sample_rate)
            sd.wait()
    except KeyboardInterrupt:
        # Graceful exit on Ctrl+C
        print("\n✅ Stopped!")