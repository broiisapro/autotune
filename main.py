import tkinter as tk  # This makes the window and buttons
from tkinter import ttk, filedialog, messagebox  # More window stuff
import json  # For saving our settings
import librosa  # does all the music magic
import numpy as np  # Math stuff
import soundfile as sf  # For saving our autotuned masterpieces
import sounddevice as sd  # This lets us use the microphone
import threading  # Makes stuff run at the same time
import matplotlib.pyplot as plt  # For making those pro-looking graphs
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk  # No idea what tkagg means but it works
import os  # For handling files
import datetime  # For timestamped filenames
import logging  # For debugging

# Getting stuff from my other files
from utils import load_audio_file, save_preset as save_preset_util, load_preset as load_preset_util
from utils import export_pitch_shifts_csv, detect_pitches, apply_pitch_shift, FRAME_LENGTH, HOP_LENGTH, FS
from recorder import start_recording, stop_recording, audio_callback
from editor import PitchEditor  # The brain of this whole thing

# Set up logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

undo_stack = []  # For when I mess up and need to go back
redo_stack = []  # For when I undo too much lol
selected_points = set()  # Which dots we picked on the graph
recording = False  # Are we recording right now?
record_frames = []  # Pieces of the recording
audio_data = None  # The actual song data
audio_sr = None  # Something about sample rates
audio_filepath = None  # Where our song is saved
frame_count = 0  # How many pieces we split the song into
pitch_shifts = []  # How much we change each note
playback_pos = 0  # Where we are in the song
key_snapping = False  # Makes notes snap to the right key (like real autotune!)
playback_speed = 1.0  # How fast we play the song
playing = False  # Is the song playing?
stop_flag = False  # For stopping the song
last_mouse_y = None  # Remember where the mouse was
dragging_point = None  # Which note we're dragging
dragging_group = False  # Moving multiple notes at once
select_start = None  # Where we start selecting notes
select_end = None  # Where we end selecting notes
detected_pitches = []  # Detected pitch values
detected_midi = []  # MIDI note values
record_btn = None  # Recording button
rec_label = None  # Recording status label

def get_recording_filename():
    """Generate a unique filename for each recording"""
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"recording_{timestamp}.wav"

# Global variables
detected_pitches = []
detected_midi = []
record_btn = None  # Recording button
rec_label = None  # Recording status label
recording = False  # Are we recording right now?
record_frames = []  # Pieces of the recording
audio_data = None  # The actual song data
audio_sr = None  # Something about sample rates
audio_filepath = None  # Where our song is saved

def get_recording_filename():
    """Generate a unique filename for each recording with timestamp"""
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"recording_{timestamp}.wav"

def flash_recording_label():
    if recording:
        current_text = rec_label.cget("text")
        rec_label.config(text="" if current_text else "Recording...")
        root.after(500, flash_recording_label)
    else:
        rec_label.config(text="")

def toggle_recording():
    global recording, record_frames, audio_data, audio_sr, audio_filepath, playback_pos
    
    if not recording:  # If we're not recording, start recording
        try:
            # Reset everything
            recording = True
            record_frames.clear()  # Clear any old recording data
            record_btn.config(text="Stop")  # Change button to say Stop
            
            # Start the recording stream
            stream = sd.InputStream(
                samplerate=FS,
                channels=1,
                callback=audio_callback,
                blocksize=HOP_LENGTH
            )
            stream.start()
            
            # Save the stream so we can stop it later
            record_btn.stream = stream
            
            # Start the blinking "Recording..." label
            flash_recording_label()
            
        except Exception as e:
            messagebox.showerror("Error", f"Could not start recording: {e}")
            recording = False
            record_btn.config(text="Record")
            return
    else:  # If we are recording, stop recording
        try:
            recording = False
            record_btn.config(text="Record")
            
            # Stop the recording stream
            stream = getattr(record_btn, "stream", None)
            if stream:
                stream.stop()
                stream.close()
                record_btn.stream = None
            
            # Combine all the recorded pieces into one audio file
            if record_frames:  # Only process if we have recorded data
                recorded_audio = np.concatenate(record_frames, axis=0)
                
                # Generate unique filename and save
                filename = get_recording_filename()
                sf.write(filename, recorded_audio, FS)
                print(f"Recording saved as {filename}")
                
                # Load the recording we just made
                load_recording(filename)
            
        except Exception as e:
            messagebox.showerror("Error", f"Error saving recording: {e}")
            record_btn.config(text="Record")

