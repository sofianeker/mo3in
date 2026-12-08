#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
محلّل الأرقام المنطوقة — يحوّل ما يقوله الأستاذ إلى نقاط (0..20 بخطوات 0.25).
يدعم: العربية (فصحى + دارجة جزائرية)، الفرنسية، الإنجليزية.
أمثلة:
  "خمسة عشر أربعة عشر ستة عشر"        -> [15, 14, 16]
  "تلاتة عشر ونص"                       -> [13.5]
  "خمستاش فاصل خمسة وعشرين"             -> [15.25]
  "quinze quatorze et demi seize"       -> [15, 14.5, 16]
  "treize et quart"                     -> [13.25]
  "fifteen fourteen point five"         -> [15, 14.5]
"""

# ---------------- العربية ----------------
AR_UNITS = {
    "صفر": 0, "واحد": 1, "وحدة": 1, "واحدة": 1, "احد": 1,
    "زوج": 2, "اثنان": 2, "اثنين": 2, "اتنين": 2, "ثنين": 2,
    "ثلاثة": 3, "ثلاث": 3, "تلاتة": 3, "تلات": 3,
    "أربعة": 4, "اربعة": 4, "اربع": 4, "ربعة": 4,
    "خمسة": 5, "خمس": 5,
    "ستة": 6, "ست": 6,
    "سبعة": 7, "سبع": 7,
    "ثمانية": 8, "تمانية": 8, "تمنية": 8, "ثماني": 8,
    "تسعة": 9, "تسع": 9,
    "عشرة": 10, "عشر": 10,
}
# المراهقات المنكمشة في الدارجة المغاربية: حداش، طناش، خمستاش...
AR_TEENS_FUSED = {
    "حداش": 11, "احداش": 11, "إحداش": 11, "حضاش": 11, "احضاش": 11,
    "حداعش": 11, "حضاعش": 11,
    "طناش": 12, "اتناش": 12, "اثناش": 12, "طناعش": 12,
    "تلتاش": 13, "تلطاش": 13, "ثلاثتاش": 13, "تلطاعش": 13, "تلاتاعش": 13,
    "ربعتاش": 14, "اربعتاش": 14, "ربعتاعش": 14,
    "خمستاش": 15, "خمسطاش": 15, "خمسطاعش": 15, "خمستاعش": 15,
    "ستاش": 16, "سطاش": 16, "ستتاش": 16, "ستاعش": 16,
    "سبعتاش": 17, "سبعطاش": 17, "سبعطاعش": 17,
    "تمانتاش": 18, "تمنتاش": 18, "ثمنتاش": 18, "ثمانتاش": 18, "تمنطاعش": 18, "ثمنطاعش": 18,
    "تسعتاش": 19, "تسعطاش": 19, "تسعطاعش": 19,
}
AR_TENS = {"عشرون": 20, "عشرين": 20}

def _ar_norm(tok):
    t = tok.strip("،,.؛؛:«»\"'()")
    t = t.replace("إ", "ا").replace("أ", "ا").replace("ة", "ة")
    # أخطاء سمعية شائعة من محركات التعرف: عشرى بدل عشر، تنوين على الكسور
    if t.endswith("عشرى"):
        t = t[:-1]
    if t in ("ونصفن", "ونصفا"):
        t = "ونصف"
    if t in ("وربعن", "وربعا"):
        t = "وربع"
    if t in ("أربعاون", "ارباعون", "أرباعا", "ارباعا"):
        t = "أرباع"
    return t

def _ar_number_at(tokens, i):
    """يحاول قراءة عدد عربي واحد بدءا من الموضع i. يرجع (قيمة, مواضع مستهلكة) أو None."""
    if i >= len(tokens):
        return None
    t = _ar_norm(tokens[i])
    # مراهق منكمش
    if t in AR_TEENS_FUSED:
        return (AR_TEENS_FUSED[t], 1)
    # اثنا (عشر) = 12
    if t in ("اثنا", "إثنا") :
        if i + 1 < len(tokens) and _ar_norm(tokens[i + 1]) in ("عشر", "عشرة"):
            return (12, 2)
        return (12, 1)
    # وحدة/عشرة + عشر (أحد عشر ... تسعة عشر)
    if t in AR_UNITS:
        v = AR_UNITS[t]
        if v >= 1 and v <= 9 and i + 1 < len(tokens) and _ar_norm(tokens[i + 1]) in ("عشر", "عشرة"):
            return (10 + v, 2)
        if t == "عشر" and v == 10:
            return None
        return (v, 1)
    if t in ("عشر", "عشرة"):
        return (10, 1)
    if t in AR_TENS:
        return (20, 1)
    # أرقام مكتوبة بالأرقام: 15 أو 13.5 أو 13,25
    tt = t.replace(",", ".")
    try:
        v = float(tt)
        if 0 <= v <= 20:
            # «4 ت عشر» سمعيا = أربعة عشر: رقم 1-9 يتبعه «عشر» خلال رمزين
            if v == int(v) and 1 <= v <= 9:
                for k in (1, 2):
                    if i + k < len(tokens) and _ar_norm(tokens[i + k]) == "عشر":
                        return (10 + v, k + 1)
            return (v, 1)
    except ValueError:
        pass
    return None

def _ar_fraction(tokens, i, base):
    """كسور بعد العدد: ونص/ونصف/وربع/وثلاثة أرباع/فاصل X. يرجع (قيمة جديدة, مستهلك)."""
    n = len(tokens)
    if i >= n:
        return (base, 0)
    # «و» وحدها + كسر في الكلمة التالية: «خمسطاعش و نص»
    if tokens[i] == "و" and i + 1 < n:
        nt = _ar_norm(tokens[i + 1])
        if nt in ("نص", "نصف"):
            return (base + 0.5, 2)
        if nt == "ربع":
            return (base + 0.25, 2)
        if nt in ("ثلاثة", "تلاتة", "ثلاث") and i + 2 < n and _ar_norm(tokens[i + 2]) in ("أرباع", "ارباع", "أربع", "اربع"):
            return (base + 0.75, 3)
    t = _ar_norm(tokens[i])
    joined = t.lstrip("و") if t.startswith("و") else t
    # فاصل / فاصلة + عدد (نقطة عشرية منطوقة) — يقبل «خمسة وعشرين» = 25
    if t in ("فاصل", "فاصلة", "فاصل،"):
        r = _ar_number_at(tokens, i + 1)
        if r:
            dec, used = r
            # مركّب: وحدة + عشرات (خمسة وعشرين = 25، خمسة وسبعين = 75)
            TENS = {"عشرين": 20, "عشرون": 20, "ثلاثين": 30, "اربعين": 40,
                    "أربعين": 40, "خمسين": 50, "ستين": 60, "سبعين": 70,
                    "ثمانين": 80, "تمانين": 80, "تسعين": 90}
            if dec <= 9 and i + 1 + used < n:
                nt = _ar_norm(tokens[i + 1 + used]).lstrip("و")
                if nt in TENS:
                    dec = TENS[nt] + dec
                    used += 1
            dec = int(dec)
            frac = dec / 100.0 if dec >= 10 else dec / 10.0
            return (round(base + frac, 2), 1 + used)
        return (base, 0)
    if joined in ("نص", "نصف"):
        return (base + 0.5, 1)
    if joined in ("ربع",):
        return (base + 0.25, 1)
    if joined in ("ثلاثة", "تلاتة", "ثلاث") and i + 1 < n and _ar_norm(tokens[i + 1]) in ("أرباع", "ارباع", "أربع", "اربع"):
        return (base + 0.75, 2)
    if t in ("ونص", "ونصف"):
        return (base + 0.5, 1)
    if t == "وربع":
        return (base + 0.25, 1)
    return (base, 0)

def parse_arabic(text):
    tokens = text.replace("،", " ").replace(",", " ").split()
    out = []
    i = 0
    while i < len(tokens):
        r = _ar_number_at(tokens, i)
        if r is None:
            i += 1
            continue
        val, used = r
        i += used
        val, fused = _ar_fraction(tokens, i, val)
        i += fused
        if 0 <= val <= 20:
            out.append(round(val, 2))
    return out

# ---------------- الفرنسية ----------------
FR_WORDS = {
    "zéro": 0, "zero": 0, "un": 1, "une": 1, "deux": 2, "trois": 3,
    "quatre": 4, "cinq": 5, "six": 6, "sept": 7, "huit": 8, "neuf": 9,
    "dix": 10, "onze": 11, "douze": 12, "treize": 13, "quatorze": 14,
    "quinze": 15, "seize": 16, "dix-sept": 17, "dix-huit": 18,
    "dix-neuf": 19, "vingt": 20,
}

def parse_french(text):
    import re
    # الفرنسية تكتب العشري بفاصلة: 12,25 — حوّلها لنقطة قبل التقطيع
    t = re.sub(r"(\d),(\d)", r"\1.\2", text.lower())
    t = t.replace(",", " ").replace(";", " ").replace("-", " ")
    tokens = t.split()
    out = []
    i = 0
    while i < len(tokens):
        tok = tokens[i].strip(".")
        val = None
        if tok == "dix" and i + 1 < len(tokens) and tokens[i + 1] in ("sept", "huit", "neuf"):
            val = 10 + FR_WORDS[tokens[i + 1]]
            i += 2
        elif tok in FR_WORDS:
            val = FR_WORDS[tok]
            i += 1
        else:
            try:
                v = float(tok)
                if 0 <= v <= 20:
                    val = v
                i += 1
            except ValueError:
                i += 1
        if val is None:
            continue
        # كسور فرنسية
        if i < len(tokens) and tokens[i] == "virgule":
            if i + 1 < len(tokens):
                d = FR_WORDS.get(tokens[i + 1])
                used = 1
                if d is None:
                    try: d = int(float(tokens[i + 1]))
                    except ValueError: d = None
                elif d == 20 and i + 2 < len(tokens) and FR_WORDS.get(tokens[i + 2], 99) <= 9:
                    d = 20 + FR_WORDS[tokens[i + 2]]  # vingt-cinq مفكوكة
                    used = 2
                if d is not None:
                    val = round(val + (d / 100.0 if d >= 10 else d / 10.0), 2)
                    i += 1 + used
        elif i + 1 < len(tokens) and tokens[i] == "et":
            nxt = tokens[i + 1]
            if nxt in ("demi", "demie"):
                val += 0.5; i += 2
            elif nxt == "quart":
                val += 0.25; i += 2
            elif nxt == "trois" and i + 2 < len(tokens) and tokens[i + 2].startswith("quart"):
                val += 0.75; i += 3
        elif i < len(tokens) and tokens[i] in ("demi", "demie"):
            val += 0.5; i += 1
        if 0 <= val <= 20:
            out.append(round(val, 2))
    return out

# ---------------- الإنجليزية ----------------
EN_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
    "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
    "nineteen": 19, "twenty": 20,
}

def parse_english(text):
    tokens = text.lower().replace(",", " ").split()
    out = []
    i = 0
    while i < len(tokens):
        tok = tokens[i].strip(".")
        val = None
        if tok in EN_WORDS:
            val = EN_WORDS[tok]; i += 1
        else:
            try:
                v = float(tok)
                if 0 <= v <= 20: val = v
                i += 1
            except ValueError:
                i += 1
        if val is None:
            continue
        if i < len(tokens) and tokens[i] in ("point",):
            # أرقام بعد النقطة: رقمًا رقمًا (two five = .25) أو «twenty five» = .25
            digits = ""
            j = i + 1
            while j < len(tokens) and (tokens[j] in EN_WORDS or tokens[j].isdigit()):
                w = tokens[j]
                d = EN_WORDS.get(w, None)
                if d is None:
                    if digits == "":
                        digits = w
                        j += 1
                    break
                if d >= 10:
                    if digits == "" and w == "twenty" and j + 1 < len(tokens) \
                            and EN_WORDS.get(tokens[j + 1], 99) <= 9:
                        digits = str(20 + EN_WORDS[tokens[j + 1]])
                        j += 2
                    break  # عدد كبير = النقطة التالية، توقف
                digits += str(d)
                j += 1
            if digits:
                val = round(val + int(digits) / (10 ** len(digits)), 2)
                i = j
        elif i + 2 < len(tokens) and tokens[i] == "and" and tokens[i + 1] == "a":
            if tokens[i + 2] == "half":
                val += 0.5; i += 3
            elif tokens[i + 2] == "quarter":
                val += 0.25; i += 3
        elif i + 1 < len(tokens) and tokens[i] == "and" and tokens[i + 1] == "half":
            val += 0.5; i += 2
        if 0 <= val <= 20:
            out.append(round(val, 2))
    return out

# ---------------- الدخول الموحّد ----------------
def parse_marks(text, lang="ar"):
    """نص منطوق -> قائمة نقاط. lang: ar | fr | en | auto"""
    if lang == "fr":
        return parse_french(text)
    if lang == "en":
        return parse_english(text)
    if lang == "auto":
        # العربية فيها حروف عربية؛ غيرها جرّب الفرنسية ثم الإنجليزية وخذ الأطول
        if any("\u0600" <= ch <= "\u06FF" for ch in text):
            return parse_arabic(text)
        fr, en = parse_french(text), parse_english(text)
        return fr if len(fr) >= len(en) else en
    return parse_arabic(text)
