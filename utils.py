# This is my utilities file where I keep all the helper functions
import numpy as np  # This does all the math stuff
import librosa     # This one is awesome for music 
import json        # This helps save settings
import soundfile as sf  # For saving autotuned stuff

# These numbers make everything work right
FRAME_LENGTH = 2048  # How many samples we look at at once
HOP_LENGTH = 512    # How far we move forward each time
FS = 44100         # This is how many times per second we sample the music

def load_audio_file(path):
    # This function loads our music file
    audio_data, audio_sr = librosa.load(path, sr=FS)  # Get the song data
    return np.array(audio_data), audio_sr  # Turn it into numbers

def save_preset(pitch_shifts, preset_file):
    # Save our autotune settings so we can use them later
    data = {"shifts": pitch_shifts}  # Put all our pitch changes in a dictionary
    with open(preset_file, "w") as f:  # Open a file to save stuff
        json.dump(data, f)  # Save it

def load_preset(preset_file, frame_count):
    # Load our saved autotune settings
    with open(preset_file) as f:  # Open the file we saved before
        data = json.load(f)  # Get our saved settings
    loaded = data.get("shifts", [])  # Get the pitch shifts we saved
    if len(loaded) < frame_count:  # If the song is longer than our saved stuff
        loaded.extend([0]*(frame_count - len(loaded)))  # Add zeros to make it match
    return loaded[:frame_count]  # Give back just what we need

def export_pitch_shifts_csv(pitch_shifts, csv_file):
    with open(csv_file, "w") as f:
        f.write("frame,semitone_shift\n")
        for i, val in enumerate(pitch_shifts):
            f.write(f"{i},{val}\n")

def detect_pitches(audio_data):
    # It finds all the notes in the song using some crazy math
    pitches = librosa.yin(audio_data, 
                         fmin=librosa.note_to_hz('C2'),  # Lowest note we care about
                         fmax=librosa.note_to_hz('C7'),  # Highest note we care about
                         frame_length=FRAME_LENGTH, 
                         hop_length=HOP_LENGTH)
    midi = librosa.hz_to_midi(pitches)  # Convert to MIDI notes
    return pitches, midi, len(pitches)  # Return everything we found

def save_recording(filename, audio, sr=FS):
    sf.write(filename, audio, sr)  # Just save the audio to a file
import librosa
import soundfile as sf
import numpy as np
import json

FS = 44100
FRAME_LENGTH = 2048
HOP_LENGTH = 512

def load_audio_file(path):
    y, sr = librosa.load(path, sr=FS)
    return np.array(y), sr

def save_audio(path, audio, sr):
    sf.write(path, audio, sr)

def detect_pitches(audio):
    pitches = librosa.yin(audio, fmin=librosa.note_to_hz('C2'),
                           fmax=librosa.note_to_hz('C7'),
                           frame_length=FRAME_LENGTH, hop_length=HOP_LENGTH)
    midi_vals = librosa.hz_to_midi(pitches)
    return pitches, midi_vals

def apply_pitch_shift(audio, sr, shifts):
    # First, split audio into frames that match our pitch detection
    frames = []
    for i in range(0, len(audio), HOP_LENGTH):
        chunk = audio[i:i + FRAME_LENGTH]
        # Pad the last chunk if needed
        if len(chunk) < FRAME_LENGTH:
            chunk = np.pad(chunk, (0, FRAME_LENGTH - len(chunk)))
        frames.append(chunk)
    
    # Process each frame with its corresponding pitch shift
    shifted_frames = []
    for i, frame in enumerate(frames):
        if i < len(shifts):  # Make sure we have a shift value for this frame
            try:
                # Use librosa to shift the pitch by the amount we specified
                shifted = librosa.effects.pitch_shift(
                    frame,
                    sr=sr,
                    n_steps=shifts[i]
                )
                shifted_frames.append(shifted[:HOP_LENGTH])  # Only keep the non-overlapping part
            except Exception as e:
                # If something goes wrong, just use the original audio
                print(f"Warning: Could not shift frame {i}: {e}")
                shifted_frames.append(frame[:HOP_LENGTH])
        else:
            # If we don't have a shift value, use the original audio
            shifted_frames.append(frame[:HOP_LENGTH])
    
    # Combine all the pieces back together
    return np.concatenate(shifted_frames)

def save_preset(json_file, pitch_shifts):
    # Save all our pitch changes to a file
    with open(json_file, 'w') as f:
        json.dump(pitch_shifts, f)  # The json thing makes it easy to save

def load_preset(json_file):
    # Load our saved pitch changes
    with open(json_file, 'r') as f:
        return json.load(f)  # Get our settings back