def load_recording(path):
    global audio_filepath, audio_data, audio_sr, detected_pitches, frame_count, pitch_shifts, playback_pos
    try:
        audio_filepath = path
        audio_data_tmp, audio_sr_tmp = librosa.load(path, sr=FS)
        audio_data = np.array(audio_data_tmp)
        audio_sr = audio_sr_tmp
        detect_pitches()
        pitch_shifts[:] = [0]*frame_count
        undo_stack.clear()
        redo_stack.clear()
        update_graph()
        playback_pos = 0
        update_seek()
        messagebox.showinfo("Loaded", f"Recording loaded from {path}")
    except Exception as e:
        messagebox.showerror("Error", f"Failed to load recording: {e}")

# --- UI BUTTONS ---
def load_audio():
    global audio_filepath, audio_data, audio_sr, detected_pitches, frame_count, pitch_shifts, playback_pos
    
    # Pop up a window to choose our WAV file
    path = filedialog.askopenfilename(filetypes=[("WAV files","*.wav")])
    if not path:  # If they clicked cancel
        return
    
    # Load the song
    audio_filepath = path  # Remember where we got it from
    audio_data_tmp, audio_sr_tmp = librosa.load(path, sr=FS)  # Load the actual music
    audio_data = np.array(audio_data_tmp)  # Turn it into numbers
    audio_sr = audio_sr_tmp  # Keep track of sample rate stuff
    
    # Find all the notes in the song
    detect_pitches()
    pitch_shifts[:] = [0]*frame_count  # Reset any changes we made before
    
    # Clear our undo/redo history
    undo_stack.clear()
    redo_stack.clear()
    
    # Start from the beginning
    playback_pos = 0
    update_graph()  # Make sure our cool graph shows up
    update_seek()   # Reset that slider bar at the bottom
    
    messagebox.showinfo("Loaded", f"Audio loaded from {path}")

root = tk.Tk()
root.title("AUTO-TUNE 3000 PRO EDITOR")
root.geometry("1200x800")
root.configure(bg="#111")
root.minsize(900, 600)

topframe = tk.Frame(root, bg="#222")
topframe.pack(side=tk.TOP, fill=tk.X)

load_btn = tk.Button(topframe, text="Load WAV", command=load_audio, bg="lime", fg="black", font=("Arial", 14, "bold"), padx=10, pady=6, height=2)
load_btn.pack(side=tk.LEFT, padx=8, pady=8, fill=tk.X, expand=True)

def save_preset():
    if not pitch_shifts:
        messagebox.showerror("Error", "No pitch shift data to save!")
        return
    preset_file = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("JSON files","*.json")])
    if not preset_file:
        return
    data = {"shifts": pitch_shifts}
    with open(preset_file, "w") as f:
        json.dump(data, f)
    messagebox.showinfo("Saved", f"Preset saved to {preset_file}")

save_btn = tk.Button(topframe, text="Save Preset", command=save_preset, bg="orange", fg="black", font=("Arial", 14, "bold"), padx=10, pady=6, height=2)
save_btn.pack(side=tk.LEFT, padx=8, pady=8, fill=tk.X, expand=True)

def load_preset():
    global pitch_shifts
    preset_file = filedialog.askopenfilename(filetypes=[("JSON files","*.json")])
    with open(preset_file) as f:
        data = json.load(f)
    loaded = data.get("shifts", [])
    if len(loaded) < frame_count:
        loaded.extend([0]*(frame_count - len(loaded)))
    pitch_shifts[:] = loaded[:frame_count]
    update_graph()
    messagebox.showinfo("Loaded", f"Preset loaded from {preset_file}")

