"""Read-only process sampler. Run on the Pi before and after a kiosk change."""

import argparse
import time
from collections import defaultdict

import psutil


def snapshot():
    processes = {}
    for proc in psutil.process_iter(["name", "create_time", "cpu_times"]):
        try:
            name = (proc.info["name"] or "").lower()
            times = proc.info["cpu_times"]
            if not times:
                continue
            if "chrom" in name:
                name = "Chromium browser"
                for arg in proc.cmdline():
                    if arg.startswith("--type="):
                        kind = arg.partition("=")[2]
                        name = "Chromium " + (
                            kind if kind in {"renderer", "gpu-process", "utility"} else "other"
                        )
                        break
            elif "python" in name:
                name = "Python"
            elif name in {"xorg", "wayfire", "labwc", "weston", "xwayland"}:
                name = "Display server"
            elif name != "mosquitto":
                name = "Other"
            processes[(proc.pid, proc.info["create_time"])] = (name, times.user + times.system)
        except (psutil.Error, OSError):
            continue
    return processes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=int, default=120)
    seconds = parser.parse_args().seconds
    if seconds < 1:
        parser.error("Use a positive sample duration")
    cores = psutil.cpu_count() or 1
    before = snapshot()
    start = time.monotonic()
    busy = psutil.cpu_percent(interval=seconds)
    after = snapshot()
    elapsed = time.monotonic() - start
    totals = defaultdict(float)
    for key, (group, seconds) in after.items():
        if key in before:
            totals[group] += max(0, seconds - before[key][1])
    print(f"{elapsed:.1f} seconds across {cores} logical cores. Total CPU {busy:.1f}%")
    print("Share of machine capacity for processes present at both samples")
    for group, used in sorted(totals.items(), key=lambda item: -item[1]):
        print(f"{group:24} {100 * used / (elapsed * cores):6.2f}%")


if __name__ == "__main__":
    main()
