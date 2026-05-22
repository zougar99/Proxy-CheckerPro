# ⬡ Proxy Checker Pro 🔍

A fast, dark-themed HTTP/HTTPS proxy checker with GUI 🖥️ and CLI ⌨️. Built with Python 3 stdlib — no external dependencies.

## ✨ Features

- ⚡ **Multi-threaded checking** — test dozens of proxies in parallel
- 🌍 **Geo-lookup** — resolves proxy server country via ipwho.is / ip-api.com
- 🧹 **Deduplication** — removes duplicate proxies while preserving order
- 🔌 **Flexible input** — accepts `host:port`, `http://...`, `https://...`, `socks4://...`, `socks5://...`
- 💾 **Auto-save** — saves working/failed lists to `{filename}_ok.txt` / `{filename}_bad.txt`
- 🛠️ **GUI tools** — single proxy tester, format converter, file deduplicator, file merger
- ⌨️ **Keyboard shortcuts** — `F5` start, `Ctrl+E` export, `Ctrl+W` copy working, `Ctrl+R` retry failed
- 🔎 **Filtering & sorting** — filter by status/text, click column headers to sort

## 🚀 Usage

### 🖥️ GUI
```bash
python proxy_checker_app.py
```

### ⌨️ CLI
```bash
python proxy_checker.py -f proxies.txt
python proxy_checker.py -f proxies.txt --insecure -w 50 --no-geo
python proxy_checker.py --help
```

### 📎 Extract `ip:port`
```bash
python extract_ip_port.py messy_list.txt
```

## ⚙️ Settings

Persisted to `.proxy_checker_settings.json` on exit.

## ℹ️ About

**Version:** 2.1.0  
**Author:** Proxy Checker Pro  
**License:** MIT  

Built entirely with Python 3 standard library — no third-party packages required. Uses `urllib.request` for proxy testing, `threading` / `concurrent.futures` for parallelism, and `tkinter` for the GUI.