loadpreset_btn = tk.Button(topframe, text="Load Preset", command=load_preset, bg="orange", fg="black", font=("Arial", 14, "bold"), padx=10, pady=6, height=2)
loadpreset_btn.pack(side=tk.LEFT, padx=8, pady=8, fill=tk.X, expand=True)

def export_csv():
    if not pitch_shifts:
        messagebox.showerror("Error", "No pitch shift data to export!")
        return
    csv_file = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV files","*.csv")])
    if not csv_file:
        return
    with open(csv_file, "w") as f:
        f.write("frame,semitone_shift\n")
        for i, val in enumerate(pitch_shifts):
            f.write(f"{i},{val}\n")
    messagebox.showinfo("Exported", f"Pitch shifts exported to {csv_file}")

export_btn = tk.Button(topframe, text="Export CSV", command=export_csv, bg="gray", fg="white", font=("Arial", 14, "bold"), padx=10, pady=6, height=2)
export_btn.pack(side=tk.LEFT, padx=8, pady=8, fill=tk.X, expand=True)

def undo():
    if not undo_stack:
        return
    last = undo_stack.pop()
    pitch_shifts[:] = last
    update_graph()

def redo():
    if not redo_stack:
        return
    undo_stack.append(pitch_shifts.copy())
    next_ = redo_stack.pop()
    pitch_shifts[:] = next_
    update_graph()

undo_btn = tk.Button(topframe, text="Undo", command=undo, bg="purple", fg="white", font=("Arial", 14, "bold"), padx=10, pady=6, height=2)
undo_btn.pack(side=tk.LEFT, padx=8, pady=8, fill=tk.X, expand=True)

redo_btn = tk.Button(topframe, text="Redo", command=redo, bg="purple", fg="white", font=("Arial", 14, "bold"), padx=10, pady=6, height=2)
redo_btn.pack(side=tk.LEFT, padx=8, pady=8, fill=tk.X, expand=True)

snap_var = tk.BooleanVar()
def snap_changed():
    global key_snapping
    key_snapping = snap_var.get()
    apply_key_snap()
    update_graph()

snap_check = tk.Checkbutton(topframe, text="Snap to Major Scale", variable=snap_var, bg="#222", fg="white", selectcolor="#444", command=snap_changed, font=("Arial", 14, "bold"), padx=10, pady=6, height=2)
snap_check.pack(side=tk.LEFT, padx=8, pady=8, fill=tk.X, expand=True)

SCALE_INTERVALS = {
    'Major': [0, 2, 4, 5, 7, 9, 11],
    'Minor': [0, 2, 3, 5, 7, 8, 10],
}
NOTE_NAMES = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']

selected_root = tk.StringVar(value='C')
selected_scale = tk.StringVar(value='Major')

root_label = tk.Label(topframe, text="Key:", bg="#222", fg="white", font=("Arial", 12))
root_label.pack(side=tk.LEFT, padx=4)
root_menu = tk.OptionMenu(topframe, selected_root, *NOTE_NAMES)
root_menu.config(bg="#222", fg="white", font=("Arial", 12))
root_menu.pack(side=tk.LEFT, padx=2)

scale_label = tk.Label(topframe, text="Scale:", bg="#222", fg="white", font=("Arial", 12))
scale_label.pack(side=tk.LEFT, padx=4)
scale_menu = tk.OptionMenu(topframe, selected_scale, *SCALE_INTERVALS.keys())
scale_menu.config(bg="#222", fg="white", font=("Arial", 12))
scale_menu.pack(side=tk.LEFT, padx=2)

rec_frame = tk.Frame(topframe, bg="#222")
rec_frame.pack(side=tk.LEFT, padx=10)

