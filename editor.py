import matplotlib
matplotlib.use("TkAgg")  # This makes the graphs show up in a window
import matplotlib.pyplot as plt  # For making those cool graphs
import librosa  # This one helps with music stuff
import numpy as np  # Math stuff that my teacher taught us about
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk  # More graph stuff

class PitchEditor:  # This is like the main part that does all the cool stuff
    def __init__(self, root, audio_data, detected_midi, pitch_shifts, frame_count, playback_pos, HOP_LENGTH, selected_points):
        self.root = root  # This is like the main window
        self.audio_data = audio_data  # This is the actual song
        self.detected_midi = detected_midi  # The notes that the computer found
        self.pitch_shifts = pitch_shifts  # How much we want to change each note
        self.frame_count = frame_count  # How many pieces we split the song into
        self.playback_pos = playback_pos  # Where we are in the song
        self.HOP_LENGTH = HOP_LENGTH  # This is some weird number that makes everything work
        self.selected_points = selected_points  # Which notes we picked to change
        self.fig, self.ax = plt.subplots(figsize=(10, 5))
        self.fig.patch.set_facecolor('#111')
        self.ax.set_facecolor('#111')
        self.ax.tick_params(colors='white')
        for spine in self.ax.spines.values():
            spine.set_color('white')
        self.ax.set_title("Pitch Editor with Spectrogram Overlay", color='white')
        self.ax.set_xlabel("Frame")
        self.ax.set_ylabel("Pitch (MIDI / Semitones)")
        self.canvas = FigureCanvasTkAgg(self.fig, master=self.root)
        self.canvas.get_tk_widget().pack(side='top', fill='both', expand=True)
        self.toolbar = NavigationToolbar2Tk(self.canvas, self.root)
        self.toolbar.update()
        self.canvas._tkcanvas.pack(side='top', fill='both', expand=True)
        self.pitch_points = []

    def update_graph(self, playback_pos=None):
        # This function makes the graph look cool and updates it
        self.ax.clear()  # Erase everything first
        self.ax.set_facecolor('#111')  # Dark mode because it looks cooler
        self.ax.set_title("Pitch Editor with Spectrogram Overlay", color='white')  # Title in white
        self.ax.set_xlabel("Frame")  # This shows where we are in the song
        self.ax.set_ylabel("Pitch (MIDI / Semitones)")  # How high or low the notes are
        self.ax.tick_params(colors='white')  # Make the numbers white too
        for spine in self.ax.spines.values():  # Make all the lines around the graph white
            spine.set_color('white')  # I learned about this in Mr. Wilson's class
        if self.audio_data is not None:
            S = librosa.stft(self.audio_data, n_fft=2048)
            S_db = librosa.amplitude_to_db(abs(S), ref=np.max)
            self.ax.imshow(S_db, origin='lower', aspect='auto', cmap='magma', alpha=0.5,
                      extent=[0, self.frame_count, 0, 128])
        self.pitch_points.clear()
        if self.frame_count > 0:
            self.ax.plot(range(self.frame_count), self.detected_midi, color="lime", linewidth=2, label="Detected Pitch")
            for i in range(self.frame_count):
                pt = self.ax.plot(i, self.detected_midi[i] + self.pitch_shifts[i], 'go', picker=5)[0]
                self.pitch_points.append(pt)
            for idx in self.selected_points:
                if 0 <= idx < len(self.pitch_points):
                    self.pitch_points[idx].set_markerfacecolor('red')
                    self.pitch_points[idx].set_markersize(10)
        play_frame = int((playback_pos if playback_pos is not None else self.playback_pos) / self.HOP_LENGTH)
        self.ax.axvline(play_frame, color='cyan', linewidth=1.5, linestyle='--')
        handles, labels = self.ax.get_legend_handles_labels()
        if handles:
            self.ax.legend(loc="upper right")
        self.canvas.draw_idle()
import tkinter as tk
from tkinter import filedialog, messagebox
import librosa
import numpy as np
import threading
import sounddevice as sd
import matplotlib
matplotlib.use("TkAgg")
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import matplotlib.pyplot as plt
from utils import detect_pitches

FS = 44100
HOP_LENGTH = 512

