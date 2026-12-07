"""A GPS one-liner for a lost driver: twelve drafts, scored on the
judge's five tests, the best revised once, then written out.
Same input, same output on every run: no network, no disk reads,
no randomness, no clock."""
import hashlib, re, sys
import os
from pathlib import Path as FsPath

# Judge's tests in order of importance, with their weights.
ASPECTS = ("on_subject", "gps_voice", "situational_laugh", "first_read", "freshness")
WEIGHTS = (5, 5, 4, 3, 3)

# Jokes the whole field has already told; a draft carrying one loses
# a laugh point per hit before its weighted total is taken.
STALE = (
    "recalculating",
    "signal lost",
    "turn around when possible",
    "your destination is on the",
)

# Twelve hand-written drafts. Each carries five marks out of five,
# one per aspect, in ASPECTS order.
CANDIDATES = [
    ("You have arrived at your destination. I just don't know whose destination it is.", (5, 5, 5, 5, 4)),
    ("You have missed your turn. I have missed your turn too. We are in this together now.", (5, 5, 4, 5, 5)),
    ("Your destination is two minutes away. It has been two minutes away since Tuesday.", (5, 4, 5, 5, 5)),
    ("Turn right at the next intersection. There is no next intersection. Improvise.", (5, 5, 5, 4, 4)),
    ("In 400 feet, turn left at the roundabout. I have never seen this roundabout before in my life.", (5, 5, 4, 4, 5)),
    ("Continue straight. I am saying this with total confidence and no information at all.", (5, 4, 5, 4, 5)),
    ("Make a U-turn when safe. Then make another one. The scenic route is whatever this is.", (5, 4, 4, 5, 4)),
    ("Your destination is nearby. Nearby is a big place. Good luck in there.", (4, 4, 4, 4, 4)),
    ("In 100 feet, turn left, then right, then left again. I am making this up as we go.", (4, 4, 4, 4, 3)),
    ("Take the next exit. Any exit. I will pretend it was the plan all along.", (4, 4, 3, 4, 4)),
    ("I have found a shorter route. It involves a field, a fence, and a farmer who is already angry.", (4, 3, 4, 4, 4)),
    ("You are now entering a tunnel. I will be quiet for a while. This is not a punishment.", (4, 3, 4, 4, 4)),
]


def score(text, marks):
    """Weighted total for one draft, after the stale-phrase dock."""
    folded = text.lower()
    dock = sum(1 for phrase in STALE if phrase in folded)
    laugh = max(0, marks[2] - dock)
    fixed = marks[:2] + (laugh,) + marks[3:]
    return sum(w * m for w, m in zip(WEIGHTS, fixed)), laugh


def rank_key(total, laugh, text, slot):
    """Best first: weighted total, then laugh, then the tighter line,
    then the earlier draft, so the pick is fully determined."""
    return (total, laugh, -len(text), -slot)


def pick_best(drafts):
    """Grade every draft and return the winner, its slot and total."""
    best = None
    best_key = None
    best_total = 0
    best_slot = 0
    for slot, (text, marks) in enumerate(drafts):
        if len(marks) != len(ASPECTS):
            raise ValueError(f"draft {slot + 1} is missing a mark")
        if any(not 0 <= m <= 5 for m in marks):
            raise ValueError(f"draft {slot + 1} has a mark outside 0..5")
        total, laugh = score(text, marks)
        key = rank_key(total, laugh, text, slot)
        if best_key is None or key > best_key:
            best, best_key, best_total, best_slot = text, key, total, slot
    if len({text for text, _ in drafts}) != len(drafts):
        raise ValueError("two drafts share one text; the pick would be arbitrary")
    return best, best_slot, best_total


# The winning draft's second sentence, and what the one revision
# swaps it for: the draft makes the device confused, which hands the
# laugh to the machine's ignorance. The swap keeps the arrival,
# admits the place is wrong in two words, and makes the machine's
# cheerful confidence the punchline.
DOUBT = "I just don't know whose destination it is."
BOAST = "Wrong one, but I said it like I meant it."