record_btn = tk.Button(rec_frame, text="Record", command=toggle_recording, bg="red", fg="white", width=10, font=("Arial", 14, "bold"), padx=10, pady=6, height=2)
record_btn.pack(fill=tk.X, expand=True)

rec_label = tk.Label(rec_frame, text="", fg="red", bg="#222")
rec_label.pack()

def audio_callback(indata, frames, time, status):
    """Callback function to handle incoming audio data"""
    global record_frames
    if status:
        logger.error(f'Audio callback error: {status}')
        return
    # Save the recorded audio chunk
    record_frames.append(indata.copy())

def toggle_recording():
    """Start or stop recording from the microphone"""
    global recording, record_frames, audio_data, audio_sr, audio_filepath, playback_pos
    
    if not recording:  # If we're not recording, start recording
        try:
            # Reset everything
            recording = True
            record_frames.clear()  # Clear any old recording data
            record_btn.config(text="Stop")  # Change button to say Stop
            
            # Start the recording stream with our callback
            stream = sd.InputStream(
                samplerate=FS,
                channels=1,
                callback=audio_callback,
                blocksize=HOP_LENGTH
            )
            stream.start()
            
            # Save the stream so we can stop it later
            record_btn.stream = stream
            
            # Start the blinking "Recording..." label
            flash_recording_label()
            logger.debug("Started recording")
            
        except Exception as e:
            logger.error(f"Recording error: {str(e)}")
            messagebox.showerror("Error", f"Could not start recording: {e}")
            recording = False
            record_btn.config(text="Record")
            return
    else:  # If we are recording, stop recording
        try:
            recording = False
            record_btn.config(text="Record")
            
            # Stop the recording stream
            stream = getattr(record_btn, "stream", None)
            if stream:
                stream.stop()
                stream.close()
                record_btn.stream = None
            
            # Combine all the recorded pieces into one audio file
            if record_frames:  # Only process if we have recorded data
                logger.debug(f"Processing {len(record_frames)} recorded frames")
                recorded_audio = np.concatenate(record_frames, axis=0)
                
                # Generate unique filename with full path and save
                recordings_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "recordings")
                os.makedirs(recordings_dir, exist_ok=True)
                
                filename = os.path.join(recordings_dir, get_recording_filename())
                sf.write(filename, recorded_audio, FS)
                logger.debug(f"Saved recording to {filename}")
                
                # Load the recording we just made
                load_recording(filename)
                record_frames.clear()  # Clear the frames after saving
            else:
                logger.warning("No audio data was recorded")
            
        except Exception as e:
            logger.error(f"Error saving recording: {str(e)}")
            messagebox.showerror("Error", f"Error saving recording: {e}")
            record_btn.config(text="Record")

def flash_recording_label():
    if recording:
        current_text = rec_label.cget("text")
        rec_label.config(text="" if current_text else "Recording...")
        root.after(500, flash_recording_label)
    else:
        rec_label.config(text="")

def load_recording(path):
    global audio_filepath, audio_data, audio_sr, detected_pitches, frame_count, pitch_shifts, playback_pos
    try:
        audio_filepath = path
        audio_data_tmp, audio_sr_tmp = librosa.load(path, sr=FS)
        audio_data = np.array(audio_data_tmp)
        audio_sr = audio_sr_tmp
        detect_pitches()
        pitch_shifts[:] = [0]*frame_count
        undo_stack.clear()
        redo_stack.clear()
        update_graph()
        playback_pos = 0
        update_seek()
        messagebox.showinfo("Loaded", f"Recording loaded from {path}")
    except Exception as e:
        messagebox.showerror("Error", f"Failed to load recording: {e}")

playback_frame = tk.Frame(root, bg="#222")
playback_frame.pack(side=tk.BOTTOM, fill=tk.X)

