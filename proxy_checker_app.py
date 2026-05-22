#!/usr/bin/env python3
"""Dark-themed Proxy Checker GUI — enhanced edition."""
from __future__ import annotations
import csv, json, sys, threading, tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from proxy_checker import RunConfig, RunReport, run_proxy_check

APP_VERSION = "2.1.0"
SETTINGS_FILE = Path(__file__).parent / ".proxy_checker_settings.json"

def load_settings() -> dict:
    try:
        if SETTINGS_FILE.is_file():
            return json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    except Exception:
        pass
    return {}

def save_settings(data: dict) -> None:
    try:
        SETTINGS_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")
    except Exception:
        pass

# ── palette ──────────────────────────────────────────────────────────────────
BG,BG2,BG3  = "#0d1117","#161b22","#21262d"
ACCENT      = "#58a6ff"
GREEN,YELLOW,RED,ORANGE = "#3fb950","#d29922","#f85149","#e3b341"
FG,FG2,BORDER = "#e6edf3","#7d8590","#30363d"
F  = ("Segoe UI",10)
FB = ("Segoe UI Semibold",10)
FH = ("Segoe UI",9)

SPEED_FAST,SPEED_MED = 800,3000   # ms thresholds

def speed_tag(ms):
    if ms is None: return "fail"
    if ms < SPEED_FAST:  return "fast"
    if ms < SPEED_MED:   return "med"
    return "slow"

def apply_theme(root):
    s = ttk.Style(root)
    s.theme_use("clam")
    s.configure(".", background=BG, foreground=FG, font=F, borderwidth=0, relief="flat")
    for n,bg in [("TFrame",BG),("Card.TFrame",BG2),("Panel.TFrame",BG3)]:
        s.configure(n, background=bg)
    s.configure("TLabel", background=BG, foreground=FG, font=F)
    s.configure("D.TLabel", background=BG2, foreground=FG2, font=FH)
    s.configure("TEntry", fieldbackground=BG3, foreground=FG, insertcolor=FG, relief="flat")
    s.configure("TCheckbutton", background=BG2, foreground=FG2, font=FH)
    s.map("TCheckbutton", background=[("active",BG2)], foreground=[("active",FG)])
    s.configure("TSpinbox", fieldbackground=BG3, foreground=FG, arrowcolor=FG2, relief="flat")
    s.configure("TScrollbar", background=BG3, troughcolor=BG2, arrowcolor=FG2, borderwidth=0)
    s.configure("Accent.TButton", background=ACCENT, foreground=BG,
                font=FB, padding=(14,6), relief="flat")
    s.map("Accent.TButton",
          background=[("active","#79c0ff"),("disabled",BG3)],
          foreground=[("disabled",FG2)])
    s.configure("G.TButton", background=BG3, foreground=FG2, font=FH, padding=(10,5), relief="flat")
    s.map("G.TButton", background=[("active",BORDER)], foreground=[("active",FG)])
    s.configure("Warn.TButton", background="#3d1f1f", foreground=RED, font=FH, padding=(10,5), relief="flat")
    s.map("Warn.TButton", background=[("active","#5a2020")], foreground=[("active","#ff6b6b")])
    s.configure("Treeview", background=BG2, fieldbackground=BG2, foreground=FG,
                rowheight=24, borderwidth=0, font=F)
    s.configure("Treeview.Heading", background=BG3, foreground=FG2, font=FB, relief="flat", padding=(4,4))
    s.map("Treeview", background=[("selected",BG3)], foreground=[("selected",ACCENT)])
    s.configure("TProgressbar", troughcolor=BG3, background=ACCENT, borderwidth=0, thickness=5)
    return s

def hline(parent, row, col=0, span=1, **kw):
    f = tk.Frame(parent, height=1, bg=BORDER)
    f.grid(row=row, column=col, columnspan=span, sticky="ew", **kw)

def stat_card(parent, label, col, color=FG):
    f = ttk.Frame(parent, style="Card.TFrame", padding=(14,10))
    f.grid(row=0, column=col, sticky="nsew", padx=3, pady=4)
    ttk.Label(f, text=label, style="D.TLabel").pack(anchor="w")
    v = tk.Label(f, text="—", bg=BG2, fg=color, font=("Segoe UI",18,"bold"))
    v.pack(anchor="w")
    return v