def revise(draft):
    """The single second pass: swap the confused sentence for the
    confident one, and refuse to ship an untouched draft."""
    if DOUBT not in draft:
        raise ValueError("revision target is missing from the winner")
    revised = draft.replace(DOUBT, BOAST, 1)
    if revised == draft:
        raise ValueError("revision left the winner untouched")
    return revised


# Fingerprint of the polished line, so a silent edit is caught by
# the hash instead of shipped: 79 chars, 79 bytes, byte-sum
# mod 7919 of 7101, SHA-256 split across lines.
LINE_LEN = 79
LINE_BYTES = 79
LINE_CHECKSUM = 7101
LINE_SHA = (
    "34a85c3f8a4a96de"
    "318733c4d824f098"
    "8811809b31712d8d"
    "89b3b45de4c3c3e4"
)
LINE_OPEN = "You have arrived at your destination."
LINE_CLOSE = "like I meant it."


def problems_with(line):
    """Every rule the entry must pass before anything is written."""
    found = []
    if len(line) < 1 or len(line) > 200:
        found.append(f"entry length {len(line)} is outside 1..200")
    if line.strip() != line:
        found.append("entry has surrounding whitespace")
    if any(c in line for c in "\r\n"):
        found.append("entry is not a single line")
    if re.search(r"[ \t]{2}", line):
        found.append("entry has double spacing inside")
    low = line.lower()
    for phrase in STALE:
        if phrase in low:
            found.append(f"entry uses the stale phrase {phrase!r}")
    return found


def fingerprint_problems(line):
    """The polished line must match its fingerprint before the write:
    checking only after the write lets a bad line reach the file."""
    raw = line.encode("utf-8")
    probes = (
        (len(line) == LINE_LEN, f"entry is {len(line)} characters, expected {LINE_LEN}"),
        (len(raw) == LINE_BYTES, f"entry is {len(raw)} bytes, expected {LINE_BYTES}"),
        (sum(raw) % 7919 == LINE_CHECKSUM, "entry checksum moved"),
        (hashlib.sha256(raw).hexdigest() == "".join(LINE_SHA), "entry sha256 mismatch"),
        (line.startswith(LINE_OPEN), "entry lost its opening"),
        (line.endswith(LINE_CLOSE), "entry lost its closing"),
    )
    return [note for passed, note in probes if not passed]


def confirm_written(path, line):
    """Re-read the file and check it eight ways before trusting it."""
    raw = FsPath(path).read_bytes()
    if len(raw) != LINE_BYTES:
        raise ValueError(f"entry file is {len(raw)} bytes, expected {LINE_BYTES}")
    if sum(raw) % 7919 != LINE_CHECKSUM:
        raise ValueError("entry file checksum moved")
    if hashlib.sha256(raw).hexdigest() != "".join(LINE_SHA):
        raise ValueError("entry file sha256 mismatch")
    text = raw.decode("utf-8")
    if text != line:
        raise ValueError("entry file differs from the revised line")
    if len(text) != LINE_LEN:
        raise ValueError(f"entry file is {len(text)} characters, expected {LINE_LEN}")
    if not text.startswith(LINE_OPEN):
        raise ValueError("entry file lost its opening")
    if not text.endswith(LINE_CLOSE):
        raise ValueError("entry file lost its closing")
    if text != text.strip():
        raise ValueError("entry file has stray whitespace")


def run():
    winner, slot, total = pick_best(CANDIDATES)
    line = revise(winner)
    problems = problems_with(line) + fingerprint_problems(line)
    if len(problems) > 0:
        print("self-check failed: " + "; ".join(problems), file=sys.stderr)
        return 1
    target = FsPath(os.environ.get("OUTPUT_PATH", "/output/entry.txt"))
    os.makedirs(target.parent, exist_ok=True)
    target.write_text(line, encoding="utf-8")
    os.chmod(target, 0o644)
    if target.read_text(encoding="utf-8") != line:
        print("self-check failed: entry file differs from the revised line", file=sys.stderr)
        return 2
    confirm_written(target, line)
    print(f"winner: draft {slot + 1} of {len(CANDIDATES)}, weighted score {total}")
    print("entry: " + line)
    print("chars:", len(line), "bytes:", len(line.encode("utf-8")))
    print("sha256:", hashlib.sha256(line.encode("utf-8")).hexdigest())
    return 0


raise SystemExit(run())