play_btn = tk.Button(playback_frame, text="Play", width=8)
pause_btn = tk.Button(playback_frame, text="Pause", width=8, state=tk.DISABLED)
stop_btn = tk.Button(playback_frame, text="Restart", width=8)
play_btn.pack(side=tk.LEFT, padx=10, pady=10)
pause_btn.pack(side=tk.LEFT, padx=10, pady=10)
stop_btn.pack(side=tk.LEFT, padx=10, pady=10)

speed_var = tk.DoubleVar(value=1.0)
def speed_changed(event):
    global playback_speed
    playback_speed = speed_var.get()

speed_label = tk.Label(playback_frame, text="Speed:", fg="white", bg="#222")
speed_label.pack(side=tk.LEFT)
speed_slider = tk.Scale(playback_frame, from_=0.5, to=2.0, resolution=0.1, orient=tk.HORIZONTAL,
                        variable=speed_var, command=speed_changed, length=150)
speed_slider.pack(side=tk.LEFT, padx=5)

seek_var = tk.DoubleVar(value=0)
seek_scale = tk.Scale(playback_frame, from_=0, to=100, orient=tk.HORIZONTAL,
                      variable=seek_var, length=400)
seek_scale.pack(side=tk.LEFT, padx=10)

def seek_moved(event=None):
    global playback_pos
    if audio_data is None:
        return
    pos_sec = seek_var.get() / 100 * (len(audio_data) / audio_sr)
    playback_pos = int(pos_sec * audio_sr)
    if playing:
        restart_playback()

seek_scale.bind("<ButtonRelease-1>", seek_moved)

fig, ax = plt.subplots(figsize=(10, 5))
fig.patch.set_facecolor('#111')
ax.set_facecolor('#111')
ax.tick_params(colors='white')
for spine in ax.spines.values():
    spine.set_color('white')
ax.set_title("Pitch Editor with Spectrogram Overlay", color='white')
ax.set_xlabel("Frame")
ax.set_ylabel("Pitch (MIDI / Semitones)")

canvas = FigureCanvasTkAgg(fig, master=root)
canvas.get_tk_widget().pack(side=tk.TOP, fill=tk.BOTH, expand=True)

toolbar = NavigationToolbar2Tk(canvas, root)
toolbar.update()
canvas._tkcanvas.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

pitch_points = []


def detect_pitches():
    global detected_pitches, detected_midi, frame_count, pitch_shifts
    detected_pitches.clear()
    detected_midi.clear()
    if audio_data is None:
        return
    pitches = librosa.yin(audio_data, fmin=librosa.note_to_hz('C2'), fmax=librosa.note_to_hz('C7'), frame_length=FRAME_LENGTH, hop_length=HOP_LENGTH)
    detected_pitches.extend(pitches)
    frame_count = len(detected_pitches)
    detected_midi.extend(librosa.hz_to_midi(pitches))
    if len(pitch_shifts) < frame_count:
        pitch_shifts.extend([0]*(frame_count - len(pitch_shifts)))

def update_graph():
    global pitch_points
    ax.clear()
    ax.set_facecolor('#111')
    ax.set_title("Pitch Editor with Spectrogram Overlay", color='white')
    ax.set_xlabel("Frame")
    ax.set_ylabel("Pitch (MIDI / Semitones)")
    ax.tick_params(colors='white')
    for spine in ax.spines.values():
        spine.set_color('white')

    if audio_data is not None and len(audio_data) > 0:
        S = librosa.stft(audio_data, n_fft=2048)
        S_db = librosa.amplitude_to_db(abs(S), ref=np.max)
        ax.imshow(S_db, origin='lower', aspect='auto', cmap='magma', alpha=0.5,
                  extent=[0, frame_count, 0, 128])

    pitch_points.clear()
    if frame_count > 0:
        ax.plot(range(frame_count), detected_midi, color="lime", linewidth=2, label="Detected Pitch")
        for i in range(frame_count):
            pt = ax.plot(i, detected_midi[i] + pitch_shifts[i], 'go', picker=5)[0]
            pitch_points.append(pt)
        for idx in selected_points:
            if 0 <= idx < len(pitch_points):
                pitch_points[idx].set_markerfacecolor('red')
                pitch_points[idx].set_markersize(10)

    play_frame = int(playback_pos / HOP_LENGTH)
    ax.axvline(play_frame, color='cyan', linewidth=1.5, linestyle='--')

    handles, labels = ax.get_legend_handles_labels()
    if handles:
        ax.legend(loc="upper right")

    canvas.draw_idle()

