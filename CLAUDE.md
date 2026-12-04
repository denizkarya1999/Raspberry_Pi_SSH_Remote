# CLAUDE.md

Guidance for Claude Code when working in this repository. There is no README.

## What this is

Two small Python scripts for a computer with a USB camera, a microphone and a speaker. The
repository name says it is meant for a Raspberry Pi that is reached over SSH.

## Commands

```bash
python3 live_recording.py          # camera web page on port 5000
python3 play_voice_modulation.py   # plays two tones in a loop until Ctrl+C
```

There is no requirements file. The scripts import `flask`, `cv2`, `pyaudio`, `numpy` and
`sounddevice`, which must be installed first. There are no automated tests.

## Where things are

- `live_recording.py`: a Flask server. It holds the routes, the "Camera Control" page (a
  string inside `index()`) and the video recording loop.
- `Hardware/camera.py`: `Camera` reads frames with OpenCV and adds rotation and zoom.
- `Hardware/audio.py`: `AudioRecorder` records with PyAudio and writes a WAV file.
- `play_voice_modulation.py`: turns a fixed binary pattern into 1000 Hz and 300 Hz tones.

## Things to know before changing code

- **The server listens on every network interface** (`host='0.0.0.0'`, port 5000) with no
  login. Anyone on the same network can watch the camera and start a recording. Ask the
  user before you run it, and never make it reachable from the internet.
- **It uses real hardware.** `live_recording.py` opens camera index 0 at start and exits if
  that fails. The audio button records from the default input device.
- **Recordings are written to `Recordings/`** in the current folder, so run the script from
  the repository root. There is no `.gitignore`: do not commit `Recordings/` or
  `__pycache__/`. The "Removed cache" commit had to take compiled files out again.
- **There is no SSH code.** Despite the repository name, no tracked file connects to another
  machine or runs a command on one.

## Writing style

Two of the three commit subjects start with the author's initials and the date in angle
brackets, then a sentence: "<DKA - June 5th 2026> Add a camera function."
