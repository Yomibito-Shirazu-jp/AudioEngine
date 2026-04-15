import numpy as np
import soundfile as sf
import sys
import os

sr = 44100
# create a 1s sweep
t = np.linspace(0, 1, sr)
left = np.sin(2 * np.pi * 440 * t) * 0.1 # -20dBFS sine wave
right = left.copy()

# Add a section that is quieter
left[sr//2:] *= 0.1
right[sr//2:] *= 0.1

sys.path.insert(0, os.path.abspath("Rendition-DSP"))
from rendition_dsp.services.dsp_engine_v2 import master_audio

sf.write("test_in.wav", np.column_stack([left, right]), sr)

try:
    master_audio("test_in.wav", "test_out.wav", {
        "triode_drive": 0.5,
        "triode_mix": 1.0,  # 100% saturation
        "section_overrides": [
            {
                "start_sec": 0.0,
                "end_sec": 0.5,
                "triode_mix": 1.0
            },
            {
                "start_sec": 0.5,
                "end_sec": 1.0,
                "triode_mix": 1.0
            }
        ]
    }, target_lufs=-14.0)
    print("Mastering finished.")
except Exception as e:
    print("Error:", e)