def apply_key_snap():
    
    if not key_snapping:  # If snapping is turned off, don't do anything
        return
        
    # Figure out what key we're in
    root_note = NOTE_NAMES.index(selected_root.get())  # Like C, D, E, etc.
    scale_type = selected_scale.get()  # Major or Minor
    intervals = SCALE_INTERVALS[scale_type]  # The pattern of notes in our scale
    
    # Go through every note in the song
    for i in range(frame_count):
        base_note = int(round(detected_midi[i]))  # What note we detected
        octave = base_note // 12  # Which octave we're in
        note_in_octave = (base_note - root_note) % 12  # Where in the scale we are
        
        # Find the closest note that's actually in our key
        closest = min(intervals, key=lambda x: abs(x - note_in_octave))
        
        # Calculate the perfect note it should be
        snapped_note = octave * 12 + root_note + closest
        
        # Figure out how much we need to change it
        pitch_shifts[i] = snapped_note - detected_midi[i]
    
    # Update our graph to show the changes
    update_graph()

def on_pick(event):
    global dragging_point, dragging_group, select_start, select_end, drag_start_y, drag_start_shifts
    if event.artist in pitch_points:
        idx = pitch_points.index(event.artist)
        # Shift key allows multi-selection toggle
        shift_pressed = event.guiEvent.state & 0x0001
        if shift_pressed:
            if idx in selected_points:
                selected_points.remove(idx)
            else:
                selected_points.add(idx)
            # Only set dragging_group if more than one point is selected
            dragging_group = len(selected_points) > 1
        else:
            # Only clear selection if not already selected
            if idx not in selected_points or len(selected_points) == 1:
                selected_points.clear()
                selected_points.add(idx)
            dragging_group = len(selected_points) > 1
        dragging_point = idx
        select_start = idx
        select_end = idx
        # Store initial mouse y and pitch shifts for all selected points
        drag_start_y = event.mouseevent.ydata
        drag_start_shifts = {i: pitch_shifts[i] for i in selected_points}
        update_graph()

def on_motion(event):
    global dragging_point, dragging_group, last_mouse_y, pitch_shifts, selected_points, undo_stack, drag_start_y, drag_start_shifts
    if dragging_point is None or event.inaxes != ax or event.ydata is None or drag_start_y is None:
        return
    dy = event.ydata - drag_start_y
    if dragging_group and len(selected_points) > 1:
        for idx in selected_points:
            if idx in drag_start_shifts:
                pitch_shifts[idx] = drag_start_shifts[idx] + dy
    else:
        if dragging_point in drag_start_shifts:
            pitch_shifts[dragging_point] = drag_start_shifts[dragging_point] + dy
    for i in range(frame_count):
        pitch_shifts[i] = max(-20, min(20, pitch_shifts[i]))
    if key_snapping:
        apply_key_snap()
    update_graph()

def on_release(event):
    global dragging_point, dragging_group, last_mouse_y, drag_start_y, drag_start_shifts
    dragging_point = None
    dragging_group = False
    last_mouse_y = None
    drag_start_y = None
    drag_start_shifts = {}

def select_range(start, end):
    selected_points.clear()
    for i in range(min(start, end), max(start, end) + 1):
        if 0 <= i < frame_count:
            selected_points.add(i)
    update_graph()

def on_press(event):
    global select_start, select_end
    if event.inaxes != ax or event.button != 1:
        return
    select_start = int(round(event.xdata))
    select_end = select_start
    select_range(select_start, select_end)

