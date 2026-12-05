import math
import re
from pathlib import Path

# USD per 1M tokens, paid tier. Verify on Google's pricing page before quoting.
TEXT_IN, AUDIO_IN, TEXT_OUT, AUDIO_OUT = 0.75, 3.00, 4.50, 12.00

log = Path("logs/calls.log").read_text(encoding="utf-8")
calls = log.split("Client connected")[1:]

ttfb = [float(x) for x in re.findall(r"GeminiLiveLLMService#\d+ TTFB: ([\d.]+)s", log)]
kept = sorted(x for x in ttfb if x >= 0.2)  # under 0.2 s looks like a timing artifact

usage = re.findall(
    r"prompt tokens: (\d+), completion tokens: (\d+), "
    r"input audio tokens: (\d+), output audio tokens: (\d+)",
    log,
)
cost = 0.0
for prompt, completion, audio_in, audio_out in (map(int, u) for u in usage):
    cost += (
        (prompt - audio_in) * TEXT_IN
        + audio_in * AUDIO_IN
        + (completion - audio_out) * TEXT_OUT
        + audio_out * AUDIO_OUT
    ) / 1_000_000

# Resolved = a booking change succeeded and there was no handoff
resolved = sum(
    "result_message={'ok': True, 'appointment_id'" in c
    and "Calling function [request_human_handoff" not in c
    for c in calls
)


def percentile(p):
    return kept[math.ceil(p / 100 * len(kept)) - 1]


print(f"Calls: {len(calls)}   Resolved: {resolved}")
if kept:
    print(f"TTFB samples: {len(kept)} (excluded {len(ttfb) - len(kept)} under 0.2 s)")
    print(f"P50: {percentile(50):.2f} s   P95: {percentile(95):.2f} s   Max: {kept[-1]:.2f} s")
print(f"Estimated total cost: ${cost:.4f}")
if resolved:
    print(f"Cost per resolved call: ${cost / resolved:.4f}")