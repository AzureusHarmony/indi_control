import wave
import pyaudio
import os
import numpy as np

CHUNK = 1024
FORMAT = pyaudio.paInt16
CHANNELS = 1
RATE = 16000
RECORD_SECONDS = 1
p = pyaudio.PyAudio()
stream = p.open(format=FORMAT,
                channels = CHANNELS,
                rate=RATE,
                input=True,
                frames_per_buffer=CHUNK)

def calculate_peak(audio_data):
    data = np.frombuffer(audio_data, dtype=np.int16)
    peak = np.max(np.abs(data))
    return peak


def Record_buffer():
    frames = []
    for i in range(0, int(RATE / CHUNK * RECORD_SECONDS / 2)):
        data = stream.read(CHUNK)
        frames.append(data)
    return b''.join(frames)

def Save_File(filename, frames):
    wf = wave.open(filename, 'wb')
    wf.setnchannels(CHANNELS)
    wf.setsampwidth(p.get_sample_size(FORMAT))
    wf.setframerate(RATE)
    wf.writeframes(frames)
    wf.close()

def Record(filename):
    frames = []
    wf = wave.open(filename, 'wb')
    wf.setnchannels(CHANNELS)
    wf.setsampwidth(p.get_sample_size(FORMAT))
    wf.setframerate(RATE)
    for i in range(0, int(RATE / CHUNK * RECORD_SECONDS)):
        data = stream.read(CHUNK)
        frames.append(data)
    wf.writeframes(b''.join(frames))
    wf.close()

if __name__ == "__main__":
    if not os.path.exists("audios/recordings"):
        os.makedirs("audios/recordings")

    input("Press Enter to start recording for 1 second...")
    Record("audios/recordings/mysample.wav")
    # Record("tmp/snap_test.wav")
    stream.stop_stream()
    stream.close()
    p.terminate()