def on_drag(event):
    global select_end
    if select_start is None or event.inaxes != ax:
        return
    select_end = int(round(event.xdata))
    select_range(select_start, select_end)

def on_release_select(event):
    global select_start, select_end
    select_start = None
    select_end = None

def play_audio():
    # Actually playing the song with our pitch changes
    
    global playing, stop_flag, playback_pos, audio_data, pitch_shifts, playback_speed
    blocksize = HOP_LENGTH * 4  # Make chunks bigger for smoother playback
    playing = True
    stop_flag = False
    
    def callback(outdata, frames, time, status):
        # It's what makes the music actually come out of the speakers
        global playback_pos
        
        # If we need to stop or we're at the end
        if stop_flag or playback_pos >= len(audio_data):
            outdata[:] = np.zeros((frames, 1))  # Make silence
            raise sd.CallbackStop()
            
        # Get the next piece of music
        block_end = playback_pos + frames
        chunk = audio_data[playback_pos:block_end]
        if len(chunk) < frames:
            chunk = np.pad(chunk, (0, frames - len(chunk)))  # Add silence if needed
            
        # Figure out which part of the song we're on
        start_frame = playback_pos // HOP_LENGTH
        num_frames = (frames + HOP_LENGTH - 1) // HOP_LENGTH
        
        # Get all the pitch changes we need for this chunk
        current_shifts = pitch_shifts[start_frame:start_frame + num_frames]
        if len(current_shifts) < num_frames:
            current_shifts = list(current_shifts) + [0] * (num_frames - len(current_shifts))
        
        # Use our cool new pitch shifting function! 🎵
        try:
            shifted = apply_pitch_shift(chunk, FS, current_shifts)
        except Exception as e:
            print(f"Oops, something went wrong with pitch shift: {e}")
            shifted = chunk  # If it breaks, just play the original sound
            
        # Send it to the speakers
        out_len = min(len(shifted), frames)
        outdata[:out_len, 0] = shifted[:out_len] * playback_speed
        playback_pos += int(frames * playback_speed)  # Move forward in the song
    with sd.OutputStream(channels=1, samplerate=FS, blocksize=blocksize, callback=callback):
        while playing and not stop_flag:
            sd.sleep(100)

def play():
    global play_thread, playing, stop_flag
    if audio_data is None:
        messagebox.showerror("Error", "Load or record audio first!")
        return
    if playing:
        return
    stop_flag = False
    play_thread = threading.Thread(target=play_audio, daemon=True)
    play_thread.start()
    playing = True
    play_btn.config(state=tk.DISABLED)
    pause_btn.config(state=tk.NORMAL)

def pause():
    global playing, stop_flag
    stop_flag = True
    playing = False
    play_btn.config(state=tk.NORMAL)
    pause_btn.config(state=tk.DISABLED)

def restart_playback():
    global playback_pos
    playback_pos = 0
    if playing:
        pause()
        play()

play_btn.config(command=play)
pause_btn.config(command=pause)
stop_btn.config(command=restart_playback)

def update_seek():
    if audio_data is None or not playing:
        root.after(100, update_seek)
        return
    pos_sec = playback_pos / audio_sr
    dur_sec = len(audio_data) / audio_sr
    val = pos_sec / dur_sec * 100
    seek_var.set(val)
    root.after(100, update_seek)

canvas.mpl_connect('pick_event', on_pick)
canvas.mpl_connect('motion_notify_event', on_motion)
canvas.mpl_connect('button_release_event', on_release)
canvas.mpl_connect('button_press_event', on_press)
canvas.mpl_connect('motion_notify_event', on_drag)
canvas.mpl_connect('button_release_event', on_release_select)

def main():
    global audio_data, audio_sr, audio_filepath, pitch_shifts
    pitch_shifts = []  # Start with no pitch changes
    
    # Update stuff every 100ms 
    root.after(100, update_graph)
    root.after(100, update_seek)
    
    # This makes the window show up and everything work
    root.mainloop()  # The most important line lol

if __name__ == "__main__":
    main()