# ── main ─────────────────────────────────────────────────────────────────────
def main():
    root = tk.Tk()
    root.title("Proxy Checker Pro")
    root.minsize(1020, 660)
    root.configure(bg=BG)
    apply_theme(root)

    # state
    list_path = tk.StringVar()
    test_url  = tk.StringVar(value="https://httpbin.org/ip")
    timeout   = tk.DoubleVar(value=15.0)
    workers   = tk.IntVar(value=25)
    dedupe    = tk.BooleanVar(value=True)
    insecure  = tk.BooleanVar(value=False)
    do_geo    = tk.BooleanVar(value=True)
    plain_out = tk.BooleanVar(value=False)
    auto_save = tk.BooleanVar(value=True)
    status_v  = tk.StringVar(value="Ready")
    filter_v  = tk.StringVar()
    filter_mode = tk.StringVar(value="all")  # all / ok / fail

    is_running = False
    last_report: list[RunReport|None] = [None]
    all_rows: list[tuple] = []          # cache for filtering
    sort_state = {"col":"","rev":False}

    # ── load saved settings ──────────────────────────────────────────────────
    _s = load_settings()
    if _s.get("proxy_file"): list_path.set(_s["proxy_file"])
    if _s.get("test_url"):   test_url .set(_s["test_url"])
    if _s.get("timeout"):    timeout  .set(_s["timeout"])
    if _s.get("workers"):    workers  .set(_s["workers"])
    dedupe   .set(_s.get("dedupe",    True))
    insecure .set(_s.get("insecure",  False))
    do_geo   .set(_s.get("do_geo",    True))
    plain_out.set(_s.get("plain_out", False))
    auto_save.set(_s.get("auto_save", True))

    root.rowconfigure(0, weight=1)
    root.columnconfigure(0, weight=1)
    outer = ttk.Frame(root)
    outer.grid(sticky="nsew")
    outer.columnconfigure(0, weight=1)
    outer.rowconfigure(5, weight=1)

    # ── header ───────────────────────────────────────────────────────────────
    hdr = tk.Frame(outer, bg=BG2, height=50)
    hdr.grid(row=0, column=0, sticky="ew")
    hdr.columnconfigure(1, weight=1)
    tk.Label(hdr, text="⬡  Proxy Checker Pro",
             bg=BG2, fg=FG, font=("Segoe UI Semibold",14), padx=16, pady=12).grid(row=0,column=0,sticky="w")
    tk.Label(hdr, text=f"v{APP_VERSION}",
             bg=BG2, fg=BORDER, font=("Segoe UI",8), padx=4).grid(row=0,column=1,sticky="w")
    tk.Label(hdr, textvariable=status_v,
             bg=BG2, fg=FG2, font=FH, padx=16).grid(row=0,column=2,sticky="e")
    hline(outer, row=1)

    # ── config panel ─────────────────────────────────────────────────────────
    cfg = ttk.Frame(outer, style="Card.TFrame", padding=(14,12))
    cfg.grid(row=2, column=0, sticky="ew")
    cfg.columnconfigure(1, weight=1)

    ttk.Label(cfg, text="Proxy list", style="D.TLabel").grid(row=0,column=0,sticky="w",padx=(0,8))
    ttk.Entry(cfg, textvariable=list_path).grid(row=0,column=1,sticky="ew",padx=4)

    def browse():
        p = filedialog.askopenfilename(filetypes=[("Text","*.txt"),("All","*.*")])
        if p: list_path.set(p)

    ttk.Button(cfg, text="Browse", command=browse, style="G.TButton").grid(row=0,column=2,padx=(6,0))
    ttk.Label(cfg, text="Test URL", style="D.TLabel").grid(row=1,column=0,sticky="w",padx=(0,8),pady=(6,0))
    ttk.Entry(cfg, textvariable=test_url).grid(row=1,column=1,columnspan=2,sticky="ew",padx=4,pady=(6,0))

    opts = ttk.Frame(cfg, style="Card.TFrame")
    opts.grid(row=2, column=0, columnspan=3, sticky="w", pady=(8,0))
    for txt,var,w in [("Timeout(s)",timeout,5),("Workers",workers,5)]:
        ttk.Label(opts, text=txt, style="D.TLabel").pack(side=tk.LEFT, padx=(0,4))
        ttk.Spinbox(opts, from_=1, to=200, textvariable=var, width=w).pack(side=tk.LEFT, padx=(0,14))
    for txt,var in [("Dedupe",dedupe),("Insecure SSL",insecure),("Geo lookup",do_geo),
                    ("Plain out",plain_out),("Auto-save",auto_save)]:
        ttk.Checkbutton(opts, text=txt, variable=var).pack(side=tk.LEFT, padx=5)

    hline(outer, row=3)

    # ── stat cards ───────────────────────────────────────────────────────────
    sb = ttk.Frame(outer, style="Card.TFrame", padding=(6,4))
    sb.grid(row=4, column=0, sticky="ew")
    for i in range(7): sb.columnconfigure(i, weight=1)

    lbl_tot  = stat_card(sb,"TOTAL",   0, FG)
    lbl_ok   = stat_card(sb,"WORKING", 1, GREEN)
    lbl_fail = stat_card(sb,"FAILED",  2, RED)
    lbl_fast = stat_card(sb,"FAST <800ms", 3, GREEN)
    lbl_med  = stat_card(sb,"MED <3s", 4, YELLOW)
    lbl_slow = stat_card(sb,"SLOW",    5, ORANGE)
    lbl_pct  = stat_card(sb,"SUCCESS %",6, ACCENT)

    # progress in last card slot
    pf = ttk.Frame(sb, style="Card.TFrame", padding=(14,10))
    pf.grid(row=0, column=7, sticky="nsew", padx=3, pady=4)
    sb.columnconfigure(7, weight=2)
    ttk.Label(pf, text="PROGRESS", style="D.TLabel").pack(anchor="w")
    pbar = ttk.Progressbar(pf, mode="determinate", length=160)
    pbar.pack(fill="x", pady=(6,2))
    pbar_txt = tk.Label(pf, text="—", bg=BG2, fg=FG2, font=FH)
    pbar_txt.pack(anchor="w")

    def update_stats(ok, tot, done, fast=0, med=0, slow=0):
        fail = tot - ok
        pct  = ok/tot*100 if tot else 0
        lbl_tot ["text"]  = str(tot)
        lbl_ok  ["text"]  = str(ok)
        lbl_fail["text"]  = str(fail)
        lbl_fast["text"]  = str(fast)
        lbl_med ["text"]  = str(med)
        lbl_slow["text"]  = str(slow)
        lbl_pct ["text"]  = f"{pct:.1f}%"
        pbar["value"] = int(done/tot*100) if tot else 0
        pbar_txt["text"] = f"{done}/{tot}"

    hline(outer, row=4, col=0)  # between stats and table (visual only, reuse row)

    # ── filter bar ───────────────────────────────────────────────────────────
    outer.rowconfigure(5, weight=0)
    outer.rowconfigure(6, weight=1)
    fb = ttk.Frame(outer, style="Panel.TFrame", padding=(8,5))
    fb.grid(row=5, column=0, sticky="ew")
    tk.Label(fb, text="Filter:", bg=BG3, fg=FG2, font=FH).pack(side=tk.LEFT, padx=(0,6))
    fe = ttk.Entry(fb, textvariable=filter_v, width=28)
    fe.pack(side=tk.LEFT, padx=(0,10))

    def apply_filter(*_):
        q    = filter_v.get().lower()
        mode = filter_mode.get()
        tree.delete(*tree.get_children())
        for i, row in enumerate(all_rows):
            st, proxy, ms, country, cc, proto, err = row
            if mode == "ok"   and st != "✓": continue
            if mode == "fail" and st != "✗": continue
            if q and q not in " ".join(str(x) for x in row).lower(): continue
            # ─ speed badge in ms cell ─
            ms_disp = ms
            if ms and st == "✓":
                try:
                    ms_f = float(ms)
                    if   ms_f < SPEED_FAST: ms_disp = f"{ms} ⚡"
                    elif ms_f < SPEED_MED:  ms_disp = f"{ms} ~"
                    else:                   ms_disp = f"{ms} ⏱"
                except ValueError:
                    pass
            disp_row = (st, proxy, ms_disp, country, cc, proto, err)
            # ─ tag by ok/fail only ─
            tag  = "ok" if st == "✓" else "fail"
            tags = (tag, "odd") if i % 2 else (tag,)
            tree.insert("", "end", values=disp_row, tags=tags)

    filter_v.trace_add("write", apply_filter)

    for txt,val in [("All","all"),("Working","ok"),("Failed","fail")]:
        tk.Radiobutton(fb, text=txt, variable=filter_mode, value=val,
                       command=apply_filter, bg=BG3, fg=FG2,
                       selectcolor=BG3, activebackground=BG3,
                       activeforeground=FG, font=FH).pack(side=tk.LEFT, padx=4)

    # ── table ────────────────────────────────────────────────────────────────
    tf = ttk.Frame(outer)
    tf.grid(row=6, column=0, sticky="nsew")
    tf.rowconfigure(0, weight=1)
    tf.columnconfigure(0, weight=1)

    cols = ("status","proxy","ms","country","code","proto","error")
    tree = ttk.Treeview(tf, columns=cols, show="headings", height=18)
    cfg_cols = {
        "status":("✓",44,"center"), "proxy":("Proxy",230,"w"),
        "ms":("ms",60,"e"),         "country":("Country",130,"w"),
        "code":("CC",40,"center"),  "proto":("Proto",68,"center"),
        "error":("Error",360,"w"),
    }

    def sort_col(col):
        rev = sort_state["col"]==col and not sort_state["rev"]
        sort_state.update(col=col, rev=rev)
        items = [(tree.set(k,col),k) for k in tree.get_children()]
        try:    items.sort(key=lambda t: float(t[0]) if t[0] else 1e9, reverse=rev)
        except: items.sort(key=lambda t: t[0].lower(), reverse=rev)
        for idx,(_,k) in enumerate(items): tree.move(k,"",idx)

    for cid,(txt,w,anc) in cfg_cols.items():
        tree.heading(cid, text=txt, command=lambda c=cid: sort_col(c))
        tree.column(cid, width=w, anchor=anc, minwidth=28)

    ys = ttk.Scrollbar(tf, orient=tk.VERTICAL,   command=tree.yview)
    xs = ttk.Scrollbar(tf, orient=tk.HORIZONTAL,  command=tree.xview)
    tree.configure(yscrollcommand=ys.set, xscrollcommand=xs.set)
    tree.grid(row=0,column=0,sticky="nsew")
    ys.grid(row=0,column=1,sticky="ns")
    xs.grid(row=1,column=0,sticky="ew")

    tree.tag_configure("ok",   foreground=GREEN)
    tree.tag_configure("fail", foreground=RED)
    tree.tag_configure("odd",  background="#0d1117")

    # right-click context menu
    ctx = tk.Menu(root, tearoff=0, bg=BG2, fg=FG,
                  activebackground=ACCENT, activeforeground=BG)

    def _sel_val(col):
        sel = tree.selection()
        if not sel: return None
        return tree.item(sel[0])["values"][list(cols).index(col)]

    def copy_proxy():
        v = _sel_val("proxy")
        if v: root.clipboard_clear(); root.clipboard_append(str(v))

    def copy_hp():
        v = _sel_val("proxy")
        if v:
            hp = v.split("://",1)[-1] if "://" in str(v) else str(v)
            root.clipboard_clear(); root.clipboard_append(hp)

    ctx.add_command(label="Copy proxy URL",   command=copy_proxy)
    ctx.add_command(label="Copy host:port",   command=copy_hp)

    def show_ctx(e):
        iid = tree.identify_row(e.y)
        if iid: tree.selection_set(iid)
        try: ctx.tk_popup(e.x_root, e.y_root)
        finally: ctx.grab_release()

    tree.bind("<Button-3>", show_ctx)

    # ── log panel ────────────────────────────────────────────────────────────
    hline(outer, row=7)
    log_open = tk.BooleanVar(value=False)
    log_frm  = ttk.Frame(outer, style="Panel.TFrame")

    def toggle_log():
        if log_open.get():
            log_frm.grid(row=8,column=0,sticky="ew",padx=0)
        else:
            log_frm.grid_remove()

    log_open.trace_add("write", lambda *_: toggle_log())

    log_box = tk.Text(log_frm, height=5, bg=BG3, fg=FG2, font=("Consolas",8),
                      state="disabled", wrap="none", relief="flat", bd=0)
    log_box.pack(fill="both", expand=True, padx=8, pady=4)

    def log_append(msg):
        log_box.config(state="normal")
        log_box.insert("end", msg+"\n")
        log_box.see("end")
        log_box.config(state="disabled")

    def log_clear():
        log_box.config(state="normal")
        log_box.delete("1.0","end")
        log_box.config(state="disabled")

    # ── bottom toolbar ───────────────────────────────────────────────────────
    hline(outer, row=9)
    bot = ttk.Frame(outer, style="Card.TFrame", padding=(10,7))
    bot.grid(row=10, column=0, sticky="ew")

    def set_running(v):
        nonlocal is_running
        is_running = v
        start_btn.config(state=tk.DISABLED if v else tk.NORMAL)
        retry_btn.config(state=tk.DISABLED if v else tk.NORMAL)

    _prog = {"done":0,"total":0,"ok":0,"fast":0,"med":0,"slow":0}

    def worker(proxy_file_override=None):
        path = proxy_file_override or list_path.get().strip()
        if not path:
            root.after(0,lambda:fail_msg("Choose a proxy list file.")); return
        if not Path(path).is_file():
            root.after(0,lambda:fail_msg("File not found.")); return

        def on_prog(r, done, total):
            _prog["done"]=done; _prog["total"]=total
            if r.ok:
                _prog["ok"]+=1
                ms=r.ms or 0
                if   ms<SPEED_FAST: _prog["fast"]+=1
                elif ms<SPEED_MED:  _prog["med"]+=1
                else:               _prog["slow"]+=1
            root.after(0, lambda d=done,t=total,s=dict(_prog):
                update_stats(s["ok"],t,d,s["fast"],s["med"],s["slow"]))

        def on_phase(msg):
            root.after(0,lambda m=msg: status_v.set(m))

        cfg_r = RunConfig(
            proxy_file=path,
            test_url=test_url.get().strip() or "https://httpbin.org/ip",
            timeout=float(timeout.get()), workers=int(workers.get()),
            dedupe=bool(dedupe.get()), insecure=bool(insecure.get()),
            do_geo=bool(do_geo.get()), plain_out=bool(plain_out.get()),
            auto_save=bool(auto_save.get()),
            save_ok_path=None, save_bad_path=None,
            no_write=not bool(auto_save.get()),
            on_check_progress=on_prog, on_phase=on_phase,
        )
        try:
            rep = run_proxy_check(cfg_r)
        except Exception as e:
            root.after(0,lambda err=str(e): fail_msg(err)); return
        if rep.n_checked==0 and rep.n_raw==0:
            root.after(0,lambda: fail_msg("No proxies in file.")); return
        root.after(0,lambda r=rep: finish(r))

    def finish(rep):
        last_report[0] = rep
        all_rows.clear()
        for i,row in enumerate(rep.rows):
            ms_v = row.ms
            ms_t = f"{ms_v:.0f}" if ms_v is not None else ""
            st   = "✓" if row.ok else "✗"
            all_rows.append((st,row.proxy,ms_t,row.country,row.country_code,row.protocol,row.error))
        apply_filter()
        for line in rep.log_lines:
            log_append(line)
        status_v.set("Done  ✓")
        f,m,sl = 0,0,0
        for r in rep.rows:
            if r.ok:
                ms=r.ms or 0
                if ms<SPEED_FAST: f+=1
                elif ms<SPEED_MED: m+=1
                else: sl+=1
        update_stats(rep.ok_count, rep.n_checked, rep.n_checked, f, m, sl)
        # ─ save settings ─
        save_settings({
            "proxy_file": list_path.get(), "test_url": test_url.get(),
            "timeout": timeout.get(), "workers": workers.get(),
            "dedupe": dedupe.get(), "insecure": insecure.get(),
            "do_geo": do_geo.get(), "plain_out": plain_out.get(),
            "auto_save": auto_save.get(),
        })
        set_running(False)
        # ─ summary popup ─
        _show_summary(rep, f, m, sl)

    def _show_summary(rep, fast, med, slow):
        w = tk.Toplevel(root)
        w.title("Check Complete")
        w.configure(bg=BG2)
        w.resizable(False, False)
        total = rep.n_checked
        ok    = rep.ok_count
        fail  = total - ok
        pct   = ok/total*100 if total else 0
        # title
        tk.Label(w, text="✔  Check Complete", bg=BG2, fg=GREEN,
                 font=("Segoe UI Semibold",14), padx=20, pady=12).grid(row=0,column=0,columnspan=4,sticky="w")
        # mini stat cards inside popup
        def _mc(parent,label,val,color,col):
            f2 = tk.Frame(parent,bg=BG3,padx=14,pady=8)
            f2.grid(row=0,column=col,sticky="nsew",padx=4,pady=(0,10))
            tk.Label(f2,text=label,bg=BG3,fg=FG2,font=FH).pack(anchor="w")
            tk.Label(f2,text=str(val),bg=BG3,fg=color,font=("Segoe UI",16,"bold")).pack(anchor="w")
        row_frm = tk.Frame(w,bg=BG2); row_frm.grid(row=1,column=0,columnspan=4,padx=10)
        for i in range(6): row_frm.columnconfigure(i,weight=1)
        _mc(row_frm,"Total",   total, FG,     0)
        _mc(row_frm,"Working", ok,    GREEN,  1)
        _mc(row_frm,"Failed",  fail,  RED,    2)
        _mc(row_frm,"Success",f"{pct:.1f}%",ACCENT,3)
        _mc(row_frm,"Fast",    fast,  GREEN,  4)
        _mc(row_frm,"Med/Slow",med+slow,YELLOW,5)
        # files written
        if rep.wrote_ok:
            tk.Label(w,text=f"✓ Saved working → {rep.wrote_ok}",
                     bg=BG2,fg=FG2,font=FH,padx=20).grid(row=2,column=0,columnspan=4,sticky="w")
        if rep.wrote_bad:
            tk.Label(w,text=f"✓ Saved failed  → {rep.wrote_bad}",
                     bg=BG2,fg=FG2,font=FH,padx=20).grid(row=3,column=0,columnspan=4,sticky="w")
        # close button
        ttk.Button(w,text="Close",command=w.destroy,style="Accent.TButton").grid(
            row=4,column=0,columnspan=4,pady=14)
        w.after(100, lambda: w.focus_force())

    def fail_msg(msg):
        status_v.set("Error"); set_running(False)
        messagebox.showerror("Proxy Checker", msg)

    def start(override=None):
        if is_running: return
        for k in _prog: _prog[k]=0
        all_rows.clear()
        tree.delete(*tree.get_children())
        log_clear()
        status_v.set("Running…")
        update_stats(0,0,0)
        pbar_txt["text"]="—"
        set_running(True)
        threading.Thread(target=worker, args=(override,), daemon=True).start()

    def retry_failed():
        rep = last_report[0]
        if not rep:
            messagebox.showinfo("Proxy Checker","Run a check first."); return
        if not rep.failed_lines:
            messagebox.showinfo("Proxy Checker","No failed proxies."); return
        tmp = Path(list_path.get()).parent / "_retry_tmp.txt"
        tmp.write_text("\n".join(rep.failed_lines)+"\n", encoding="utf-8", newline="\n")
        start(str(tmp))

    def save_lines(lines, title):
        if not lines:
            messagebox.showinfo("Proxy Checker","Nothing to save."); return
        p = filedialog.asksaveasfilename(title=title, defaultextension=".txt",
            filetypes=[("Text","*.txt"),("CSV","*.csv"),("All","*.*")])
        if not p: return
        try:
            if p.endswith(".csv"):
                with open(p,"w",newline="",encoding="utf-8") as f:
                    w = csv.writer(f)
                    w.writerow(["status","proxy","ms","country","cc","proto","error"])
                    for row in all_rows: w.writerow(row)
            else:
                Path(p).write_text("\n".join(lines)+"\n",encoding="utf-8",newline="\n")
            messagebox.showinfo("Proxy Checker",f"Saved:\n{p}")
        except OSError as e:
            messagebox.showerror("Proxy Checker",str(e))

    def save_csv():
        if not all_rows:
            messagebox.showinfo("Proxy Checker","Run a check first."); return
        save_lines([], "Export CSV")

    def export_all():
        save_lines([], "Export all results")

    start_btn = ttk.Button(bot, text="▶  Start Check", command=lambda:start(), style="Accent.TButton")
    start_btn.pack(side=tk.LEFT, padx=(0,8))
    retry_btn = ttk.Button(bot, text="↺  Retry Failed", command=retry_failed, style="Warn.TButton")
    retry_btn.pack(side=tk.LEFT, padx=4)

    ttk.Button(bot, text="Save Working",
               command=lambda: save_lines(last_report[0].working_lines if last_report[0] else [],
                                          "Save working"), style="G.TButton").pack(side=tk.LEFT,padx=4)
    ttk.Button(bot, text="Save Failed",
               command=lambda: save_lines(last_report[0].failed_lines if last_report[0] else [],
                                          "Save failed"), style="G.TButton").pack(side=tk.LEFT,padx=4)

    def export_csv_all():
        if not all_rows:
            messagebox.showinfo("Proxy Checker","Run a check first."); return
        p = filedialog.asksaveasfilename(title="Export CSV",defaultextension=".csv",
            filetypes=[("CSV","*.csv"),("All","*.*")])
        if not p: return
        try:
            with open(p,"w",newline="",encoding="utf-8") as f:
                w=csv.writer(f)
                w.writerow(["status","proxy","ms","country","cc","proto","error"])
                for row in all_rows: w.writerow(row)
            messagebox.showinfo("Proxy Checker",f"Exported:\n{p}")
        except OSError as e:
            messagebox.showerror("Proxy Checker",str(e))

    ttk.Button(bot, text="Export CSV", command=export_csv_all, style="G.TButton").pack(side=tk.LEFT,padx=4)

    def copy_working_clipboard():
        rep = last_report[0]
        if not rep or not rep.working_lines:
            messagebox.showinfo("Proxy Checker","No working proxies to copy."); return
        root.clipboard_clear()
        root.clipboard_append("\n".join(rep.working_lines))
        status_v.set(f"Copied {len(rep.working_lines)} working proxies ✓")

    ttk.Button(bot, text="📌 Copy Working", command=copy_working_clipboard,
               style="G.TButton").pack(side=tk.LEFT, padx=4)
    ttk.Checkbutton(bot, text="Show log", variable=log_open).pack(side=tk.LEFT, padx=12)
    ttk.Button(bot, text="Quit", command=root.destroy, style="G.TButton").pack(side=tk.RIGHT)

    # ── Tools ────────────────────────────────────────────────────────────────

    def tool_single_test():
        """Popup: test a single proxy URL against a URL."""
        win = tk.Toplevel(root)
        win.title("Single Proxy Tester")
        win.configure(bg=BG2)
        win.resizable(False, False)
        tk.Label(win, text="Single Proxy Tester", bg=BG2, fg=FG,
                 font=("Segoe UI Semibold",12), pady=10, padx=16).grid(row=0,column=0,columnspan=3,sticky="w")
        tk.Label(win, text="Proxy URL", bg=BG2, fg=FG2, font=FH, padx=16).grid(row=1,column=0,sticky="w")
        pv = tk.StringVar()
        ttk.Entry(win, textvariable=pv, width=40).grid(row=1,column=1,sticky="ew",padx=4,pady=4)
        tk.Label(win, text="Test URL", bg=BG2, fg=FG2, font=FH, padx=16).grid(row=2,column=0,sticky="w")
        uv = tk.StringVar(value=test_url.get())
        ttk.Entry(win, textvariable=uv, width=40).grid(row=2,column=1,sticky="ew",padx=4,pady=4)
        res = tk.Label(win, text="", bg=BG2, fg=FG2, font=FH, padx=16, wraplength=380)
        res.grid(row=4,column=0,columnspan=3,sticky="ew",pady=6)
        btn = ttk.Button(win, text="Test", style="Accent.TButton")
        btn.grid(row=3,column=1,sticky="w",pady=6)
        def _run():
            import time, urllib.request
            proxy = pv.get().strip()
            url   = uv.get().strip() or "https://httpbin.org/ip"
            if not proxy:
                res.config(text="Enter a proxy URL.", fg=RED); return
            if "://" not in proxy: proxy = "http://" + proxy
            btn.config(state=tk.DISABLED)
            res.config(text="Testing…", fg=FG2)
            def _do():
                import urllib.request
                h = urllib.request.ProxyHandler({"http":proxy,"https":proxy})
                o = urllib.request.build_opener(h)
                t0 = time.perf_counter()
                try:
                    with o.open(urllib.request.Request(url,headers={"User-Agent":"ProxyChecker/1.0"}),
                                timeout=float(timeout.get())) as r:
                        body = r.read(512).decode("utf-8",errors="replace")
                    ms = (time.perf_counter()-t0)*1000
                    win.after(0,lambda: (res.config(text=f"✓  OK — {ms:.0f} ms\n{body[:120]}",fg=GREEN),
                                        btn.config(state=tk.NORMAL)))
                except Exception as e:
                    ms = (time.perf_counter()-t0)*1000
                    win.after(0,lambda: (res.config(text=f"✗  FAIL — {ms:.0f} ms\n{e}",fg=RED),
                                        btn.config(state=tk.NORMAL)))
            threading.Thread(target=_do,daemon=True).start()
        btn.config(command=_run)
        win.columnconfigure(1,weight=1)

    def tool_format_convert():
        """Popup: bulk-convert proxy formats."""
        win = tk.Toplevel(root)
        win.title("Format Converter")
        win.configure(bg=BG2)
        win.geometry("600x420")
        tk.Label(win, text="Format Converter", bg=BG2, fg=FG,
                 font=("Segoe UI Semibold",12), pady=8, padx=14).pack(anchor="w")
        ctrlf = tk.Frame(win, bg=BG2)
        ctrlf.pack(fill="x", padx=14)
        fmt_var = tk.StringVar(value="http")
        tk.Label(ctrlf, text="Convert to:", bg=BG2, fg=FG2, font=FH).pack(side=tk.LEFT)
        for txt,val in [("http://","http"),("https://","https"),("socks4://","socks4"),("socks5://","socks5"),("host:port only","plain")]:
            tk.Radiobutton(ctrlf,text=txt,variable=fmt_var,value=val,
                           bg=BG2,fg=FG2,selectcolor=BG3,activebackground=BG2,
                           activeforeground=FG,font=FH).pack(side=tk.LEFT,padx=4)
        pf2 = tk.Frame(win,bg=BG2); pf2.pack(fill="both",expand=True,padx=14,pady=6)
        pf2.columnconfigure(0,weight=1); pf2.columnconfigure(1,weight=1)
        tk.Label(pf2,text="Input",bg=BG2,fg=FG2,font=FH).grid(row=0,column=0,sticky="w")
        tk.Label(pf2,text="Output",bg=BG2,fg=FG2,font=FH).grid(row=0,column=1,sticky="w",padx=(8,0))
        tin  = tk.Text(pf2,bg=BG3,fg=FG,font=("Consolas",9),relief="flat",bd=0)
        tout = tk.Text(pf2,bg=BG3,fg=FG,font=("Consolas",9),relief="flat",bd=0,state="disabled")
        tin .grid(row=1,column=0,sticky="nsew",padx=(0,4))
        tout.grid(row=1,column=1,sticky="nsew",padx=(4,0))
        pf2.rowconfigure(1,weight=1)
        def _convert():
            scheme = fmt_var.get()
            lines  = tin.get("1.0","end").splitlines()
            out = []
            for ln in lines:
                ln=ln.strip()
                if not ln or ln.startswith("#"): continue
                hp = ln.split("://",1)[-1] if "://" in ln else ln
                if   scheme=="plain":  out.append(hp)
                else:                  out.append(f"{scheme}://{hp}")
            tout.config(state="normal")
            tout.delete("1.0","end")
            tout.insert("end","\n".join(out))
            tout.config(state="disabled")
        def _copy_out():
            root.clipboard_clear()
            root.clipboard_append(tout.get("1.0","end").strip())
            messagebox.showinfo("Copied","Output copied to clipboard.",parent=win)
        bf = tk.Frame(win,bg=BG2); bf.pack(fill="x",padx=14,pady=(0,10))
        ttk.Button(bf,text="Convert",command=_convert,style="Accent.TButton").pack(side=tk.LEFT,padx=(0,8))
        ttk.Button(bf,text="Copy output",command=_copy_out,style="G.TButton").pack(side=tk.LEFT)

    def tool_dedupe_file():
        """Popup: deduplicate a proxy list file in place."""
        win = tk.Toplevel(root)
        win.title("Deduplicate File")
        win.configure(bg=BG2)
        win.resizable(False, False)
        tk.Label(win,text="Deduplicate Proxy File",bg=BG2,fg=FG,
                 font=("Segoe UI Semibold",12),pady=8,padx=14).grid(row=0,column=0,columnspan=3,sticky="w")
        tk.Label(win,text="File",bg=BG2,fg=FG2,font=FH,padx=14).grid(row=1,column=0,sticky="w")
        fv = tk.StringVar(value=list_path.get())
        ttk.Entry(win,textvariable=fv,width=44).grid(row=1,column=1,sticky="ew",padx=4,pady=4)
        def _br():
            p=filedialog.askopenfilename(filetypes=[("Text","*.txt"),("All","*.*")])
            if p: fv.set(p)
        ttk.Button(win,text="Browse",command=_br,style="G.TButton").grid(row=1,column=2,padx=(4,14))
        info = tk.Label(win,text="",bg=BG2,fg=FG2,font=FH,padx=14,wraplength=380)
        info.grid(row=3,column=0,columnspan=3,sticky="ew",pady=6)
        def _run():
            p=Path(fv.get().strip())
            if not p.is_file(): info.config(text="File not found.",fg=RED); return
            lines=[l.strip() for l in p.read_text(encoding="utf-8",errors="replace").splitlines() if l.strip()]
            seen=set(); out=[]
            for l in lines:
                if l not in seen: seen.add(l); out.append(l)
            p.write_text("\n".join(out)+"\n",encoding="utf-8",newline="\n")
            info.config(text=f"Done. {len(lines)} → {len(out)} lines ({len(lines)-len(out)} removed).",fg=GREEN)
        ttk.Button(win,text="Deduplicate & Save",command=_run,style="Accent.TButton").grid(row=2,column=1,sticky="w",pady=6)
        win.columnconfigure(1,weight=1)

    def tool_merge_files():
        """Popup: merge multiple proxy list files."""
        win = tk.Toplevel(root)
        win.title("Merge Proxy Files")
        win.configure(bg=BG2)
        win.geometry("520x360")
        tk.Label(win,text="Merge Proxy Files",bg=BG2,fg=FG,
                 font=("Segoe UI Semibold",12),pady=8,padx=14).pack(anchor="w")
        tk.Label(win,text="Add files below, then merge into one output file.",
                 bg=BG2,fg=FG2,font=FH,padx=14).pack(anchor="w")
        lbf = tk.Frame(win,bg=BG2); lbf.pack(fill="both",expand=True,padx=14,pady=6)
        lb  = tk.Listbox(lbf,bg=BG3,fg=FG,font=("Consolas",9),selectbackground=ACCENT,
                         selectforeground=BG,relief="flat",bd=0)
        lb.pack(side=tk.LEFT,fill="both",expand=True)
        ys2=tk.Scrollbar(lbf,command=lb.yview,bg=BG3); ys2.pack(side=tk.RIGHT,fill="y")
        lb.config(yscrollcommand=ys2.set)
        bf2=tk.Frame(win,bg=BG2); bf2.pack(fill="x",padx=14,pady=(0,4))
        dedup_merge = tk.BooleanVar(value=True)
        def _add():
            paths=filedialog.askopenfilenames(filetypes=[("Text","*.txt"),("All","*.*")])
            for p in paths: lb.insert("end",p)
        def _rem():
            for i in reversed(lb.curselection()): lb.delete(i)
        def _merge():
            files=[lb.get(i) for i in range(lb.size())]
            if not files: messagebox.showwarning("Merge","Add files first.",parent=win); return
            out_p=filedialog.asksaveasfilename(title="Save merged file",defaultextension=".txt",
                filetypes=[("Text","*.txt"),("All","*.*")])
            if not out_p: return
            all_lines=[]
            for fp in files:
                try:
                    lines=Path(fp).read_text(encoding="utf-8",errors="replace").splitlines()
                    all_lines.extend(l.strip() for l in lines if l.strip() and not l.startswith("#"))
                except OSError: pass
            if dedup_merge.get():
                seen=set(); deduped=[]
                for l in all_lines:
                    if l not in seen: seen.add(l); deduped.append(l)
                all_lines=deduped
            Path(out_p).write_text("\n".join(all_lines)+"\n",encoding="utf-8",newline="\n")
            messagebox.showinfo("Merge",f"Merged {len(all_lines)} lines into:\n{out_p}",parent=win)
        ttk.Button(bf2,text="Add files…",command=_add,style="Accent.TButton").pack(side=tk.LEFT,padx=(0,6))
        ttk.Button(bf2,text="Remove selected",command=_rem,style="Warn.TButton").pack(side=tk.LEFT,padx=(0,14))
        ttk.Checkbutton(bf2,text="Dedupe on merge",variable=dedup_merge).pack(side=tk.LEFT)
        ttk.Button(bf2,text="Merge & Save",command=_merge,style="G.TButton").pack(side=tk.RIGHT)

    # also wire a Tools button in the bottom bar
    tools_menu = tk.Menu(root, tearoff=0, bg=BG2, fg=FG,
                         activebackground=ACCENT, activeforeground=BG)
    tools_menu.add_command(label="🔍  Single Proxy Tester",  command=tool_single_test)
    tools_menu.add_command(label="🔄  Format Converter",     command=tool_format_convert)
    tools_menu.add_command(label="🧹  Deduplicate File",     command=tool_dedupe_file)
    tools_menu.add_command(label="🔗  Merge Files",          command=tool_merge_files)

    def show_tools_menu():
        w = tools_btn.winfo_rootx()
        h = tools_btn.winfo_rooty()
        try: tools_menu.tk_popup(w, h)
        finally: tools_menu.grab_release()

    tools_btn = ttk.Button(bot, text="🛠 Tools ▾",
                           command=show_tools_menu, style="G.TButton")
    tools_btn.pack(side=tk.LEFT, padx=4)

    # menu bar
    mb  = tk.Menu(root,bg=BG2,fg=FG,activebackground=BG3,activeforeground=FG)
    mf  = tk.Menu(mb,tearoff=0,bg=BG2,fg=FG,activebackground=ACCENT,activeforeground=BG)
    mb.add_cascade(label="File",menu=mf)
    mf.add_command(label="Open list…",   command=browse)
    mf.add_separator()
    mf.add_command(label="Export CSV…",  command=export_csv_all)
    mf.add_separator()
    mf.add_command(label="Quit",         command=root.destroy)
    mt = tk.Menu(mb,tearoff=0,bg=BG2,fg=FG,activebackground=ACCENT,activeforeground=BG)
    mb.add_cascade(label="Tools",menu=mt)
    mt.add_command(label="Single Proxy Tester",  command=tool_single_test)
    mt.add_command(label="Format Converter",     command=tool_format_convert)
    mt.add_command(label="Deduplicate File",     command=tool_dedupe_file)
    mt.add_command(label="Merge Files",          command=tool_merge_files)
    mh = tk.Menu(mb,tearoff=0,bg=BG2,fg=FG,activebackground=ACCENT,activeforeground=BG)
    mb.add_cascade(label="Help",menu=mh)
    mh.add_command(label="About", command=lambda: _about_dialog())

    def _about_dialog():
        w = tk.Toplevel(root)
        w.title("About Proxy Checker Pro")
        w.configure(bg=BG2)
        w.resizable(False, False)
        tk.Label(w, text="⬡ Proxy Checker Pro", bg=BG2, fg=FG,
                 font=("Segoe UI Semibold",14), pady=8, padx=24).grid(row=0,column=0,columnspan=2)
        for i,(k,v) in enumerate([("Version","2.1.0"),("Python","3 stdlib only")]):
            tk.Label(w, text=k+":", bg=BG2, fg=FG2, font=FH, padx=24, pady=1
                    ).grid(row=i+1,column=0,sticky="w")
            tk.Label(w, text=v, bg=BG2, fg=FG, font=FH, padx=8, pady=1
                    ).grid(row=i+1,column=1,sticky="w")
        sep = tk.Frame(w, bg=BORDER, height=1)
        sep.grid(row=3, column=0, columnspan=2, sticky="ew", padx=24, pady=6)
        tk.Label(w, text="Contact:", bg=BG2, fg=FG2, font=FH, padx=24
                ).grid(row=4,column=0,sticky="w")
        links_f = tk.Frame(w, bg=BG2)
        links_f.grid(row=4, column=1, sticky="w", padx=8)
        for txt,url in [("📧 Telegram: @werlist99",None),
                        ("🌐 werlist99.blogspot.com","https://werlist99.blogspot.com/")]:
            if url:
                lb = tk.Label(links_f, text=txt, bg=BG2, fg=ACCENT, font=FH, cursor="hand2")
                lb.pack(anchor="w")
                lb.bind("<Button-1>", lambda e,u=url: _open_url(u))
                lb.bind("<Enter>", lambda e: e.widget.config(fg="#79c0ff"))
                lb.bind("<Leave>", lambda e: e.widget.config(fg=ACCENT))
            else:
                tk.Label(links_f, text=txt, bg=BG2, fg=FG, font=FH).pack(anchor="w")
        ttk.Button(w, text="Close", command=w.destroy, style="Accent.TButton"
                  ).grid(row=5,column=0,columnspan=2,pady=14)
        w.after(100, lambda: w.focus_force())

    def _open_url(url):
        import webbrowser
        webbrowser.open(url)

    root.config(menu=mb)

    # ── keyboard shortcuts ───────────────────────────────────────────────────
    root.bind("<F5>",          lambda e: start())
    root.bind("<Control-e>",   lambda e: export_csv_all())
    root.bind("<Control-w>",   lambda e: copy_working_clipboard())
    root.bind("<Escape>",      lambda e: (filter_v.set(""), filter_mode.set("all"), apply_filter()))
    root.bind("<Control-r>",   lambda e: retry_failed())

    def _on_close():
        save_settings({
            "proxy_file": list_path.get(), "test_url": test_url.get(),
            "timeout": timeout.get(),      "workers": workers.get(),
            "dedupe": dedupe.get(),        "insecure": insecure.get(),
            "do_geo": do_geo.get(),        "plain_out": plain_out.get(),
            "auto_save": auto_save.get(),
        })
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", _on_close)

    root.mainloop()

if __name__ == "__main__":
    main()
