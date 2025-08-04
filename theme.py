import tkinter as tk  # This is like the main UI library that comes with Python
from tkinter import font  # For making text look fancy

def style_button(btn):
    # Make buttons look awesome with a bigger font
    btn.config(font=("Arial", 14, "bold"), padx=10, pady=6, height=2)  # Arial looks way better than Times New Roman
    btn.update_idletasks()  # This makes sure everything updates properly

def style_label(lbl):
    # Style the text labels to match the buttons
    lbl.config(font=("Arial", 12, "bold"))
    lbl.update_idletasks()  # Always gotta update or weird stuff happens

def style_frame(frame):
    frame.config(bg="#222")  # This is like a dark gray color I found online
