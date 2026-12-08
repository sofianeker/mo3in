#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
مُعين — محرك حجز النقاط
يفتح ملف «وثيقة حجز النقاط» الرسمي (xlsx أو xls القديم)، يعمّر:
  E = التقييم المستمر، F = معدل الفروض، G = الاختبار
ويحسب المعدل (E + F + 2G) / 4 ويكتب تلقائيا:
  H = التقديرات، I = الإرشادات
لا يمسّ أي خلية أخرى: الترويسات والأكواد وأسماء التلاميذ تبقى كما هي.
"""
import os

# ---------- السلّم المعتمد (قابل للتعديل من الواجهة لاحقا) ----------
def appreciation(avg):
    """التقدير حسب المعدل."""
    if avg >= 16: return "ممتاز"
    if avg >= 14: return "جيد"
    if avg >= 12: return "حسن"
    if avg >= 10: return "متوسط"
    return "ضعيف"

def guidance(avg):
    """الإرشاد حسب المعدل."""
    if avg >= 16: return "واصل، أحسنت"
    if avg >= 14: return "واصل"
    if avg >= 12: return "واصل مع مزيد من التركيز"
    if avg >= 10: return "يحتاج إلى التركيز"
    return "يحتاج إلى التركيز والمتابعة"

def average(e, f, g):
    return round((e + f + 2 * g) / 4.0, 2)

def parse_mark(text):
    """نص -> نقطة بين 0 و20 أو None إذا غير صالح. يقبل الفاصلة العربية والأوروبية."""
    if text is None: return None
    t = str(text).strip().replace(",", ".").replace("٫", ".")
    if t == "": return None
    try: v = float(t)
    except ValueError: return None
    if v < 0 or v > 20: return None
    return v

# ---------- كشف أوراق الأفواج ----------
def is_class_sheet(first_cells):
    """ورقة فوج إذا كان سطر الأكواد (الصف 7) يبدأ بـ matricule."""
    return bool(first_cells) and str(first_cells[0]).strip() == "matricule"

def detect_columns(codes):
    """من سطر الأكواد (الصف 7) نستخرج الأعمدة (ترقيم يبدأ من 1):
    أعمدة النقاط الثلاثة = التي تسبق obs مباشرة، التقديرات = عمود obs،
    الإرشادات = عمود cons إن وُجد (موجود في الثانوي، غائب في المتوسط)."""
    codes = [str(c).strip() if c is not None else "" for c in codes]
    obs = codes.index("obs") + 1 if "obs" in codes else 8
    cons = codes.index("cons") + 1 if "cons" in codes else None
    return dict(e=obs - 3, f=obs - 2, g=obs - 1, h=obs, i=cons)

# ---------- xlsx ----------
class XlsxBook:
    def __init__(self, path):
        import openpyxl
        self.path = path
        self.wb = openpyxl.load_workbook(path)
        self.sheets = []
        for ws in self.wb.worksheets:
            a7 = ws["A7"].value
            if a7 and str(a7).strip() == "matricule":
                title = ws["A5"].value or ws.title
                self.sheets.append((ws.title, str(title)))
        self.ws = None

    def open_sheet(self, name):
        self.ws = self.wb[name]
        codes = [self.ws.cell(row=7, column=c).value for c in range(1, 13)]
        self.cols = detect_columns(codes)
        students = []
        r = 9
        while self.ws.cell(row=r, column=1).value not in (None, ""):
            students.append(dict(row=r,
                                 nom=self.ws.cell(row=r, column=2).value or "",
                                 prenom=self.ws.cell(row=r, column=3).value or "",
                                 e=self.ws.cell(row=r, column=self.cols["e"]).value,
                                 f=self.ws.cell(row=r, column=self.cols["f"]).value,
                                 g=self.ws.cell(row=r, column=self.cols["g"]).value))
            r += 1
        return students

    def set_marks(self, row, e, f, g):
        avg = average(e, f, g)
        c = self.cols
        self.ws.cell(row=row, column=c["e"]).value = e
        self.ws.cell(row=row, column=c["f"]).value = f
        self.ws.cell(row=row, column=c["g"]).value = g
        self.ws.cell(row=row, column=c["h"]).value = appreciation(avg)
        if c["i"]:
            self.ws.cell(row=row, column=c["i"]).value = guidance(avg)
        return avg

    def save(self, out_path):
        self.wb.save(out_path)

# ---------- xls القديم (Excel 97-2003) ----------
class XlsBook:
    def __init__(self, path):
        import xlrd
        self.path = path
        self.rb = xlrd.open_workbook(path, formatting_info=True)
        self.sheets = []
        for i in range(self.rb.nsheets):
            sh = self.rb.sheet_by_index(i)
            if sh.nrows >= 7 and str(sh.cell_value(6, 0)).strip() == "matricule":
                title = sh.cell_value(4, 0) if sh.nrows >= 5 else sh.name
                self.sheets.append((sh.name, str(title)))
        self.wb = None
        self.ws = None

    def open_sheet(self, name):
        from xlutils.copy import copy as xl_copy
        if self.wb is None:
            self.wb = xl_copy(self.rb)
        idx = self.rb.sheet_names().index(name)
        self.ws = self.wb.get_sheet(idx)
        sh = self.rb.sheet_by_index(idx)
        codes = [sh.cell_value(6, c) if c < sh.ncols else None for c in range(12)]
        cols1 = detect_columns(codes)
        self.cols = {k: (v - 1 if v else None) for k, v in cols1.items()}
        students = []
        r = 8  # صف 9 بترقيم صفر
        while r < sh.nrows and str(sh.cell_value(r, 0)).strip() != "":
            def num(c):
                v = sh.cell_value(r, c)
                return v if isinstance(v, (int, float)) and v != "" else None
            students.append(dict(row=r + 1, nom=sh.cell_value(r, 1),
                                 prenom=sh.cell_value(r, 2),
                                 e=num(self.cols["e"]), f=num(self.cols["f"]),
                                 g=num(self.cols["g"])))
            r += 1
        return students

    def set_marks(self, row, e, f, g):
        avg = average(e, f, g)
        c = self.cols
        w = self.ws
        w.write(row - 1, c["e"], e)
        w.write(row - 1, c["f"], f)
        w.write(row - 1, c["g"], g)
        w.write(row - 1, c["h"], appreciation(avg))
        if c["i"] is not None:
            w.write(row - 1, c["i"], guidance(avg))
        return avg

    def save(self, out_path):
        self.wb.save(out_path)

def open_book(path):
    ext = os.path.splitext(path)[1].lower()
    if ext == ".xls":
        return XlsBook(path)
    return XlsxBook(path)
