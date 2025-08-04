import sounddevice as sd    # This lets us use the microphone
import numpy as np          # More math stuff
import soundfile as sf      # For saving recordings
from utils import FS        # Getting some stuff I made

def audio_callback(indata, frames, time, status):
    """This function is called for each chunk of audio recorded"""
    if status:
        print(f"Stream callback error: {status}")
        return
    return indata.copy() if indata is not None else None

def start_recording(callback):
    """Start recording audio from the microphone"""
    stream = sd.InputStream(
        samplerate=FS,
        channels=1,
        callback=callback,
        blocksize=1024
    )
    stream.start()
    return stream

def stop_recording(stream):
    """Stop recording and close the audio stream"""
    if stream is not None:
        try:
            stream.stop()
            stream.close()
            return True
        except Exception as e:
            print(f"Error stopping stream: {e}")
    return False
