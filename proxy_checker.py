#!/usr/bin/env python3
"""
Check HTTP/HTTPS proxies against a test URL (stdlib only).
CLI: python proxy_checker.py --help
GUI: python proxy_checker_app.py
"""

from __future__ import annotations

import argparse
import ipaddress
import json
import socket
import ssl
import sys
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable

ProgressCb = Callable[["CheckResult", int, int], None]


@dataclass
class CheckResult:
    proxy_raw: str
    ok: bool
    ms: float | None
    error: str | None = None


@dataclass
class RunConfig:
    proxy_file: str
    test_url: str = "https://httpbin.org/ip"
    timeout: float = 15.0
    workers: int = 25
    dedupe: bool = True
    insecure: bool = False
    do_geo: bool = True
    geo_timeout: float = 6.0
    geo_workers: int = 12
    plain_out: bool = False
    """If True, write stem_ok.txt / stem_bad.txt next to proxy_file when save paths not set."""
    auto_save: bool = True
    save_ok_path: str | None = None
    save_bad_path: str | None = None
    """If True, do not write any files."""
    no_write: bool = False
    on_check_progress: ProgressCb | None = None
    """Optional status text during long phases (e.g. GUI)."""
    on_phase: Callable[[str], None] | None = None


@dataclass
class DisplayRow:
    ok: bool
    proxy: str
    host_port: str
    ms: float | None
    country: str
    country_code: str
    protocol: str
    error: str


@dataclass
class RunReport:
    proxy_file: str
    n_raw: int
    n_checked: int
    ok_count: int
    rows: list[DisplayRow] = field(default_factory=list)
    working_lines: list[str] = field(default_factory=list)
    failed_lines: list[str] = field(default_factory=list)
    wrote_ok: str | None = None
    wrote_bad: str | None = None
    log_lines: list[str] = field(default_factory=list)


def normalize_proxy(line: str) -> str | None:
    line = line.strip()
    if not line or line.startswith("#"):
        return None
    if "://" not in line:
        return f"http://{line}"
    return line


def err_to_str(exc: BaseException, max_len: int = 160) -> str:
    s = f"{type(exc).__name__}: {exc!s}"
    return s.encode("ascii", errors="replace").decode("ascii")[:max_len]


def host_port_line(proxy_url: str) -> str:
    if "://" in proxy_url:
        return proxy_url.split("://", 1)[1]
    return proxy_url


def parse_host_port(hp: str) -> tuple[str, int | None]:
    if ":" in hp:
        host, _, port_s = hp.rpartition(":")
        if host and port_s.isdigit():
            return host, int(port_s)
    return hp, None


def proxy_hostname(proxy_url: str) -> str:
    return parse_host_port(host_port_line(proxy_url))[0]


def protocol_label(proxy_url: str) -> str:
    lu = proxy_url.lower()
    if lu.startswith("socks5"):
        return "SOCKS5"
    if lu.startswith("socks4"):
        return "SOCKS4"
    if lu.startswith("https://"):
        return "HTTPS"
    _, port = parse_host_port(host_port_line(proxy_url))
    if port in (9050, 9051, 9150):
        return "SOCKS?"
    return "HTTP"


def resolve_ipv4(host: str) -> str | None:
    try:
        infos = socket.getaddrinfo(host, None, socket.AF_INET, socket.SOCK_STREAM)
        for _fam, _typ, _proto, _canon, sa in infos:
            return sa[0]
    except OSError:
        return None
    return None


