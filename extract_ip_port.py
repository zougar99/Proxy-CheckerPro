"""Extract ipv4:port from pasted proxy URLs (any scheme)."""
import re
import sys

PAT = re.compile(r"\b(\d{1,3}(?:\.\d{1,3}){3}:\d+)\b")


def main() -> None:
    if len(sys.argv) > 1:
        with open(sys.argv[1], encoding="utf-8", errors="replace") as f:
            text = f.read()
    else:
        text = sys.stdin.read()
    lines = [m.group(1) for m in PAT.finditer(text)]
    sys.stdout.write("\n".join(lines) + ("\n" if lines else ""))


if __name__ == "__main__":
    main()