class PitchEditor:
    def __init__(self, master):
        self.master = master
        self.audio_data = None
        self.audio_sr = FS
        self.detected_midi = []
        self.pitch_shifts = []
        self.frame_count = 0
        self.play_thread = None
        self.stop_flag = False
        self.playback_pos = 0
        self.playback_line = None
        self.dragging_point = None
        self.pitch_points = []

        self.frame = tk.Frame(master, bg="#111")
        self.frame.pack(fill=tk.BOTH, expand=True)

        self.play_btn = tk.Button(self.frame, text="Play", command=self.play, bg="blue", fg="white")
        self.play_btn.pack(side=tk.LEFT, padx=5, pady=5)

        self.stop_btn = tk.Button(self.frame, text="Stop", command=self.stop, bg="gray", fg="white")
        self.stop_btn.pack(side=tk.LEFT, padx=5, pady=5)

        self.fig, self.ax = plt.subplots(figsize=(10, 5))
        self.ax.set_facecolor('#111')
        self.canvas = FigureCanvasTkAgg(self.fig, master=self.frame)
        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)

        self.canvas.mpl_connect('pick_event', self.on_pick)
        self.canvas.mpl_connect('motion_notify_event', self.on_motion)
        self.canvas.mpl_connect('button_release_event', self.on_release)

    def load_audio(self, audio):
        self.audio_data = audio
        pitches, midi_vals = detect_pitches(audio)
        self.detected_midi = midi_vals
        self.frame_count = len(midi_vals)
        self.pitch_shifts = [0] * self.frame_count
        self.update_graph()

    def update_graph(self):
        self.ax.clear()
        self.ax.set_facecolor('#111')
        self.ax.set_title("Pitch Editor", color='white')
        self.ax.tick_params(colors='white')
        for spine in self.ax.spines.values():
            spine.set_color('white')

        if self.audio_data is not None and len(self.detected_midi) > 0:
            self.ax.plot(range(self.frame_count), self.detected_midi, color="lime", linewidth=2)
            self.pitch_points.clear()
            for i in range(self.frame_count):
                pt = self.ax.plot(i, self.detected_midi[i] + self.pitch_shifts[i], 'go', picker=5)[0]
                self.pitch_points.append(pt)

        if self.playback_line is not None:
            try:
                self.playback_line.remove()
            except:
                pass
        play_frame = int(self.playback_pos / HOP_LENGTH)
        self.playback_line = self.ax.axvline(play_frame, color='cyan', linewidth=1.5, linestyle='--')

        self.canvas.draw_idle()

    def on_pick(self, event):
        # This is what happens when you click on one of the green dots
        if event.artist in self.pitch_points:
            self.dragging_point = self.pitch_points.index(event.artist)  # Remember which dot we clicked

    def on_motion(self, event):
        # This is for when you drag the dots up and down to change the pitch
        if self.dragging_point is None or event.inaxes != self.ax or event.ydata is None:
            return
        self.pitch_shifts[self.dragging_point] = event.ydata - self.detected_midi[self.dragging_point]
        self.update_graph()  # Update the screen so we can see what we're doing

    def on_release(self, event):
        # When you let go of the mouse, stop dragging
        self.dragging_point = None  # Reset everything back to normal

    def play_audio(self):
        # This is the complicated part that actually plays the music
        blocksize = 1024  # Some number that makes the sound work right
        self.stop_flag = False  # This is like a light switch for the music
        self.playback_pos = 0  # Start from the beginning

        def callback(outdata, frames, time, status):
            # This function runs super fast to make the music play smoothly
            if self.stop_flag or self.playback_pos >= len(self.audio_data):
                outdata[:] = np.zeros((frames, 1))  # If we're done, make silence
                raise sd.CallbackStop()
            block_end = self.playback_pos + frames
            chunk = self.audio_data[self.playback_pos:block_end]  # Get the next piece of music
            if len(chunk) < frames:
                chunk = np.pad(chunk, (0, frames - len(chunk)))  # Add some silence if needed
            outdata[:len(chunk), 0] = chunk
            self.playback_pos += frames  # Move forward in the song
            self.update_graph()  # Update that cool blue line that shows where we are

        with sd.OutputStream(channels=1, samplerate=FS, blocksize=blocksize, callback=callback):
            while not self.stop_flag:
                sd.sleep(100)

    def play(self):
        if self.audio_data is None:
            messagebox.showerror("Error", "No audio loaded!")
            return
        self.play_thread = threading.Thread(target=self.play_audio, daemon=True)
        self.play_thread.start()

    def stop(self):
        self.stop_flag = True
