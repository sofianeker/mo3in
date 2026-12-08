#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
مُعين — مساعد حجز النقاط للأساتذة (واجهة)
يفتح ملف «وثيقة حجز النقاط» الرسمي (xlsx / xls)، يعمّر النقاط بسرعة،
ويحسب المعدل والتقديرات والإرشادات تلقائيا. يعمل دون إنترنت ودون Excel.
"""
import os
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from engine import open_book, parse_mark, average, appreciation, guidance

LANGS = {"العربية": "ar", "Français": "fr", "English": "en"}

FONT = ("Segoe UI", 12)
FONT_BIG = ("Segoe UI", 15, "bold")
FONT_NAME = ("Segoe UI", 16, "bold")


class Mo3inApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("مُعين — مساعد حجز النقاط")
        self.geometry("760x520")
        self.minsize(680, 460)
        self.book = None
        self.book_path = None
        self.students = []
        self.idx = 0
        self.sheet_name = None
        self._build_ui()

    # ---------------- الواجهة ----------------
    def _build_ui(self):
        top = tk.Frame(self)
        top.pack(fill="x", padx=10, pady=8)
        tk.Button(top, text="📂 فتح ملف حجز النقاط", font=FONT,
                  command=self.open_file).pack(side="right")
        self.file_lbl = tk.Label(top, text="لم يُفتح أي ملف بعد", font=FONT, fg="#555")
        self.file_lbl.pack(side="right", padx=10)

        row = tk.Frame(self)
        row.pack(fill="x", padx=10)
        tk.Label(row, text="الفوج:", font=FONT).pack(side="right")
        self.sheet_box = ttk.Combobox(row, font=FONT, state="readonly", width=70)
        self.sheet_box.pack(side="right", padx=6)
        self.sheet_box.bind("<<ComboboxSelected>>", lambda e: self.load_sheet())

        self.name_lbl = tk.Label(self, text="—", font=FONT_NAME, fg="#0b5394")
        self.name_lbl.pack(pady=(16, 2))
        self.progress_lbl = tk.Label(self, text="", font=FONT, fg="#666")
        self.progress_lbl.pack()

        form = tk.Frame(self)
        form.pack(pady=10)
        self.entries = {}
        fields = [("g", "الاختبار /20"), ("f", "معدل الفروض /20"), ("e", "التقييم المستمر /20")]
        for key, label in fields:
            col = tk.Frame(form)
            col.pack(side="right", padx=14)
            tk.Label(col, text=label, font=FONT).pack()
            ent = tk.Entry(col, font=("Segoe UI", 16), width=7, justify="center")
            ent.pack()
            ent.bind("<KeyRelease>", lambda e: self.refresh_preview())
            ent.bind("<Return>", lambda e: self.next_student())
            self.entries[key] = ent

        self.result_lbl = tk.Label(self, text="", font=FONT_BIG, fg="#1e7d32")
        self.result_lbl.pack(pady=4)

        voice_row = tk.Frame(self)
        voice_row.pack(pady=2)
        tk.Label(voice_row, text="لغة الإملاء:", font=FONT).pack(side="right")
        self.lang_box = ttk.Combobox(voice_row, font=FONT, state="readonly",
                                     width=12, values=list(LANGS.keys()))
        self.lang_box.current(0)
        self.lang_box.pack(side="right", padx=6)
        self.mic_btn = tk.Button(voice_row, text="🎙 املِ النقاط بالصوت", font=FONT_BIG,
                                 bg="#0b5394", fg="white", command=self.voice_entry)
        self.mic_btn.pack(side="right", padx=8)
        self.heard_lbl = tk.Label(self, text="", font=("Segoe UI", 11), fg="#555")
        self.heard_lbl.pack()

        nav = tk.Frame(self)
        nav.pack(pady=6)
        tk.Button(nav, text="التالي ⏎", font=FONT, width=12,
                  command=self.next_student).pack(side="right", padx=6)
        tk.Button(nav, text="السابق", font=FONT, width=12,
                  command=self.prev_student).pack(side="right", padx=6)
        tk.Button(nav, text="تخطي (بدون نقاط)", font=FONT, width=16,
                  command=self.skip_student).pack(side="right", padx=6)

        tk.Button(self, text="💾 حفظ الملف المعبّأ", font=FONT_BIG, bg="#1e7d32", fg="white",
                  command=self.save_file).pack(pady=12)
        tk.Label(self, text="المعدل = (التقييم المستمر + معدل الفروض + الاختبار × 2) ÷ 4 — "
                            "التقديرات والإرشادات تُكتب تلقائيا",
                 font=("Segoe UI", 10), fg="#777").pack(side="bottom", pady=6)

    # ---------------- المنطق ----------------
    def open_file(self):
        path = filedialog.askopenfilename(
            title="اختر ملف حجز النقاط",
            filetypes=[("ملفات Excel", "*.xlsx *.xls"), ("كل الملفات", "*.*")])
        if not path:
            return
        try:
            self.book = open_book(path)
        except Exception as ex:
            messagebox.showerror("خطأ", f"تعذّر فتح الملف:\n{ex}")
            return
        if not self.book.sheets:
            messagebox.showwarning("تنبيه", "لم أجد أي ورقة فوج في هذا الملف "
                                   "(يجب أن يكون ملف وثيقة حجز النقاط الرسمي).")
            return
        self.book_path = path
        self.file_lbl.config(text=os.path.basename(path))
        labels = [f"{code} — {title}" for code, title in self.book.sheets]
        self.sheet_box["values"] = labels
        self.sheet_box.current(0)
        self.load_sheet()

    def load_sheet(self):
        sel = self.sheet_box.current()
        if sel < 0 or self.book is None:
            return
        self.sheet_name = self.book.sheets[sel][0]
        self.students = self.book.open_sheet(self.sheet_name)
        self.idx = 0
        # القفز لأول تلميذ بلا نقاط
        for i, st in enumerate(self.students):
            if st["e"] is None:
                self.idx = i
                break
        self.show_student()

    def show_student(self):
        if not self.students:
            self.name_lbl.config(text="لا يوجد تلاميذ في هذا الفوج")
            return
        st = self.students[self.idx]
        self.name_lbl.config(text=f"{st['nom']} {st['prenom']}")
        filled = sum(1 for s in self.students if s["e"] is not None)
        self.progress_lbl.config(
            text=f"التلميذ {self.idx + 1} من {len(self.students)} — تمت تعبئة {filled}")
        for key in ("e", "f", "g"):
            self.entries[key].delete(0, "end")
            if st[key] is not None:
                self.entries[key].insert(0, str(st[key]))
        self.refresh_preview()
        self.entries["e"].focus_set()
        self.entries["e"].select_range(0, "end")

    def read_marks(self):
        vals = {}
        for key in ("e", "f", "g"):
            raw = self.entries[key].get()
            if raw.strip() == "":
                vals[key] = None
            else:
                v = parse_mark(raw)
                if v is None:
                    return None
                vals[key] = v
        return vals

    def refresh_preview(self):
        vals = self.read_marks()
        if vals is None:
            self.result_lbl.config(text="⚠ نقطة غير صالحة (بين 0 و20)", fg="#c62828")
            return
        if None in vals.values():
            self.result_lbl.config(text="", fg="#1e7d32")
            return
        avg = average(vals["e"], vals["f"], vals["g"])
        txt = f"المعدل: {avg} — التقدير: {appreciation(avg)}"
        if getattr(getattr(self, "book", None), "cols", {}).get("i"):
            txt += f" — الإرشاد: {guidance(avg)}"
        self.result_lbl.config(text=txt, fg="#1e7d32")

    def commit(self):
        """حفظ نقاط التلميذ الحالي في الكتاب. يرجع False عند خطأ."""
        vals = self.read_marks()
        if vals is None:
            messagebox.showwarning("تنبيه", "نقطة غير صالحة: يجب أن تكون بين 0 و20.")
            return False
        st = self.students[self.idx]
        if None in vals.values():
            return True  # خانات فارغة = لا شيء يُكتب
        self.book.set_marks(st["row"], vals["e"], vals["f"], vals["g"])
        st.update(vals)
        return True

    def next_student(self):
        if not self.students:
            return
        if not self.commit():
            return
        if self.idx < len(self.students) - 1:
            self.idx += 1
            self.show_student()
        else:
            self.show_student()
            messagebox.showinfo("تم", "وصلت لآخر تلميذ في هذا الفوج. "
                                "اختر فوجا آخر أو احفظ الملف.")

    def prev_student(self):
        if self.students and self.idx > 0:
            self.commit()
            self.idx -= 1
            self.show_student()

    def skip_student(self):
        if self.students and self.idx < len(self.students) - 1:
            self.idx += 1
            self.show_student()

    # ---------------- الإملاء الصوتي ----------------
    def voice_entry(self):
        if not self.students:
            messagebox.showwarning("تنبيه", "افتح ملف حجز النقاط واختر فوجا أولا.")
            return
        try:
            from voice import Recorder
        except Exception as ex:
            messagebox.showerror("خطأ", f"مكوّن الصوت غير متاح:\n{ex}")
            return
        lang = LANGS[self.lang_box.get()]
        self.mic_btn.config(text="🔴 ...استمع — تكلّم الآن", state="disabled")
        self.heard_lbl.config(text="قل النقاط الثلاثة: التقييم، الفروض، الاختبار")

        def on_audio(audio):
            def work():
                try:
                    from voice import transcribe
                    text, marks = transcribe(audio, lang)
                except Exception as ex:
                    self.after(0, lambda: self._voice_failed(f"خطأ في التعرف: {ex}"))
                    return
                self.after(0, lambda: self._voice_done(text, marks))
            threading.Thread(target=work, daemon=True).start()

        try:
            Recorder().start(on_audio)
        except Exception as ex:
            self.mic_btn.config(text="🎙 املِ النقاط بالصوت", state="normal")
            messagebox.showerror("خطأ", f"تعذّر فتح الميكروفون:\n{ex}")

    def _voice_failed(self, msg):
        self.mic_btn.config(text="🎙 املِ النقاط بالصوت", state="normal")
        self.heard_lbl.config(text=msg)

    def _voice_done(self, text, marks):
        self.mic_btn.config(text="🎙 املِ النقاط بالصوت", state="normal")
        if len(marks) != 3:
            self.heard_lbl.config(
                text=f"سمعت: «{text}» — فهمت {len(marks)} نقطة فقط. أعد الإملاء بوضوح.")
            self.bell()
            return
        self.heard_lbl.config(text=f"سمعت: «{text}»")
        for key, v in zip(("e", "f", "g"), marks):
            self.entries[key].delete(0, "end")
            self.entries[key].insert(0, str(v))
        self.refresh_preview()
        self.after(350, self.next_student)

    def save_file(self):
        if self.book is None:
            messagebox.showwarning("تنبيه", "افتح ملف حجز النقاط أولا.")
            return
        self.commit()
        base, ext = os.path.splitext(self.book_path)
        out = filedialog.asksaveasfilename(
            title="حفظ الملف المعبّأ",
            initialfile=os.path.basename(base) + "_معبأ" + ext,
            defaultextension=ext,
            filetypes=[("ملفات Excel", "*" + ext)])
        if not out:
            return
        try:
            self.book.save(out)
        except Exception as ex:
            messagebox.showerror("خطأ", f"تعذّر الحفظ:\n{ex}")
            return
        messagebox.showinfo("تم الحفظ", f"حُفظ الملف المعبّأ:\n{out}\n\n"
                              "هذا هو الملف الذي ترفعه في المنصة.")


if __name__ == "__main__":
    Mo3inApp().mainloop()
