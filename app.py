import base64, hmac, json, os, re, random, time, uuid, datetime as dt
import requests
from pathlib import Path
import pandas as pd
import streamlit as st

st.set_page_config(page_title="Latihan SKD CPNS 2026", page_icon="📝", layout="wide")
HIST = Path("riwayat.json")
BANK_AI = Path("bank_ai.json")
JUMLAH = {"TWK": 30, "TIU": 35, "TKP": 45}          # Kepmenpan 674/2026
MAKS = {"TWK": 150, "TIU": 175, "TKP": 225}
AMBANG = {"TWK": 65, "TIU": 80, "TKP": 166}
IDEAL = {"TWK": 35, "TIU": 65, "TKP": 50}            # detik per soal (target)
DETIK_SOAL = 100 * 60 / 110
S = st.session_state

# ---------------- Generator soal TIU (selalu baru tiap hari) ----------------
def opts_num(r, c, fmt=str):
    d = set()
    while len(d) < 3:
        x = c + r.choice([-1, 1]) * r.randint(1, max(3, abs(c) // 5))
        if x != c and (x > 0 or c <= 0):
            d.add(x)
    o = list(d) + [c]
    r.shuffle(o)
    return [fmt(x) for x in o], o.index(c)

def mk(sec, sub, q, o, a, exp, pts=None):
    return dict(sec=sec, sub=sub, q=q, opts=o, ans=a, exp=exp, pts=pts)

def g_hitung(r):
    a, b, c = r.randint(12, 99), r.randint(11, 60), r.randint(2, 9)
    k = r.choice(["+", "-"])
    v = a * c + b if k == "+" else a * c - b
    o, i = opts_num(r, v)
    return mk("TIU", "Berhitung", f"{a} × {c} {k} {b} = ...", o, i,
              f"{a} × {c} = {a*c}; {a*c} {k} {b} = {v}.")

def g_deret(r):
    t = r.choice(["ar", "geo", "bert", "fib", "alt"])
    if t == "ar":
        a, d = r.randint(2, 20), r.randint(2, 9)
        s = [a + d * i for i in range(6)]; e = f"Beda tetap +{d}."
    elif t == "geo":
        a, d = r.randint(1, 4), r.randint(2, 3)
        s = [a * d ** i for i in range(6)]; e = f"Dikali {d} tiap suku."
    elif t == "bert":
        a, d = r.randint(1, 10), r.randint(1, 3)
        s = [a]
        for i in range(5):
            s.append(s[-1] + d + i)
        e = f"Selisih antarsuku bertambah 1 (mulai +{d})."
    elif t == "fib":
        s = [r.randint(1, 5), r.randint(2, 6)]
        while len(s) < 6:
            s.append(s[-1] + s[-2])
        e = "Tiap suku = jumlah dua suku sebelumnya."
    else:
        a, p, q = r.randint(5, 30), r.randint(2, 9), r.randint(1, 5)
        s = [a]
        for i in range(5):
            s.append(s[-1] + (p if i % 2 == 0 else -q))
        e = f"Pola +{p} dan -{q} bergantian."
    o, i = opts_num(r, s[5])
    return mk("TIU", "Deret angka", ", ".join(map(str, s[:5])) + ", ...", o, i, f"{e} Suku berikutnya = {s[5]}.")

def g_banding(r):
    a, b, c, d = [r.randint(2, 15) for _ in range(4)]
    if r.random() < 0.25:
        c, d = b, a
    P, Q = a * b, c * d
    i = 0 if P > Q else 1 if P < Q else 2
    return mk("TIU", "Perbandingan kuantitatif", f"P = {a} × {b}\nQ = {c} × {d}\nManakah hubungan yang benar?",
              ["P > Q", "P < Q", "P = Q", "Hubungan P dan Q tidak dapat ditentukan"], i,
              f"P = {P}, Q = {Q}.")

def rp(x):
    return "Rp" + f"{x:,}".replace(",", ".")

def g_cerita(r):
    t = r.randint(0, 4)
    if t == 0:
        v, h = r.randint(40, 90), r.randint(2, 6)
        o, i = opts_num(r, v * h)
        return mk("TIU", "Soal cerita", f"Mobil melaju {v} km/jam selama {h} jam. Jarak tempuhnya (km)?", o, i, f"Jarak = {v} × {h} = {v*h}.")
    if t == 1:
        h, d = r.choice([80, 120, 150, 200, 250]) * 1000, r.choice([10, 20, 25, 30])
        v = h * (100 - d) // 100
        o, i = opts_num(r, v, rp)
        return mk("TIU", "Soal cerita", f"Harga barang {rp(h)} diskon {d}%. Harga yang dibayar?", o, i, f"{h} × {100-d}% = {v}.")
    if t == 3:
        k, a = r.randint(2, 5), r.randint(5, 15)
        o, i = opts_num(r, a)
        return mk("TIU", "Soal cerita", f"Umur ayah {k} kali umur anak. Jumlah umur keduanya {(k+1)*a} tahun. Umur anak (tahun)?", o, i,
                  f"Anak = {(k+1)*a} ÷ {k+1} = {a}.")
    if t == 4:
        x, y = r.choice([(6, 3), (12, 6), (10, 15), (20, 5), (30, 20), (12, 4)])
        v = x * y // (x + y)
        o, i = opts_num(r, v)
        return mk("TIU", "Soal cerita", f"A menyelesaikan suatu pekerjaan dalam {x} hari, B dalam {y} hari. Jika bekerja bersama, selesai dalam ... hari.", o, i,
                  f"Laju gabungan = 1/{x} + 1/{y}; waktu = {x}×{y} ÷ ({x}+{y}) = {v} hari.")
    a, b, k = r.randint(2, 5), r.randint(3, 7), r.randint(3, 9)
    if a == b:
        b += 1
    o, i = opts_num(r, a * k)
    return mk("TIU", "Soal cerita", f"Kelereng Ani : Budi = {a} : {b}. Jumlah seluruhnya {k*(a+b)}. Kelereng Ani?", o, i,
              f"1 bagian = {k*(a+b)} ÷ {a+b} = {k}; Ani = {a} × {k} = {a*k}.")

NOUN = ["mahasiswa", "atlet", "penulis", "pelukis", "pendaki", "guru", "penari", "pilot"]

def g_silo(r):
    A, B, C = r.sample(NOUN, 3)
    cases = [
        (f"Semua {A} adalah {B}.\nSemua {B} adalah {C}.", f"Semua {A} adalah {C}.", 0, "Premis berantai: A ⊂ B ⊂ C."),
        (f"Semua {A} adalah {B}.\nSemua {C} adalah {B}.", f"Semua {A} adalah {C}.", 2, "A dan C sama-sama di dalam B; hubungan A–C tidak pasti."),
        (f"Tidak ada {A} yang merupakan {B}.\nSemua {C} adalah {A}.", f"Tidak ada {C} yang merupakan {B}.", 0, "C di dalam A, dan A terpisah dari B."),
        (f"Semua {A} adalah {B}.\nSebagian {C} adalah {A}.", f"Sebagian {C} adalah {B}.", 0, "Sebagian C ada di A, A di dalam B."),
        (f"Semua {A} adalah {B}.\nTidak ada {B} yang merupakan {C}.", f"Sebagian {A} adalah {C}.", 1, "A di dalam B, B terpisah dari C, jadi pasti salah."),
    ]
    p, k, i, e = r.choice(cases)
    return mk("TIU", "Silogisme", f"{p}\nKesimpulan: {k}",
              ["Kesimpulan pasti benar", "Kesimpulan pasti salah", "Kesimpulan tidak dapat ditentukan"], i, e)

# ---------------- Soal figural (gambar SVG buatan kode, selalu baru) ----------------
SH = ["panah", "segitiga", "L", "T"]
POLY = {"panah": [(-15, -4), (2, -4), (2, -12), (16, 0), (2, 12), (2, 4), (-15, 4)],
        "segitiga": [(0, -15), (15, 13), (-15, 13)],
        "L": [(-12, -14), (-3, -14), (-3, 5), (12, 5), (12, 14), (-12, 14)],
        "T": [(-14, -12), (14, -12), (14, -3), (5, -3), (5, 14), (-5, 14), (-5, -3), (-14, -3)]}
FILL = ["#222222", "#ffffff", "#aaaaaa"]
UKURAN = (0.8, 1.1, 1.4)

def draw(f, cx, cy):
    pts = " ".join(f"{x},{y}" for x, y in POLY[f["s"]])
    return (f'<polygon points="{pts}" transform="translate({cx},{cy}) rotate({f["r"]}) scale({UKURAN[f["z"]]})" '
            f'fill="{FILL[f["c"]]}" stroke="#222" stroke-width="2"/>')

def cell(f, x=0, y=0, w=70):
    return f'<rect x="{x+2}" y="{y+2}" width="{w-4}" height="{w-4}" fill="none" stroke="#bbb"/>' + draw(f, x + w / 2, y + w / 2)

def qmark(x, y, w=70):
    return (f'<rect x="{x+2}" y="{y+2}" width="{w-4}" height="{w-4}" fill="#f2f2f2" stroke="#888"/>'
            f'<text x="{x+w/2}" y="{y+w/2+11}" font-size="32" text-anchor="middle" fill="#222">?</text>')

def txt(x, y, t):
    return f'<text x="{x}" y="{y}" font-size="26" text-anchor="middle" fill="#222">{t}</text>'

def svg(w, h, body):
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" style="background:#fff">{body}</svg>'

def fkey(f):
    return (f["s"], f["r"], f["c"], f["z"])

def mutate(f, r):
    g = dict(f)
    a = r.choice(["r", "c", "z", "s"])
    if a == "r":
        g["r"] = (f["r"] + r.choice([45, 90, 180, 270])) % 360
    elif a == "c":
        g["c"] = (f["c"] + r.choice([1, 2])) % 3
    elif a == "z":
        g["z"] = (f["z"] + r.choice([1, 2])) % 3
    else:
        g["s"] = r.choice([x for x in SH if x != f["s"]])
    return g

def distract(f, r, n=4):
    seen, out, t = {fkey(f)}, [], 0
    while len(out) < n and t < 300:
        t += 1
        g = mutate(r.choice([f] + out), r)
        if fkey(g) not in seen:
            seen.add(fkey(g)); out.append(g)
    return out

def fig_q(r, sub, q, qsvg, ans_f, exp):
    fs = [ans_f] + distract(ans_f, r)
    o = list(range(len(fs)))
    r.shuffle(o)
    d = mk("TIU", sub, q, list("ABCDE")[:len(fs)], o.index(0), exp)
    d["img"] = qsvg
    d["oimgs"] = [svg(70, 70, cell(fs[i])) for i in o]
    return d

def rand_base(r):
    return {"s": r.choice(SH), "r": r.choice([0, 90, 180, 270]), "c": r.randint(0, 2), "z": r.randint(0, 2)}

def term(base, rules, i):
    f = dict(base)
    if "rot" in rules:
        f["r"] = (base["r"] + rules["rot"] * i) % 360
    if "col" in rules:
        f["c"] = (base["c"] + i) % 3
    if "z" in rules:
        f["z"] = (base["z"] + i) % 3
    if "s" in rules:
        f["s"] = SH[(SH.index(base["s"]) + i) % len(SH)]
    return f

def rules_pick(r):
    keys = r.sample(["rot", "col", "z", "s"], r.choice([1, 2]))
    rules = {k: (r.choice([45, 90]) if k == "rot" else 1) for k in keys}
    ket = {"rot": f"gambar berputar {rules.get('rot')}° searah jarum jam tiap langkah",
           "col": "warna berganti siklus hitam → putih → abu-abu",
           "z": "ukuran berganti siklus kecil → sedang → besar",
           "s": "bentuk berganti siklus panah → segitiga → L → T"}
    return rules, "; ".join(ket[k] for k in keys) + "."

def g_serial(r):
    base = rand_base(r)
    rules, e = rules_pick(r)
    seq = [term(base, rules, i) for i in range(6)]
    body = "".join(cell(seq[i], i * 70) for i in range(5)) + qmark(350, 0)
    return fig_q(r, "Serial figural", "Tentukan gambar berikutnya pada serial berikut.", svg(420, 70, body), seq[5], "Pola: " + e)

def g_analogi(r):
    rules, e = rules_pick(r)
    A, C = rand_base(r), rand_base(r)
    B, D = term(A, rules, 1), term(C, rules, 1)
    body = (cell(A, 0) + txt(80, 46, "→") + cell(B, 90) + txt(185, 46, "::") + cell(C, 210) + txt(295, 46, "→") + qmark(310, 0))
    return fig_q(r, "Analogi figural", "Hubungan gambar pertama dan kedua sama dengan hubungan gambar ketiga dan ...", svg(380, 70, body), D,
                 "Perubahan dari gambar pertama ke kedua: " + e + " Terapkan ke gambar ketiga.")

def g_matriks(r):
    S3, r0, c0 = r.sample(SH, 3), r.choice([0, 90, 180, 270]), r.randint(0, 2)
    v = r.randint(0, 2)
    if v == 0:
        fn = lambda i, j: {"s": S3[(i + j) % 3], "r": r0, "c": (i + c0) % 3, "z": 1}
        e = "Bentuk bergeser tiap baris (tiap bentuk muncul sekali per baris dan kolom); warna sama dalam satu baris tetapi berbeda antarbaris."
    elif v == 1:
        fn = lambda i, j: {"s": S3[0], "r": (r0 + 90 * j) % 360, "c": c0, "z": i}
        e = "Ke kanan: berputar 90° tiap kolom. Ke bawah: ukuran membesar (kecil → sedang → besar)."
    else:
        fn = lambda i, j: {"s": S3[j], "r": r0, "c": (i + j + c0) % 3, "z": 1}
        e = "Bentuk sama dalam satu kolom; warna tidak berulang dalam satu baris maupun kolom."
    body = "".join(qmark(j * 70, i * 70) if (i, j) == (2, 2) else cell(fn(i, j), j * 70, i * 70) for i in range(3) for j in range(3))
    return fig_q(r, "Penalaran matriks", "Pilih gambar yang melengkapi kotak bertanda tanya.", svg(210, 210, body), fn(2, 2), "Pola: " + e)

def img(x):
    st.markdown(f'<img src="data:image/svg+xml;base64,{base64.b64encode(x.encode()).decode()}">', unsafe_allow_html=True)

def show_q(q):
    st.text(q["q"])
    if q.get("img"):
        img(q["img"])
    if q.get("oimgs"):
        for k, c in enumerate(st.columns(len(q["oimgs"]))):
            with c:
                img(q["oimgs"][k])
                st.caption("ABCDE"[k])

def opt_label(q, k):
    return "ABCDE"[k] if q.get("oimgs") else f"{'ABCDE'[k]}. {q['opts'][k]}"

def optname(q, k):
    return "ABCDE"[k] if q.get("oimgs") else q["opts"][k]

HARI = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]

def g_induktif(r):
    if r.random() < 0.5:
        k, a, c = r.randint(2, 3), r.randrange(7), r.randrange(7)
        ans = HARI[(c + k) % 7]
        o = r.sample([h for h in HARI if h != ans], 4) + [ans]
        r.shuffle(o)
        return mk("TIU", "Penalaran induktif", f"{HARI[a]} : {HARI[(a + k) % 7]} = {HARI[c]} : ...", o, o.index(ans),
                  f"Pola: maju {k} hari. {HARI[c]} maju {k} hari = {ans}.")
    a, d = r.randint(100, 300), r.choice([10, 15, 20, 25])
    v = [a + d * i for i in range(5)]
    o, i = opts_num(r, v[4])
    return mk("TIU", "Penalaran induktif", f"Penjualan (unit) Januari sampai April: {v[0]}, {v[1]}, {v[2]}, {v[3]}. "
              "Jika tren kenaikan tetap, perkiraan penjualan Mei adalah ...", o, i, f"Naik {d} unit tiap bulan, jadi Mei = {v[4]}.")

def g_analitis(r):
    from itertools import permutations
    N = r.sample(["Andi", "Budi", "Cici", "Dedi", "Eka", "Fani", "Gita", "Hadi"], 4)
    truth = N[:]
    r.shuffle(truth)
    cand, clues, t = list(permutations(N)), [], 0
    while len(cand) > 1 and t < 300:
        t += 1
        a, b = r.sample(N, 2)
        k = r.randint(0, 2)
        if k == 0:
            tx, fn = f"{a} berdiri di sebelah kiri {b} (tidak harus berdampingan)", lambda p, a=a, b=b: p.index(a) < p.index(b)
        elif k == 1:
            tx, fn = f"{a} dan {b} berdiri berdampingan", lambda p, a=a, b=b: abs(p.index(a) - p.index(b)) == 1
        else:
            tx, fn = f"{a} tidak berdiri di ujung", lambda p, a=a: p.index(a) in (1, 2)
        if fn(tuple(truth)) and len([p for p in cand if fn(p)]) < len(cand):
            clues.append(tx)
            cand = [p for p in cand if fn(p)]
    for n in N:
        if len(cand) > 1:
            clues.append(f"{n} berdiri di posisi ke-{truth.index(n) + 1} dari kiri")
            cand = [p for p in cand if p.index(n) == truth.index(n)]
    j = r.randint(0, 3)
    o = N + ["Tidak dapat ditentukan"]
    return mk("TIU", "Analitis", f"Empat orang ({', '.join(N)}) berdiri dalam satu baris. " + "; ".join(clues) + f". Siapa yang berdiri di posisi ke-{j + 1} dari kiri?",
              o, o.index(truth[j]), "Susunan dari kiri: " + ", ".join(truth) + ".")

DOM = [(x, y) for x in range(1, 61) for y in range(1, 61)]
OPS_KD = ["Pernyataan (1) SAJA cukup, tetapi pernyataan (2) SAJA tidak cukup",
          "Pernyataan (2) SAJA cukup, tetapi pernyataan (1) SAJA tidak cukup",
          "DUA pernyataan BERSAMA-SAMA cukup, tetapi SATU pernyataan SAJA tidak cukup",
          "Pernyataan (1) SAJA cukup DAN pernyataan (2) SAJA cukup",
          "Pernyataan (1) dan (2) TIDAK cukup"]

def g_kecukupan(r):
    target = r.randint(0, 4)
    for _ in range(150):
        x0, y0 = r.randint(2, 20), r.randint(2, 20)
        a, b = r.randint(1, 4), r.randint(1, 4)
        c = [(f"Jumlah x dan y adalah {x0 + y0}", lambda x, y: x + y == x0 + y0),
             (f"x − y = {x0 - y0}", lambda x, y: x - y == x0 - y0),
             (f"x × y = {x0 * y0}", lambda x, y: x * y == x0 * y0),
             (f"{a}x + {b}y = {a * x0 + b * y0}", lambda x, y: a * x + b * y == a * x0 + b * y0)]
        if x0 % y0 == 0:
            c.append((f"x = {x0 // y0}y", lambda x, y: x == (x0 // y0) * y))
        from itertools import combinations
        c += [(f"{ta}, dan {tb}", lambda x, y, fa=fa, fb=fb: fa(x, y) and fb(x, y)) for (ta, fa), (tb, fb) in combinations(c, 2)]
        (t1, f1), (t2, f2) = r.sample(c, 2)
        sol = lambda *fs: [(x, y) for x, y in DOM if all(f(x, y) for f in fs)]
        S1, S2, S12 = sol(f1), sol(f2), sol(f1, f2)
        ok = lambda S: bool(S) and len({x for x, _ in S}) == 1
        s1, s2, s12 = ok(S1), ok(S2), ok(S12)
        i = 3 if s1 and s2 else 0 if s1 else 1 if s2 else 2 if s12 else 4
        if i == target:
            break
    nilai = lambda S: str(sorted({x for x, _ in S})) if len({x for x, _ in S}) <= 3 else "lebih dari satu nilai"
    return mk("TIU", "Kecukupan data (HOTS)",
              f"Berapakah nilai x? Diketahui x dan y bilangan bulat positif.\nPernyataan (1): {t1}.\nPernyataan (2): {t2}.\nManakah yang cukup untuk menentukan nilai x?",
              OPS_KD, i, f"Nilai x yang mungkin: dari (1) {nilai(S1)}; dari (2) {nilai(S2)}; gabungan {nilai(S12)}. Cukup jika hanya ada satu nilai x.")

GEN = {"Berhitung": g_hitung, "Deret angka": g_deret, "Perbandingan kuantitatif": g_banding,
       "Soal cerita": g_cerita, "Silogisme": g_silo, "Kecukupan data (HOTS)": g_kecukupan, "Penalaran induktif": g_induktif, "Analitis": g_analitis,
       "Serial figural": g_serial, "Analogi figural": g_analogi, "Penalaran matriks": g_matriks}

# ---------------- Bank soal statis (tambahkan soal Anda di sini) ----------------
def T(sub, q, o, a, exp):
    return mk("TWK", sub, q, o, a, exp)

def K(sub, q, o, pts, exp):
    return mk("TKP", sub, q, o, None, exp, pts)

BANK = [
    T("Empat konsensus", "Sila ketiga Pancasila berbunyi ...", ["Persatuan Indonesia", "Kemanusiaan yang adil dan beradab", "Kerakyatan yang dipimpin oleh hikmat kebijaksanaan", "Keadilan sosial bagi seluruh rakyat Indonesia"], 0, "Sila ke-3: Persatuan Indonesia."),
    T("Empat konsensus", "Bentuk negara Indonesia menurut Pasal 1 ayat (1) UUD 1945 adalah ...", ["Federasi", "Kesatuan berbentuk republik", "Persemakmuran", "Monarki konstitusional"], 1, "Negara Indonesia ialah negara kesatuan yang berbentuk republik."),
    T("Empat konsensus", "Semboyan Bhinneka Tunggal Ika diambil dari kitab ...", ["Negarakertagama", "Sutasoma", "Pararaton", "Arjunawiwaha"], 1, "Dari kitab Sutasoma karya Mpu Tantular."),
    T("Empat konsensus", "UUD 1945 telah diamandemen sebanyak ... kali.", ["2", "3", "4", "5"], 2, "Empat kali, pada 1999–2002."),
    T("Empat konsensus", "Dasar negara Pancasila terdapat pada Pembukaan UUD 1945 alinea ...", ["Pertama", "Kedua", "Ketiga", "Keempat"], 3, "Alinea keempat."),
    T("Nasionalisme", "Sumpah Pemuda diikrarkan pada tanggal ...", ["20 Mei 1908", "28 Oktober 1928", "17 Agustus 1945", "1 Juni 1945"], 1, "28 Oktober 1928."),
    T("Nasionalisme", "Sikap yang paling mencerminkan nasionalisme dalam keberagaman adalah ...", ["Mengutamakan kelompok sendiri", "Menghargai perbedaan suku dan agama", "Menolak budaya daerah lain", "Menghindari pergaulan dengan perbedaan"], 1, "Nasionalisme menghargai keberagaman dan menjaga persatuan."),
    T("Bela negara", "Hak dan kewajiban warga negara membela negara diatur dalam UUD 1945 Pasal ...", ["27 ayat (3) dan 30 ayat (1)", "28 dan 29", "31 dan 32", "33 dan 34"], 0, "Pasal 27 ayat (3) dan Pasal 30 ayat (1)."),
    T("Bela negara", "Contoh bela negara non-militer di lingkungan kerja adalah ...", ["Mengangkat senjata", "Bekerja jujur dan disiplin melayani masyarakat", "Menghindari tugas jaga", "Membiarkan pelanggaran kecil"], 1, "Bela negara dapat berupa kerja jujur dan disiplin."),
    T("Integritas", "Integritas berarti ...", ["Pandai berbicara", "Keselarasan pikiran, perkataan, dan tindakan", "Selalu menuruti atasan", "Mengutamakan hasil walau melanggar aturan"], 1, "Selaras antara pikiran, perkataan, sikap, dan tindakan."),
    T("Bahasa Indonesia", "Kata baku yang tepat adalah ...", ["Analisa", "Apotik", "Analisis", "Nasehat"], 2, "Baku: analisis, apotek, nasihat."),
    T("Bahasa Indonesia", "Kalimat efektif ditandai dengan ...", ["Pengulangan makna berlebihan", "Hemat kata namun jelas", "Kalimat sangat panjang", "Banyak kata asing"], 1, "Efektif = jelas, hemat, tidak ambigu."),
    mk("TIU", "Penalaran induktif", "Setiap hujan deras, jalan di depan kantor tergenang. Kemarin dan minggu lalu juga begitu. Hari ini hujan deras. Kesimpulan yang paling mungkin ...",
       ["Jalan pasti kering", "Jalan kemungkinan besar tergenang", "Hujan akan berhenti", "Kantor akan libur"], 1, "Induktif: pola berulang menghasilkan kemungkinan, bukan kepastian."),
    mk("TIU", "Analitis", "Andi, Budi, Cici duduk berurutan. Andi tidak di ujung. Budi di sebelah kiri Cici. Siapa di tengah?",
       ["Andi", "Budi", "Cici", "Tidak dapat ditentukan"], 0, "Andi bukan di ujung, jadi ia di tengah (urutan: Budi, Andi, Cici)... Budi di kiri Cici tetap terpenuhi."),
    mk("TIU", "Analitis", "Dari 4 tugas (P, Q, R, S): P dikerjakan sebelum Q; R tepat setelah Q; S paling akhir. Urutan yang benar ...",
       ["P, Q, R, S", "Q, P, R, S", "P, R, Q, S", "S, P, Q, R"], 0, "P < Q, R tepat setelah Q, S terakhir."),
    K("Pelayanan publik", "Anda melayani warga yang marah karena antrean panjang. Sikap Anda ...", ["Meminta ia pindah loket lain", "Mendengar, meminta maaf, lalu membantu secepatnya", "Mengabaikan sampai tenang", "Membalas dengan nada tinggi", "Meminta rekan menanganinya"], [3, 5, 1, 1, 2], "Layani ramah dan cekatan."),
    K("Jejaring kerja", "Tim lain butuh data dari unit Anda untuk laporan. Anda ...", ["Kirim segera dengan penjelasan", "Kirim setelah diminta dua kali", "Minta mereka mencari sendiri", "Kirim tanpa penjelasan", "Menunda hingga ada waktu"], [5, 3, 1, 4, 2], "Kolaborasi proaktif."),
    K("Sosial budaya", "Rekan baru berbeda adat dan sulit bergaul. Anda ...", ["Mengajaknya makan siang bersama", "Membiarkan saja", "Menyuruh beradaptasi sendiri", "Mengobrol jika ia mendekat", "Menceritakan ke rekan lain"], [5, 2, 1, 3, 1], "Hargai keragaman."),
    K("Adaptasi TIK", "Kantor menerapkan aplikasi baru yang belum Anda kuasai. Anda ...", ["Ikut pelatihan dan mencoba rutin", "Tetap pakai cara lama", "Menunggu rekan membantu", "Mengeluh ke atasan", "Mencoba sekali lalu berhenti"], [5, 1, 2, 1, 3], "Adaptif dan etis."),
    K("Profesionalisme", "Anda menemukan kesalahan data pada laporan yang sudah dikirim. Anda ...", ["Segera melapor dan memperbaiki", "Diam karena tidak ada yang tahu", "Menunggu ditegur", "Menyalahkan sistem", "Memperbaiki diam-diam"], [5, 1, 2, 1, 3], "Akuntabel dan jujur."),
    K("Anti radikalisme", "Teman menyebarkan ajakan memaksakan keyakinan di grup kantor. Anda ...", ["Mengingatkan dengan sopan dan melapor bila berlanjut", "Ikut berkomentar", "Mengabaikan", "Keluar grup tanpa bicara", "Membalas dengan emosi"], [5, 1, 2, 3, 1], "Tolak pemaksaan, hargai perbedaan."),
    K("Profesionalisme", "Atasan memberi tugas mendadak saat Anda mengerjakan tugas lain. Anda ...", ["Menyusun prioritas dan mengonfirmasi tenggat", "Menolak", "Mengerjakan asal-asalan", "Mengeluh", "Mengerjakan salah satu saja"], [5, 1, 2, 1, 3], "Atur prioritas, komunikasi."),
    T("Empat konsensus", "Pemerintah menetapkan Perppu karena kegentingan yang memaksa. Menurut UUD 1945, langkah selanjutnya adalah ...",
      ["Perppu berlaku tetap tanpa pembahasan lagi", "Perppu diajukan ke DPR pada persidangan berikutnya untuk mendapat persetujuan", "Perppu diuji lebih dulu oleh Mahkamah Agung", "Perppu disahkan oleh MPR", "Perppu dibatalkan otomatis setelah satu bulan"], 1,
      "Pasal 22 UUD 1945: Perppu harus mendapat persetujuan DPR pada persidangan berikutnya."),
    T("Nasionalisme", "Dalam rapat rekrutmen, rekan mengusulkan hanya menerima pelamar dari satu suku agar 'lebih cocok'. Sikap yang mencerminkan nasionalisme adalah ...",
      ["Menyetujui agar rapat cepat selesai", "Menolak usul itu dengan sopan dan menegaskan seleksi berdasarkan kompetensi dan keberagaman", "Diam karena bukan wewenang", "Mengusulkan suku lain diprioritaskan", "Meninggalkan rapat"], 1,
      "Nasionalisme menghargai keberagaman dan persatuan (Bhinneka Tunggal Ika)."),
    T("Integritas", "Atasan meminta Anda menyesuaikan angka laporan agar target terlihat tercapai. Tindakan yang paling sesuai dengan integritas adalah ...",
      ["Menuruti agar hubungan baik terjaga", "Mengubah sebagian kecil angka", "Menolak dengan sopan dan melaporkan data apa adanya beserta penjelasan kendala", "Mengerjakan lalu melapor setelah ketahuan", "Menyuruh rekan yang mengubahnya"], 2,
      "Integritas: kejujuran dan keselarasan kata dan tindakan."),
    T("Bela negara", "Banjir melanda daerah tempat Anda tinggal. Wujud bela negara non-militer yang paling tepat adalah ...",
      ["Menunggu bantuan tanpa bergerak", "Membantu evakuasi dan logistik sesuai peran dan berkoordinasi dengan petugas", "Menyebarkan kabar tanpa verifikasi", "Meninggalkan daerah tanpa memberi tahu", "Mengkritik pemerintah di media sosial saja"], 1,
      "Bela negara tidak hanya militer; partisipasi sesuai peran dan koordinasi termasuk di dalamnya."),
    T("Bahasa Indonesia", "Kalimat yang efektif adalah ...",
      ["Para hadirin-hadirin dimohon berdiri.", "Hadirin dimohon berdiri.", "Semua para hadirin dimohon untuk berdiri.", "Hadirin-hadirin sekalian dimohon agar supaya berdiri.", "Para hadirin sekalian semuanya dimohon berdiri."], 1,
      "Efektif: hemat kata, tanpa pemborosan atau pengulangan makna."),
    K("Jejaring kerja", "Format data instansi Anda dan dinas mitra berbeda sehingga laporan bersama terlambat. Anda ...",
      ["Mengusulkan pertemuan singkat untuk menyepakati format bersama dan membagikan templatnya", "Mengirim data format sendiri dan meminta mitra menyesuaikan", "Menunggu arahan atasan tanpa berbuat", "Menyusun laporan hanya dari data unit sendiri", "Menyalahkan dinas mitra dalam rapat"], [5, 2, 1, 3, 1], "Kolaborasi aktif."),
    K("Adaptasi TIK", "Rekan memakai aplikasi AI umum untuk merangkum dokumen internal berisi data pribadi warga. Anda ...",
      ["Mengingatkan risiko kebocoran data dan mengusulkan sistem resmi atau menghapus data pribadi", "Membiarkan karena efisien", "Ikut memakai agar tugas cepat selesai", "Melapor ke atasan tanpa bicara ke rekan", "Menyarankan tidak memakai teknologi apa pun"], [5, 1, 1, 3, 2], "TIK dipakai bijak dan etis."),
    K("Anti radikalisme", "Dalam rapat, rekan memaksa semua peserta menyetujui pandangan politiknya. Anda ...",
      ["Menghargai hak berpendapat, mengingatkan fokus pada agenda, dan mengarahkan kembali rapat", "Membalas dengan debat sengit", "Diam lalu meninggalkan rapat", "Mendukung agar suasana aman", "Mencatat dan melapor tanpa menegur"], [5, 1, 2, 1, 3], "Tolak pemaksaan, hargai perbedaan."),
]

TIPS = {
    "Kecukupan data (HOTS)": "Cek pernyataan (1) sendiri, lalu (2) sendiri, baru gabungkan. Cukup jika hanya ada satu nilai pasti; waspadai persamaan yang punya banyak solusi bilangan bulat positif.",
    "Serial figural": "Periksa satu per satu: rotasi, warna, ukuran, bentuk. Cari atribut yang berubah dengan pola tetap, lalu terapkan ke gambar berikutnya.",
    "Analogi figural": "Tentukan perubahan dari gambar pertama ke kedua (atribut apa yang berubah), lalu terapkan perubahan yang sama ke gambar ketiga.",
    "Penalaran matriks": "Cek per baris dan per kolom: bentuk, warna, ukuran, rotasi. Biasanya tiap unsur muncul sekali per baris dan kolom, atau berubah bertahap.",
    "Berhitung": "Kelompokkan angka, kerjakan perkalian dulu, dan pakai pembulatan (99 = 100 − 1). Perkirakan jawaban untuk menyingkirkan opsi.",
    "Deret angka": "Cek selisih dulu, lalu rasio. Jika tidak beraturan, cek selisih bertingkat, jumlah dua suku sebelumnya, atau pola bergantian.",
    "Perbandingan kuantitatif": "Hitung kedua sisi secukupnya. Jika ada variabel, coba nilai berbeda sebelum memilih 'tidak dapat ditentukan'.",
    "Soal cerita": "Tulis yang diketahui dan ditanya. Pecah rasio menjadi 'bagian', ubah persen menjadi pecahan.",
    "Silogisme": "Gambar diagram lingkaran. 'Semua' = di dalam, 'Tidak ada' = terpisah. Pasti benar hanya jika berlaku di semua gambar.",
    "Penalaran induktif": "Cari pola umum dari contoh; jawaban induktif berupa 'kemungkinan', bukan kepastian.",
    "Analitis": "Buat tabel atau urutan sederhana. Mulai dari syarat yang paling pasti, coret opsi yang melanggar syarat.",
    "Nasionalisme": "Pilih opsi yang menyatukan, menghargai keberagaman, dan mengutamakan kepentingan bangsa.",
    "Integritas": "Jawaban terbaik: jujur, konsisten, bertanggung jawab; hindari opsi 'asal selamat' atau 'menurut saja'.",
    "Bela negara": "Hafal Pasal 27(3) dan 30(1) UUD 1945. Bela negara tidak selalu militer: bisa kerja jujur dan disiplin.",
    "Empat konsensus": "Hafal isi Pancasila (5 sila), amandemen UUD 1945 (4 kali), bentuk NKRI, dan sumber Bhinneka Tunggal Ika.",
    "Bahasa Indonesia": "Hafal kata baku yang sering keliru (analisis, apotek, nasihat) dan ciri kalimat efektif (hemat, jelas, tidak ambigu).",
    "Pelayanan publik": "Skor tertinggi: ramah, cepat, tuntas, dan mau memperbaiki layanan. Hindari opsi mengabaikan atau melempar tugas.",
    "Jejaring kerja": "Pilih opsi proaktif dan kolaboratif, bukan menunggu atau menolak.",
    "Sosial budaya": "Pilih opsi yang merangkul dan menghargai perbedaan.",
    "Adaptasi TIK": "Pilih opsi yang mau belajar dan memakai teknologi secara etis.",
    "Profesionalisme": "Pilih opsi akuntabel: lapor kesalahan, atur prioritas, tetap jujur.",
    "Anti radikalisme": "Tolak kekerasan dan pemaksaan keyakinan, tetap sopan dan hargai perbedaan.",
}

# ---------------- Bank soal otomatis via Groq ----------------
DESK = {
    "Nasionalisme": "nilai nasionalisme, cinta tanah air, penghargaan keberagaman, persatuan",
    "Integritas": "keselarasan pikiran, perkataan, sikap, tindakan; kejujuran dan tanggung jawab",
    "Bela negara": "nilai dasar bela negara, kesetiaan pada Pancasila, Pasal 27(3) dan 30(1) UUD 1945",
    "Empat konsensus": "Pancasila, UUD 1945, NKRI, Bhinneka Tunggal Ika",
    "Bahasa Indonesia": "kata baku, ejaan, kalimat efektif, pemahaman bacaan",
    "Penalaran induktif": "pola dan generalisasi dari informasi terpisah, kesimpulan paling mungkin benar",
    "Analitis": "syarat dan batasan, urutan, penjadwalan, kombinasi keputusan yang valid",
    "Pelayanan publik": "pelayanan ramah, cekatan, tanpa pamrih, perbaikan berkelanjutan",
    "Jejaring kerja": "kolaborasi internal dan eksternal",
    "Sosial budaya": "hubungan sosial positif, menghargai keragaman",
    "Adaptasi TIK": "adaptasi teknologi informasi secara bijak dan etis",
    "Profesionalisme": "keahlian, akuntabilitas, integritas, komitmen kerja",
    "Anti radikalisme": "menolak kekerasan dan pemaksaan keyakinan, menerima perbedaan ideologi",
}
TARGET = {"TWK": ("Nasionalisme", "Integritas", "Bela negara", "Empat konsensus", "Bahasa Indonesia"),
          "TIU": ("Penalaran induktif", "Analitis"),
          "TKP": ("Pelayanan publik", "Jejaring kerja", "Sosial budaya", "Adaptasi TIK", "Profesionalisme", "Anti radikalisme")}
PER_SUB = 6   # soal baru per materi per hari

def groq_key():
    try:
        return st.secrets["GROQ_API_KEY"]
    except Exception:
        return os.getenv("GROQ_API_KEY")

def ai_load():
    try:
        return json.loads(BANK_AI.read_text())
    except Exception:
        return []

def valid(q, sec):
    try:
        o = q["opts"]
        if not (3 <= len(o) <= 5) or not str(q["q"]).strip() or not str(q["exp"]).strip():
            return False
        if sec == "TKP":
            p = q["pts"]
            return len(p) == len(o) and all(isinstance(x, int) and 1 <= x <= 5 for x in p) and max(p) == 5
        return isinstance(q["ans"], int) and 0 <= q["ans"] < len(o)
    except Exception:
        return False

PREF = ["llama-3.3-70b-versatile", "openai/gpt-oss-120b", "llama-3.1-8b-instant", "openai/gpt-oss-20b"]
GROQ = "https://api.groq.com/openai/v1"

def pilih_model(key):
    if os.getenv("GROQ_MODEL"):
        return os.getenv("GROQ_MODEL")
    if S.get("groq_model"):
        return S["groq_model"]
    m = PREF[0]
    try:
        r = requests.get(f"{GROQ}/models", headers={"Authorization": f"Bearer {key}"}, timeout=20)
        ids = [x["id"] for x in r.json()["data"]]
        bagus = [p for p in PREF if p in ids]
        lain = [i for i in ids if not any(k in i for k in ("whisper", "guard", "tts", "orpheus", "safeguard", "embed"))]
        m = (bagus or lain or [m])[0]
    except Exception:
        pass
    S["groq_model"] = m
    return m

def groq_chat(key, model, prompt, json_mode=True):
    body = {"model": model, "temperature": 0.8, "messages": [{"role": "user", "content": prompt}]}
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    r = requests.post(f"{GROQ}/chat/completions", headers={"Authorization": f"Bearer {key}"}, json=body, timeout=90)
    if r.status_code == 400 and json_mode:
        return groq_chat(key, model, prompt, False)
    if r.status_code != 200:
        S.pop("groq_model", None)
        raise RuntimeError(f"HTTP {r.status_code}: {r.text[:180]}")
    return r.json()["choices"][0]["message"]["content"]

def ekstrak(txt):
    try:
        d = json.loads(txt)
    except Exception:
        d = json.loads(re.search(r"\{.*\}|\[.*\]", txt, re.S).group(0))
    if isinstance(d, dict):
        d = next((v for v in d.values() if isinstance(v, list)), [])
    return d

def norm(q, sec):
    """Samakan format keluaran Groq (kunci/huruf/skor) ke format aplikasi; None jika tidak bisa."""
    try:
        teks = q.get("q") or q.get("soal") or q.get("pertanyaan")
        o = q.get("opts") or q.get("opsi") or q.get("pilihan")
        o = list(o.values()) if isinstance(o, dict) else o
        o = [re.sub(r"^[A-Ea-e][\.\)]\s+", "", str(x)).strip() for x in o]
        exp = str(q.get("exp") or q.get("pembahasan") or "Pilihan terbaik sesuai prinsip materi.")
        if sec == "TKP":
            p = [int(x) for x in (q.get("pts") or q.get("skor") or q.get("poin"))]
            return dict(q=str(teks).strip(), opts=o, ans=None, pts=p, exp=exp)
        a = q.get("jawaban", q.get("ans", q.get("kunci")))
        a = str(a).strip()
        a = "ABCDE".index(a[0].upper()) if a[:1].upper() in list("ABCDE") else int(a)
        return dict(q=str(teks).strip(), opts=o, ans=a, pts=None, exp=exp)
    except Exception:
        return None

def contoh_prompt(sec, sub):
    pool = [x for x in BANK if x["sub"] == sub] or [x for x in BANK if x["sec"] == sec]
    out = []
    for x in random.sample(pool, min(2, len(pool))):
        d = {"q": x["q"], "opts": x["opts"]}
        if x["pts"]:
            d["skor"] = x["pts"]
        else:
            d["jawaban"] = "ABCDE"[x["ans"]]
        d["pembahasan"] = x["exp"]
        out.append(json.dumps(d, ensure_ascii=False))
    return "\n".join(out)

def groq_soal(key, sec, sub, n):
    kunci = ('tiap opsi diberi "skor" 1-5 (tepat satu opsi bernilai 5, panjang daftar skor sama dengan jumlah opsi)'
             if sec == "TKP" else 'tulis kunci sebagai huruf A-E pada "jawaban"; hanya satu jawaban paling benar')
    prompt = (f"Kamu penyusun soal SKD CPNS 2026 (Kepmenpan RB 674/2026). Buat {n} soal {sec} materi '{sub}' ({DESK[sub]}).\n"
              f"Gaya: HOTS, berbasis skenario atau studi kasus singkat di lingkungan kerja instansi pemerintah dan pelayanan publik, "
              f"Bahasa Indonesia baku, tepat 5 opsi, tiap soal berbeda tema, jangan menyalin contoh; {kunci}.\n"
              f"Contoh format dan gaya (satu soal per baris):\n{contoh_prompt(sec, sub)}\n"
              'Balas HANYA JSON: {"soal":[{"q":"...","opts":["...","...","...","...","..."],...,"pembahasan":"..."}]}')
    items = ekstrak(groq_chat(key, pilih_model(key), prompt))
    return [x for x in (norm(i, sec) for i in items) if x]

def auto_generate(secs=("TWK", "TIU", "TKP"), log=lambda m: None):
    """Isi bank AI untuk hari ini (hanya materi yang belum terisi). Mengembalikan pesan status."""
    key = groq_key()
    if not key:
        return "Kunci GROQ_API_KEY belum diatur."
    today = dt.date.today().isoformat()
    bank = ai_load()
    ada = {q["q"] for q in bank}
    baru = gagal = 0
    galat = ""
    for sec in secs:
        for sub in TARGET[sec]:
            if sum(1 for q in bank if q["date"] == today and q["sub"] == sub) >= PER_SUB:
                log(f"✔ {sub}: sudah lengkap hari ini")
                continue
            log(f"⏳ Membuat soal {sub} ({sec})...")
            try:
                tambah = 0
                for _ in range(2):
                    for q in groq_soal(key, sec, sub, PER_SUB):
                        if valid(q, sec) and q["q"] not in ada:
                            ada.add(q["q"])
                            bank.append(dict(sec=sec, sub=sub, q=q["q"], opts=q["opts"], ans=q["ans"], exp=q["exp"],
                                             pts=q["pts"], ai=True, date=today))
                            baru += 1
                            tambah += 1
                    if tambah:
                        break
                if not tambah:
                    raise RuntimeError("Groq menjawab tetapi tidak ada soal yang valid")
                BANK_AI.write_text(json.dumps(bank, ensure_ascii=False))
                log(f"✔ {sub}: {tambah} soal")
            except Exception as e:
                gagal += 1
                galat = str(e)[:200]
                log(f"⚠️ {sub} gagal: {galat}")
    msg = f"Selesai. {baru} soal baru masuk ke bank (total bank AI: {len(bank)} soal)."
    if gagal:
        msg += f" {gagal} materi gagal dibuat. Penyebab terakhir: {galat}"
    return msg

# ---------------- Pembuat sesi ----------------
def shuf(r, q):
    p = list(range(len(q["opts"])))
    r.shuffle(p)
    q = dict(q)
    q["opts"] = [q["opts"][i] for i in p]
    if q.get("oimgs"):
        q["oimgs"] = [q["oimgs"][i] for i in p]
    if q["ans"] is not None:
        q["ans"] = p.index(q["ans"])
    if q["pts"]:
        q["pts"] = [q["pts"][i] for i in p]
    return q

def build(sec, n, seed):
    r = random.Random(seed)
    pool = [q for q in BANK + ai_load() if q["sec"] == sec]
    r.shuffle(pool)
    if sec == "TIU":
        qs = pool[:min(3, n)]
        gens = list(GEN.values())
        i = r.randint(0, 4)
        while len(qs) < n:
            qs.append(gens[i % len(gens)](r))
            i += 1
        r.shuffle(qs)
        return [shuf(r, q) for q in qs]
    return [shuf(r, q) for q in pool[:n]]

def load():
    try:
        return json.loads(HIST.read_text())
    except Exception:
        return []

def save(rows):
    try:
        HIST.write_text(json.dumps(rows))
    except Exception:
        pass

def qscore(q, a):
    if a is None:
        return 0
    return q["pts"][a] if q["pts"] else (5 if a == q["ans"] else 0)

def start(mode, secs, counts):
    today = dt.date.today().isoformat()
    sids = {x["sid"] for x in load() if x["date"] == today and x["mode"] == mode}
    seed = f"{today}|{mode}|{len(sids)}"
    qs = []
    for sec in secs:
        qs += build(sec, counts[sec], seed + sec)
    S.sess = dict(sid=uuid.uuid4().hex[:8], mode=mode, qs=qs, ans={}, times={}, i=0, t0=time.time(),
                  start=time.time(), limit=len(qs) * DETIK_SOAL, done=False)

def flush():
    s = S.sess
    now = time.time()
    s["times"][s["i"]] = s["times"].get(s["i"], 0) + now - s["t0"]
    s["t0"] = now

def goto(i):
    flush()
    S.sess["i"] = i

def pick(i, key):
    S.sess["ans"][i] = S[key]

def finish():
    s = S.sess
    if s["done"]:
        return
    flush()
    rows = load()
    today = dt.date.today().isoformat()
    for i, q in enumerate(s["qs"]):
        rows.append(dict(sid=s["sid"], date=today, mode=s["mode"], sec=q["sec"], sub=q["sub"],
                         score=qscore(q, s["ans"].get(i)), max=5, time=round(s["times"].get(i, 0), 1),
                         answered=i in s["ans"]))
    save(rows)
    s["done"] = True

@st.fragment(run_every=1)
def clock():
    s = S.sess
    rem = s["limit"] - (time.time() - s["start"])
    if rem <= 0:
        finish()
        st.rerun()
    m, d = divmod(int(rem), 60)
    st.metric("⏱️ Sisa waktu", f"{m:02d}:{d:02d}")

# ---------------- Tampilan ----------------
def show_quiz():
    s = S.sess
    i, q = s["i"], s["qs"][s["i"]]
    c1, c2 = st.columns([1, 4])
    with c1:
        clock()
        st.caption(f"Terjawab: {len(s['ans'])}/{len(s['qs'])}")
        if st.button("✅ Selesai & lihat hasil", type="primary"):
            finish()
            st.rerun()
    with c2:
        st.subheader(f"Soal {i+1} dari {len(s['qs'])} · {q['sec']}")
        if q.get("ai"):
            st.caption("🤖 Soal buatan AI, periksa kembali jika ragu.")
        show_q(q)
        key = f"r{s['sid']}_{i}"
        st.radio("Jawaban", range(len(q["opts"])), format_func=lambda k: opt_label(q, k), horizontal=bool(q.get("oimgs")),
                 index=s["ans"].get(i), key=key, on_change=pick, args=(i, key))
        b1, b2, _ = st.columns([1, 1, 6])
        b1.button("◀ Sebelumnya", disabled=i == 0, on_click=goto, args=(i - 1,))
        b2.button("Berikutnya ▶", disabled=i == len(s["qs"]) - 1, on_click=goto, args=(i + 1,))
        st.write("Navigasi soal:")
        for row in range(0, len(s["qs"]), 15):
            cols = st.columns(15)
            for j in range(row, min(row + 15, len(s["qs"]))):
                cols[j - row].button(f"{j+1}{'✓' if j in s['ans'] else ''}", key=f"j{s['sid']}_{j}",
                                     on_click=goto, args=(j,), use_container_width=True)

def tampil_skor(s):
    h = {}
    for sec in ("TWK", "TIU", "TKP"):
        idx = [i for i, q in enumerate(s["qs"]) if q["sec"] == sec]
        if not idx:
            continue
        nilai = [qscore(s["qs"][i], s["ans"].get(i)) for i in idx]
        n, sk = len(idx), sum(nilai)
        h[sec] = dict(n=n, sk=sk, top=sum(1 for v in nilai if v == 5), kosong=sum(1 for i in idx if i not in s["ans"]),
                      est=sk if n == JUMLAH[sec] else round(sk / (5 * n) * MAKS[sec]))
    st.subheader("Perhitungan skor (Kepmenpan RB 674/2026)")
    rows = []
    for sec, x in h.items():
        rumus = (f"jumlah nilai {x['n'] - x['kosong']} jawaban (tiap jawaban 1–5) = {x['sk']}; {x['kosong']} kosong × 0"
                 if sec == "TKP" else f"{x['top']} benar × 5 = {x['sk']}; salah/kosong × 0")
        rows.append({"Komponen": sec, "Soal": f"{x['n']} dari {JUMLAH[sec]}", "Perhitungan": rumus,
                     "Skor": x["est"], "Skor maks": MAKS[sec], "Ambang batas": AMBANG[sec],
                     "Status": "✅ Lulus" if x["est"] >= AMBANG[sec] else "❌ Belum"})
    st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
    if any(x["n"] != JUMLAH[k] for k, x in h.items()):
        st.caption("Jumlah soal kurang dari jumlah resmi, sehingga skor diskalakan: skor ÷ (5 × jumlah soal) × skor maksimum komponen.")
    if len(h) == 3:
        tot = sum(x["est"] for x in h.values())
        tiu = h["TIU"]["est"]
        st.metric("Total nilai SKD", f"{tot} dari 550")
        st.write(f"{'✅' if all(h[k]['est'] >= AMBANG[k] for k in h) else '❌'} Kebutuhan umum: TWK ≥ 65, TIU ≥ 80, TKP ≥ 166")
        st.write(f"{'✅' if tot >= 311 and tiu >= 85 else '❌'} Khusus cum laude dan diaspora: total ≥ 311 dan TIU ≥ 85")
        st.write(f"{'✅' if tot >= 286 and tiu >= 60 else '❌'} Khusus disabilitas dan putra/putri Papua: total ≥ 286 dan TIU ≥ 60")
    else:
        st.caption("Total nilai SKD dan ambang kebutuhan khusus hanya dihitung pada simulasi penuh.")
    with st.expander("Aturan skor SKD menurut PDF"):
        st.markdown("""- SKD: 110 soal, 100 menit (CAT BKN): TWK 30, TIU 35, TKP 45.
- **TWK dan TIU:** jawaban benar bernilai 5, salah atau tidak menjawab bernilai 0.
- **TKP:** setiap jawaban bernilai 1 sampai 5, tidak menjawab bernilai 0.
- Nilai maksimum: TWK 150, TIU 175, TKP 225, total 550.
- Ambang batas umum: TWK 65, TIU 80, TKP 166.
- Khusus cum laude dan diaspora: total ≥ 311 dan TIU ≥ 85. Khusus disabilitas dan putra/putri Papua: total ≥ 286 dan TIU ≥ 60.""")

def show_result():
    s = S.sess
    st.success("Sesi selesai. Hasil tersimpan di tab Statistik.")
    tampil_skor(s)
    st.subheader("Pembahasan")
    for i, q in enumerate(s["qs"]):
        a = s["ans"].get(i)
        best = max(range(len(q["opts"])), key=lambda k: q["pts"][k]) if q["pts"] else q["ans"]
        ok = a == best
        with st.expander(f"{i+1}. [{q['sec']}·{q['sub']}] {'✅' if ok else '❌'} ({s['times'].get(i,0):.0f} dtk)"):
            show_q(q)
            st.write(f"Jawaban Anda: {optname(q, a) if a is not None else '(kosong)'}")
            st.write(f"Jawaban terbaik: **{optname(q, best)}**")
            st.write(f"Pembahasan: {q['exp']}")
            st.info(f"Trik: {TIPS.get(q['sub'], '')}")
    if st.button("Mulai sesi baru"):
        S.sess = None
        st.rerun()

def tab_latihan():
    s = S.get("sess")
    if s and not s["done"]:
        return show_quiz()
    if s and s["done"]:
        return show_result()
    mode = st.radio("Pilih sesi", ["Simulasi penuh (110 soal, 100 menit)", "Fokus TWK", "Fokus TIU", "Fokus TKP"], horizontal=True)
    full = mode.startswith("Simulasi")
    secs = ["TWK", "TIU", "TKP"] if full else [mode[-3:]]
    counts = dict(JUMLAH)
    if not full:
        counts[secs[0]] = st.slider("Jumlah soal", 5, JUMLAH[secs[0]], JUMLAH[secs[0]])
        st.caption(f"Waktu: {counts[secs[0]] * DETIK_SOAL / 60:.0f} menit (proporsional).")
    st.subheader("1. Siapkan soal hari ini")
    st.caption("Klik untuk membuat soal baru dengan Groq (soal TIU numerik dan figural selalu dibuat otomatis). Soal tersimpan di bank.")
    if st.button("🤖 Buat soal dengan Groq"):
        if not groq_key():
            st.error("GROQ_API_KEY belum diatur di secrets.toml.")
        else:
            st.toast("Sedang membuat soal, mohon tunggu...", icon="⏳")
            with st.status("Sedang membuat soal, mohon tunggu...", expanded=True) as stt:
                S.siap = auto_generate(secs, stt.write)
                stt.update(label="Soal selesai dibuat ✅", state="complete", expanded=False)
            st.toast("Soal selesai dibuat. Silakan mulai mengerjakan.", icon="✅")
    if S.get("siap"):
        st.success(S.siap + " Silakan klik Mulai mengerjakan.")
    st.subheader("2. Kerjakan")
    if st.button("▶ Mulai mengerjakan", type="primary"):
        start("full" if full else secs[0], secs, counts)
        st.rerun()

TRIK = {
    "Nasionalisme": (["Cari opsi yang menyatukan dan menghargai perbedaan.", "Coret opsi yang membeda-bedakan suku, agama, atau daerah.", "Pilih yang bertindak nyata, bukan sekadar diam."],
                     "Rekan mengejek logat daerah temannya. Sikap terbaik?", "Menegur dengan sopan dan mengajak saling menghargai."),
    "Integritas": (["Pilih yang jujur walau tidak enak.", "Coret opsi yang menuruti pelanggaran.", "Pilih yang menolak dengan sopan dan memberi solusi."],
                   "Teman meminta contekan saat ujian. Sikap terbaik?", "Menolak sopan dan menawarkan belajar bersama."),
    "Bela negara": (["Ingat Pasal 27 ayat (3) dan Pasal 30 ayat (1) UUD 1945.", "Bela negara tidak selalu militer: bisa lewat peran dan profesi.", "Pilih aksi nyata yang berkoordinasi."],
                    "Pasal UUD 1945 tentang hak dan kewajiban bela negara?", "Pasal 27 ayat (3) dan Pasal 30 ayat (1)."),
    "Empat konsensus": (["Hafal empat pilar: Pancasila, UUD 1945, NKRI, Bhinneka Tunggal Ika.", "Pada soal kasus, tanya: siapa yang berwenang? (MK uji UU, DPR awasi, MA uji aturan di bawah UU).", "Cocokkan kewenangan dengan lembaganya."],
                        "Lembaga yang menguji undang-undang terhadap UUD 1945?", "Mahkamah Konstitusi (MK)."),
    "Bahasa Indonesia": (["Coret kata tidak baku: analisa→analisis, apotik→apotek, nasehat→nasihat.", "Kalimat efektif: hemat kata, tidak mengulang makna.", "Cek ejaan (di- pada kata kerja digabung, pada tempat dipisah)."],
                         "Mana yang efektif: 'Para hadirin-hadirin berdiri' atau 'Hadirin berdiri'?", "'Hadirin berdiri' (tanpa pengulangan makna)."),
    "Berhitung": (["Kerjakan × dan ÷ dulu, baru + dan −.", "Pakai pembulatan: 49 × 6 = 50 × 6 − 6.", "Perkirakan hasilnya untuk mencoret opsi."],
                  "48 × 5 − 37 = ...", "48 × 5 = 240; 240 − 37 = 203."),
    "Deret angka": (["Hitung selisih antar angka.", "Jika selisih berubah, hitung selisih dari selisih.", "Cek juga kali/bagi dan jumlah dua suku sebelumnya."],
                    "3, 6, 11, 18, ...", "Selisih 3, 5, 7, jadi berikutnya +9: 18 + 9 = 27."),
    "Perbandingan kuantitatif": (["Hitung P dan Q masing-masing.", "Bandingkan hasilnya.", "Pilih 'tidak dapat ditentukan' hanya jika ada variabel yang nilainya bebas."],
                                 "P = 6 × 7, Q = 5 × 9. Hubungan P dan Q?", "P = 42, Q = 45, jadi P < Q."),
    "Soal cerita": (["Tulis yang diketahui dan ditanya.", "Ubah rasio menjadi 'bagian', atau buat persamaan.", "Masukkan jawaban ke soal untuk mengecek."],
                    "Perbandingan 3 : 5, jumlah 40. Bagian yang kecil?", "Total 8 bagian; 40 ÷ 8 = 5; kecil = 3 × 5 = 15."),
    "Kecukupan data (HOTS)": (["Uji pernyataan (1) sendiri: apakah nilai x pasti satu?", "Uji pernyataan (2) sendiri.", "Jika masing-masing belum cukup, gabungkan keduanya."],
                              "x + y = 10 saja cukup untuk x? Bagaimana jika ditambah x − y = 2?", "x + y = 10 saja tidak cukup; digabung x − y = 2 maka x = 6 (cukup bersama-sama)."),
    "Silogisme": (["Gambar lingkaran untuk tiap premis.", "'Semua A adalah B' berarti A di dalam B; 'Tidak ada' berarti terpisah.", "Kesimpulan pasti benar hanya jika berlaku di semua gambar."],
                  "Semua A adalah B. Semua B adalah C. Kesimpulan: Semua A adalah C.", "A di dalam B, B di dalam C, jadi pasti benar."),
    "Penalaran induktif": (["Cari pola dari beberapa contoh.", "Pilih kesimpulan 'kemungkinan besar', bukan 'pasti'.", "Hindari opsi mutlak seperti 'selalu' atau 'tidak pernah'."],
                           "Tiga kali hujan deras, tiga kali jalan tergenang. Hari ini hujan deras.", "Kemungkinan besar jalan tergenang."),
    "Analitis": (["Tulis syarat sebagai urutan atau tabel.", "Mulai dari syarat yang paling pasti (posisi tertentu).", "Coret opsi yang melanggar syarat."],
                 "A di kiri B, C di kanan B. Urutan?", "A, B, C."),
    "Serial figural": (["Periksa satu atribut per kali: rotasi, warna, ukuran, bentuk.", "Catat perubahan tiap langkah.", "Terapkan perubahan itu ke gambar berikutnya."],
                       "Panah berputar 90° tiap langkah: ↑, →, ↓, ...", "Berikutnya ← (putar 90° lagi)."),
    "Analogi figural": (["Lihat apa yang berubah dari gambar 1 ke 2.", "Terapkan perubahan yang sama ke gambar 3.", "Pilih opsi yang cocok."],
                        "Segitiga hitam → segitiga putih. Persegi hitam → ?", "Persegi putih."),
    "Penalaran matriks": (["Cek baris: apa yang berubah ke kanan?", "Cek kolom: apa yang berubah ke bawah?", "Cari unsur yang belum muncul di baris dan kolom kotak kosong."],
                          "Tiap baris berisi segitiga, persegi, lingkaran; baris terakhir baru ada segitiga dan persegi.", "Kotak kosong berisi lingkaran."),
    "Pelayanan publik": (["Pilih yang ramah, cepat, dan tuntas.", "Coret opsi yang mengabaikan atau melempar tugas.", "Pilih yang tetap adil bagi semua warga."],
                         "Warga lansia kesulitan memakai aplikasi, antrean panjang.", "Bantu sambil menjelaskan dan tetap atur antrean (nilai 5)."),
    "Jejaring kerja": (["Pilih yang proaktif berkolaborasi.", "Utamakan komunikasi langsung dan solusi bersama.", "Hindari menyalahkan pihak lain."],
                       "Format data berbeda dengan dinas mitra.", "Ajak mitra menyepakati format bersama (nilai 5)."),
    "Sosial budaya": (["Pilih yang merangkul.", "Jangan menghakimi perbedaan.", "Hargai adat dan kebiasaan orang lain."],
                      "Rekan baru pendiam dan berbeda adat.", "Ajak makan siang bersama (nilai 5)."),
    "Adaptasi TIK": (["Pilih yang mau belajar teknologi baru.", "Pakai teknologi dengan etis dan jaga data pribadi.", "Hindari menolak atau asal memakai."],
                     "Instansi memakai aplikasi baru yang belum Anda kuasai.", "Ikut pelatihan dan mencoba rutin (nilai 5)."),
    "Profesionalisme": (["Pilih yang akuntabel dan jujur.", "Lapor kesalahan dan perbaiki.", "Atur prioritas dan tenggat."],
                        "Ada kesalahan data pada laporan yang sudah dikirim.", "Segera melapor dan memperbaiki (nilai 5)."),
    "Anti radikalisme": (["Tolak pemaksaan keyakinan dan kekerasan.", "Tetap sopan dan hargai perbedaan.", "Laporkan jika berlanjut."],
                         "Teman memaksakan keyakinannya di grup kantor.", "Mengingatkan dengan sopan, lapor jika berlanjut (nilai 5)."),
}

KEL = {"TWK": ["Nasionalisme", "Integritas", "Bela negara", "Empat konsensus", "Bahasa Indonesia"],
       "TIU": ["Berhitung", "Deret angka", "Perbandingan kuantitatif", "Soal cerita", "Kecukupan data (HOTS)", "Silogisme", "Penalaran induktif",
               "Analitis", "Serial figural", "Analogi figural", "Penalaran matriks"],
       "TKP": ["Pelayanan publik", "Jejaring kerja", "Sosial budaya", "Adaptasi TIK", "Profesionalisme", "Anti radikalisme"]}
KEL_TIP = {"TWK": "TWK: benar 5, salah/kosong 0 (maks 150, ambang 65). Hafalkan Pancasila, UUD 1945, kata baku, lalu jawab cepat.",
           "TIU": "TIU: benar 5, salah/kosong 0 (maks 175, ambang 80). Kerjakan berhitung dan deret dulu, analitis dan figural belakangan.",
           "TKP": "TKP: tiap jawaban bernilai 1–5 (maks 225, ambang 166). Pilih yang paling melayani, jujur, kolaboratif, tanpa memaksakan keyakinan. Jangan dikosongkan."}

def tab_trik():
    kel = st.radio("Kelompok soal", list(KEL), horizontal=True)
    st.caption(KEL_TIP[kel])
    sub = st.selectbox("Pilih materi", KEL[kel], key=f"sb_{kel}")
    st.info(f"**Intinya:** {TIPS[sub]}")
    if sub in TRIK:
        lk, cq, cj = TRIK[sub]
        st.markdown("**🪜 Langkah mudah**\n\n" + "\n".join(f"{i + 1}. {x}" for i, x in enumerate(lk)))
        st.markdown(f"**📌 Contoh cepat**\n\n{cq}\n\n✅ {cj}")
        st.markdown("**🧪 Coba sendiri**")
    n = S.setdefault("ex_n", 0)
    r = random.Random(f"{dt.date.today()}{sub}{n}")
    if sub in GEN:
        q = GEN[sub](r)
    else:
        c = [x for x in BANK + ai_load() if x["sub"] == sub]
        q = c[n % len(c)] if c else None
    if not q:
        return st.write("Belum ada contoh untuk materi ini.")
    show_q(q)
    if not q.get("oimgs"):
        for k in range(len(q["opts"])):
            st.write(opt_label(q, k))
    if st.checkbox("Tampilkan jawaban & pembahasan", key=f"sh{sub}{n}"):
        best = max(range(len(q["opts"])), key=lambda k: q["pts"][k]) if q["pts"] else q["ans"]
        st.success(f"Jawaban: {opt_label(q, best)}")
        st.write(q["exp"])
    if st.button("Contoh lain"):
        S.ex_n = n + 1
        st.rerun()

def tab_stat():
    rows = load()
    if not rows:
        return st.info("Belum ada data. Selesaikan satu sesi latihan dulu.")
    df = pd.DataFrame(rows)
    df["akurasi"] = df["score"] / df["max"]
    st.metric("Total soal dikerjakan", len(df))
    a = df.groupby("sec").agg(akurasi=("akurasi", "mean"), rata_waktu=("time", "mean"), soal=("sid", "count")).round(2)
    st.subheader("Per bagian"); st.dataframe(a)
    b = df.groupby(["sec", "sub"]).agg(akurasi=("akurasi", "mean"), rata_waktu=("time", "mean"), soal=("sid", "count")).round(2).reset_index()
    st.subheader("Per materi"); st.dataframe(b.sort_values("rata_waktu", ascending=False))
    st.subheader("Tren akurasi harian")
    st.line_chart(df.groupby("date")["akurasi"].mean())
    st.subheader("Saran untuk Anda")
    tips = []
    for _, x in b.iterrows():
        if x["soal"] < 3:
            continue
        lambat = x["rata_waktu"] > IDEAL[x["sec"]] * 1.3
        if lambat:
            tips.append(f"⏱️ **{x['sub']}** ({x['sec']}) lambat: rata-rata {x['rata_waktu']:.0f} dtk (target {IDEAL[x['sec']]} dtk). Trik: {TIPS.get(x['sub'], '')}")
        if x["akurasi"] < 0.6:
            tips.append(f"🎯 **{x['sub']}** ({x['sec']}) akurasi {x['akurasi']*100:.0f}%: ulangi lewat Latihan Fokus {x['sec']} dan pelajari trik di tab 2.")
    st.write("\n\n".join(tips) if tips else "Belum ada kelemahan jelas. Pertahankan latihan harian dan perbanyak soal agar analisis lebih akurat.")
    if st.checkbox("Izinkan hapus riwayat") and st.button("Hapus riwayat"):
        save([])
        st.rerun()

def app_password():
    try:
        return st.secrets["APP_PASSWORD"]
    except Exception:
        return os.getenv("APP_PASSWORD")

def gerbang():
    """Hanya yang tahu password yang boleh masuk. Jika APP_PASSWORD belum diatur, akses ditutup."""
    pw = app_password()
    if not pw:
        st.error("APP_PASSWORD belum diatur di secrets.toml, jadi aplikasi dikunci.")
        st.stop()
    if S.get("auth"):
        return
    st.title("🔒 Latihan SKD CPNS 2026")
    if S.get("salah", 0) >= 5:
        st.error("Terlalu banyak percobaan salah. Muat ulang halaman untuk mencoba lagi.")
        st.stop()
    with st.form("login"):
        p = st.text_input("Password", type="password")
        ok = st.form_submit_button("Masuk", type="primary")
    if ok:
        if hmac.compare_digest(p.encode(), str(pw).encode()):
            S.auth = True
            st.rerun()
        S.salah = S.get("salah", 0) + 1
        time.sleep(1)
        st.error("Password salah.")
    st.stop()

gerbang()
with st.sidebar:
    if st.button("🚪 Keluar"):
        S.auth = False
        st.rerun()
    st.caption(f"Total bank AI: {len(ai_load())} soal")

st.title("📝 Latihan SKD CPNS 2026")
t1, t2, t3 = st.tabs(["1️⃣ Latihan", "2️⃣ Tips & Trik", "3️⃣ Statistik & Saran"])
with t1:
    tab_latihan()
with t2:
    tab_trik()
with t3:
    tab_stat()
