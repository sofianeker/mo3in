#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
الإملاء الصوتي في «مُعين»:
يسجّل صوت الأستاذ من الميكروفون، يحوّله لنص بـ Whisper (محلي، بلا إنترنت)،
ثم يحوّل النص إلى نقاط بـ markwords. النموذج المستعمل: base مع تلميح أرقام.
"""
import os
import sys
import numpy as np

PROMPTS = {
    "ar": "نقاط التلاميذ: صفر، واحد، اثنان، ثلاثة، أربعة، خمسة، ستة، سبعة، ثمانية، تسعة، عشرة، أحد عشر، اثنا عشر، ثلاثة عشر، أربعة عشر، خمسة عشر، ستة عشر، سبعة عشر، ثمانية عشر، تسعة عشر، عشرون، ونصف، وربع، وثلاثة أرباع، فاصل",
    "fr": "Notes des élèves : zéro, un, deux, trois, quatre, cinq, six, sept, huit, neuf, dix, onze, douze, treize, quatorze, quinze, seize, dix-sept, dix-huit, dix-neuf, vingt, et demi, et quart, virgule",
    "en": "Student marks: zero, one, two, three, four, five, six, seven, eight, nine, ten, eleven, twelve, thirteen, fourteen, fifteen, sixteen, seventeen, eighteen, nineteen, twenty, and a half, and a quarter, point",
}

_model = None

def _model_dir():
    # داخل الـ exe المجمّع: مجلد model بجانب البرنامج؛ في التطوير: ./model
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    p = os.path.join(base, "model")
    return p if os.path.isdir(p) else "base"

def get_model():
    global _model
    if _model is None:
        from faster_whisper import WhisperModel
        _model = WhisperModel(_model_dir(), device="cpu", compute_type="int8")
    return _model

def transcribe(audio_f32, lang):
    """مصفوفة صوت 16kHz أحادية -> (نص، نقاط)"""
    from markwords import parse_marks
    segs, _info = get_model().transcribe(
        audio_f32, language=lang, beam_size=5, initial_prompt=PROMPTS[lang],
        vad_filter=True)
    text = "".join(s.text for s in segs).strip()
    return text, parse_marks(text, lang)

class Recorder:
    """تسجيل بسيط: يبدأ، ويتوقف تلقائيا عند سكوت 1.4 ثانية بعد الكلام (حتى 9 ثوانٍ)."""
    def __init__(self, samplerate=16000):
        self.sr = samplerate
        self.frames = []
        self.stream = None
        self._silent = 0
        self._spoke = False

    def start(self, on_done):
        import sounddevice as sd
        self.frames = []
        self._silent = 0
        self._spoke = False
        self.on_done = on_done

        def callback(indata, frames, time_info, status):
            self.frames.append(indata.copy())
            level = float(np.abs(indata).mean())
            if level > 0.012:
                self._spoke = True
                self._silent = 0
            elif self._spoke:
                self._silent += frames
                if self._silent > int(self.sr * 1.4):
                    self.stop()

        self.stream = sd.InputStream(samplerate=self.sr, channels=1,
                                     dtype="float32", callback=callback,
                                     blocksize=2048)
        self.stream.start()
        # حد أقصى 9 ثوانٍ
        import threading
        threading.Timer(9.0, self.stop).start()

    def stop(self):
        if self.stream is None:
            return
        try:
            self.stream.stop()
            self.stream.close()
        except Exception:
            pass
        self.stream = None
        audio = (np.concatenate(self.frames).flatten()
                 if self.frames else np.zeros(0, dtype=np.float32))
        cb, self.on_done = self.on_done, None
        if cb:
            cb(audio)
