# 🌐 Proxy-CheckerPro — Dark-themed HTTP/HTTPS proxy checker with GUI & CLI

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/zougar99/Proxy-CheckerPro/blob/main/LICENSE)
[![GitHub stars](https://img.shields.io/github/stars/zougar99/Proxy-CheckerPro?style=social)](https://github.com/zougar99/Proxy-CheckerPro)
[![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20Linux-blue)](https://github.com/zougar99/Proxy-CheckerPro)

> Dark-themed HTTP/HTTPS proxy checker with GUI & CLI. Built with Python 3 stdlib. Tests proxy speed, anonymity level, and geolocation.

---

## 📖 Table of Contents
- [Features](#-features)
- [How It Works](#-how-it-works)
- [Tech Stack](#-tech-stack)
- [Installation](#-installation)
- [Configuration](#-configuration)
- [Usage Guide](#-usage-guide)
- [Screenshots](#-screenshots)
- [Roadmap](#-roadmap)
- [FAQ](#-faq)
- [Troubleshooting](#-troubleshooting)
- [Contributing](#-contributing)
- [License](#-license)

---

## ✨ Features
- ✔ **Multi-Protocol** — HTTP, HTTPS, SOCKS4, SOCKS5 proxy testing
- ✔ **Speed Test** — Measures response time and throughput
- ✔ **Anonymity Check** — Detects transparent, anonymous, and elite proxies
- ✔ **Geolocation** — Resolves country, city, ISP for each proxy
- ✔ **Batch Mode** — Import/export proxy lists (TXT, CSV, JSON)
- ✔ **GUI + CLI** — Desktop interface and command-line modes
- ✔ **Export** — Save working proxies with metadata

---

## 🔮 How It Works

```
  Input ──► Processing Pipeline ──► Output
  ┌────────┐   ┌────────┐   ┌────────┐
  │ Data   │──►│ Engine │──►│ Result │
  │ Source │   │ Logic  │   │        │
  └────────┘   └────────┘   └────────┘
```

1. **Input** — Load data from file, API, or user input
2. **Process** — Core engine applies logic/analysis/transformation
3. **Output** — Results displayed in UI, saved to file, or sent via API

---

## 💻 Tech Stack

| Component | Technology |
|-----------|-----------|
| Language | Python 3.10+ |
| UI | CustomTkinter |
| Network | socket + requests (stdlib) |
| Platform | Windows / Linux |

---

## 🚀 Installation

```bash
git clone https://github.com/zougar99/Proxy-CheckerPro.git
cd Proxy-CheckerPro
pip install -r requirements.txt
```

---

## 📄 Configuration

Create a `config.yaml` or `.env` file in the project root:

```yaml
# Application settings
debug: false
port: 8080
theme: dark
language: en
```

---

## 🧰 Usage Guide

**GUI:** `python main.py`

**CLI:**
python main.py --check --input proxies.txt --output valid.txt
python main.py --check --protocol socks5 --timeout 10

---

## 🖼 Screenshots

> *(Screenshots coming soon. PRs welcome!)*

---

## 🔄 Roadmap

- 🟢 Web dashboard
- 🟡 Mobile companion app
- ⚫ API access
- ⚫ Plugin system
- ⚫ Multi-language support

---

## ❓ FAQ

### How many proxies can I check at once?
Unlimited — uses async I/O for high throughput.

### Does it support proxy authentication?
Yes — user:pass@host:port format is supported.

---

## 🚧 Troubleshooting

| Problem | Solution |
|---------|----------|
| **App won't start** | Check Python version (3.10+); run `pip install -r requirements.txt` |
| **No output** | Check logs in `logs/` folder; enable debug mode in config |
| **Performance issues** | Close other applications; reduce batch size in config |
| **Dependency errors** | Create fresh venv: `python -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt` |

---

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit changes (`git commit -m 'Add amazing feature'`)
4. Push (`git push origin feature/amazing-feature`)
5. Open a Pull Request

---

## 📐 License
Distributed under the **MIT License**. See [`LICENSE`](https://github.com/zougar99/Proxy-CheckerPro/blob/main/LICENSE) for more information.

---

<p align="center">
  Made with ❤️ by <a href="https://github.com/zougar99">zougar99</a>
</p>