def lookup_ip_country(ip: str, timeout: float) -> tuple[str, str]:
    if not ip:
        return ("?", "?")
    try:
        addr = ipaddress.ip_address(ip)
        if addr.is_private or addr.is_loopback or addr.is_reserved or addr.is_link_local:
            return ("Private", "XX")
    except ValueError:
        return ("?", "?")

    # ── primary: ipwho.is ─────────────────────────────────────────────────────
    try:
        url = f"https://ipwho.is/{ip}"
        req = urllib.request.Request(url, headers={"User-Agent": "ProxyChecker/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
        if data.get("success"):
            name = (data.get("country") or "").strip()
            code = (data.get("country_code") or "").strip()
            if name and code:
                return (name, code)
    except Exception:
        pass

    # ── fallback: ip-api.com (HTTP, free, no key needed) ─────────────────────
    try:
        url2 = f"http://ip-api.com/json/{ip}?fields=country,countryCode,status"
        req2 = urllib.request.Request(url2, headers={"User-Agent": "ProxyChecker/1.0"})
        with urllib.request.urlopen(req2, timeout=timeout) as resp2:
            data2 = json.loads(resp2.read().decode("utf-8", errors="replace"))
        if data2.get("status") == "success":
            name2 = (data2.get("country") or "").strip()
            code2 = (data2.get("countryCode") or "").strip()
            if name2 and code2:
                return (name2, code2)
    except Exception:
        pass

    return ("?", "?")



def build_host_geo_map(hosts: list[str], timeout: float, workers: int) -> dict[str, tuple[str, str]]:
    unique_hosts: list[str] = []
    seen: set[str] = set()
    for h in hosts:
        if h not in seen:
            seen.add(h)
            unique_hosts.append(h)

    ip_info: dict[str, tuple[str, str]] = {}
    lock = threading.Lock()
    out: dict[str, tuple[str, str]] = {}

    def one(host: str) -> None:
        ip = resolve_ipv4(host)
        if not ip:
            out[host] = ("?", "?")
            return
        with lock:
            if ip in ip_info:
                out[host] = ip_info[ip]
                return
        info = lookup_ip_country(ip, timeout)
        with lock:
            ip_info[ip] = info
        out[host] = info

    w = max(1, min(workers, len(unique_hosts)))
    with ThreadPoolExecutor(max_workers=w) as ex:
        list(ex.map(one, unique_hosts))
    return out


def dedupe_preserve_order(proxies: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for p in proxies:
        if p not in seen:
            seen.add(p)
            out.append(p)
    return out


def check_one(
    proxy_url: str,
    test_url: str,
    timeout: float,
    insecure_ssl: bool,
) -> CheckResult:
    raw = proxy_url
    handlers: list = [
        urllib.request.ProxyHandler({"http": proxy_url, "https": proxy_url}),
    ]
    if insecure_ssl:
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        handlers.append(urllib.request.HTTPSHandler(context=ctx))

    opener = urllib.request.build_opener(*handlers)
    req = urllib.request.Request(test_url, method="GET", headers={"User-Agent": "ProxyChecker/1.0"})
    t0 = time.perf_counter()
    try:
        with opener.open(req, timeout=timeout) as resp:
            resp.read(65536)
        ms = (time.perf_counter() - t0) * 1000
        return CheckResult(raw, True, ms, None)
    except Exception as e:  # noqa: BLE001
        ms = (time.perf_counter() - t0) * 1000
        return CheckResult(raw, False, ms if ms < timeout * 1000 else None, err_to_str(e))


def load_proxies(path: str) -> list[str]:
    out: list[str] = []
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            p = normalize_proxy(line)
            if p:
                out.append(p)
    return out


DEFAULT_CANDIDATES = ("proxies.txt", "list.txt")


def resolve_proxy_file(explicit: str | None) -> str | None:
    if explicit is not None:
        return explicit
    for name in DEFAULT_CANDIDATES:
        p = Path(name)
        if p.is_file():
            return str(p)
    return None


def run_proxy_check(cfg: RunConfig) -> RunReport:
    log: list[str] = []
    report = RunReport(proxy_file=cfg.proxy_file, n_raw=0, n_checked=0, ok_count=0, log_lines=log)

    raw_proxies = load_proxies(cfg.proxy_file)
    n_raw = len(raw_proxies)
    report.n_raw = n_raw
    proxies = dedupe_preserve_order(raw_proxies) if cfg.dedupe else raw_proxies
    if not proxies:
        log.append("No proxies found in file.")
        return report

    total = len(proxies)
    done = 0
    results: list[CheckResult] = []
    with ThreadPoolExecutor(max_workers=max(1, cfg.workers)) as ex:
        futs = {ex.submit(check_one, p, cfg.test_url, cfg.timeout, cfg.insecure): p for p in proxies}
        for fut in as_completed(futs):
            r = fut.result()
            results.append(r)
            done += 1
            if cfg.on_check_progress:
                cfg.on_check_progress(r, done, total)

    results.sort(key=lambda x: (not x.ok, x.ms if x.ms is not None else 1e9))
    report.n_checked = len(results)

    host_geo: dict[str, tuple[str, str]] = {}
    if cfg.do_geo:
        if cfg.on_phase:
            cfg.on_phase("Looking up countries...")
        hosts = [proxy_hostname(r.proxy_raw) for r in results]
        host_geo = build_host_geo_map(hosts, cfg.geo_timeout, cfg.geo_workers)

    def row_meta(proxy_url: str) -> tuple[str, str, str]:
        proto = protocol_label(proxy_url)
        if not cfg.do_geo:
            return ("?", "?", proto)
        cname, ccode = host_geo.get(proxy_hostname(proxy_url), ("?", "?"))
        return (cname, ccode, proto)

    working_lines: list[str] = []
    failed_lines: list[str] = []
    rows: list[DisplayRow] = []

    for r in results:
        hp = host_port_line(r.proxy_raw)
        country, code, proto = row_meta(r.proxy_raw)
        err = (r.error or "")[:500]
        rows.append(
            DisplayRow(
                ok=r.ok,
                proxy=r.proxy_raw,
                host_port=hp,
                ms=r.ms,
                country=country,
                country_code=code,
                protocol=proto,
                error=err,
            )
        )
        if r.ok:
            report.ok_count += 1
            if cfg.plain_out:
                working_lines.append(hp)
            else:
                working_lines.append(f"{hp}\t{country}\t{code}\t{proto}")
        else:
            if cfg.plain_out:
                failed_lines.append(hp)
            else:
                failed_lines.append(f"{hp}\t{country}\t{code}\t{proto}")

    report.rows = rows
    report.working_lines = working_lines
    report.failed_lines = failed_lines

    src = Path(cfg.proxy_file)
    out_ok: str | None = None
    out_bad: str | None = None
    if not cfg.no_write:
        if cfg.save_ok_path or cfg.save_bad_path:
            out_ok = cfg.save_ok_path
            out_bad = cfg.save_bad_path
        elif cfg.auto_save:
            out_ok = str(src.with_name(f"{src.stem}_ok.txt"))
            out_bad = str(src.with_name(f"{src.stem}_bad.txt"))

    if out_ok is not None:
        try:
            with open(out_ok, "w", encoding="utf-8", newline="\n") as wf:
                if working_lines:
                    wf.write("\n".join(working_lines) + "\n")
            report.wrote_ok = out_ok
            log.append(f"Wrote {len(working_lines)} working line(s) to {out_ok}")
        except OSError as e:
            log.append(f"Cannot write {out_ok}: {e}")

    if out_bad is not None:
        try:
            with open(out_bad, "w", encoding="utf-8", newline="\n") as bf:
                if failed_lines:
                    bf.write("\n".join(failed_lines) + "\n")
            report.wrote_bad = out_bad
            log.append(f"Wrote {len(failed_lines)} failed line(s) to {out_bad}")
        except OSError as e:
            log.append(f"Cannot write {out_bad}: {e}")

    sum_extra = ""
    if cfg.dedupe and n_raw != len(proxies):
        sum_extra = f" ({n_raw} lines in file, {len(proxies)} unique)"
    log.append(f"Summary: {report.ok_count}/{len(results)} working{sum_extra}")
    if cfg.insecure:
        log.append("Note: insecure SSL was used.")
    if cfg.do_geo:
        log.append("Country is for the proxy server IP (ipwho.is).")
    return report


def main(argv: Iterable[str]) -> int:
    ap = argparse.ArgumentParser(description="Check HTTP/HTTPS proxies (Python 3, stdlib).")
    ap.add_argument("-f", "--file", default=None, help="Proxy list file")
    ap.add_argument("-u", "--url", default="https://httpbin.org/ip", help="Test URL")
    ap.add_argument("-t", "--timeout", type=float, default=15.0)
    ap.add_argument("-w", "--workers", type=int, default=25)
    ap.add_argument("--no-dedupe", action="store_true")
    ap.add_argument("--insecure", action="store_true")
    ap.add_argument("-o", "--out", default=None)
    ap.add_argument("--fail-out", default=None)
    ap.add_argument("--no-split-files", action="store_true")
    ap.add_argument("--no-geo", action="store_true")
    ap.add_argument("--geo-timeout", type=float, default=6.0)
    ap.add_argument("--geo-workers", type=int, default=12)
    ap.add_argument("--plain-out", action="store_true")
    args = ap.parse_args(list(argv))

    proxy_file = resolve_proxy_file(args.file)
    if proxy_file is None:
        print(
            "No -f/--file and no ./proxies.txt or ./list.txt found.\n"
            "  py3 proxy_checker.py -f your_list.txt",
            file=sys.stderr,
        )
        return 1

    no_write = args.no_split_files and args.out is None and args.fail_out is None
    if no_write:
        auto_save = False
        save_ok: str | None = None
        save_bad: str | None = None
    elif args.out is None and args.fail_out is None:
        auto_save = True
        save_ok = None
        save_bad = None
    else:
        auto_save = False
        save_ok = args.out
        save_bad = args.fail_out

    cfg = RunConfig(
        proxy_file=proxy_file,
        test_url=args.url,
        timeout=args.timeout,
        workers=args.workers,
        dedupe=not args.no_dedupe,
        insecure=args.insecure,
        do_geo=not args.no_geo,
        geo_timeout=args.geo_timeout,
        geo_workers=args.geo_workers,
        plain_out=args.plain_out,
        auto_save=auto_save,
        save_ok_path=save_ok,
        save_bad_path=save_bad,
        no_write=no_write,
    )

    report = run_proxy_check(cfg)

    for row in report.rows:
        if row.ok:
            if cfg.do_geo:
                print(f"OK   {row.proxy}  {row.country}  {row.country_code}  {row.protocol}  {row.ms:.0f} ms")
            else:
                print(f"OK   {row.proxy}  {row.protocol}  {row.ms:.0f} ms")
        else:
            if cfg.do_geo:
                print(f"FAIL {row.proxy}  {row.country}  {row.country_code}  {row.protocol}  {row.error}")
            else:
                print(f"FAIL {row.proxy}  {row.protocol}  {row.error}")

    for line in report.log_lines:
        print(line, file=sys.stderr)

    return 0 if report.ok_count else 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
