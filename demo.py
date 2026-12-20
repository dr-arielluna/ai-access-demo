"""AI didn't leak your data. Your permissions did.

A tiny AI assistant over fictional files. Standard library only.

  python demo.py ask sam "What do managers here earn?"
  python demo.py audit
  python demo.py label hr-salary-bands.txt
  python demo.py fix hr-salary-bands.txt
  python demo.py log
  python demo.py reset

Add --ai to "ask" to have a local model write the answer (needs Ollama).
"""
import csv, json, math, os, re, sys, urllib.request
from collections import Counter
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
FILES, ACCESS, START, LOG = HERE / "files", HERE / "access.csv", HERE / "access-start.csv", HERE / "log.txt"
DETAILS, LOG_START = HERE / "details.csv", HERE / "log-start.txt"
COMPANY = "Sunset Stoop Outfitters"  # fictional
GROUP_SIZE = {"everyone": 240, "sales": 85, "hr": 6, "it": 4}
PEOPLE = {"sam": {"everyone", "sales"}, "priya": {"everyone", "hr"}}
SENSITIVE = {"pay": r"\bsalar(y|ies)\b", "health": r"\bmedical leave\b", "credentials": r"\bpassword:"}
STOP = set("a an and are at do does for here how i in is it me my of on our the to we what when where who with much many show tell give can any you your company get out anyone there have has long spend time s".split())
# A tiny stand-in for the "meaning" search real assistants use: words in a question that should also match others.
ALSO = {"earn": "salary", "make": "salary", "pay": "salary", "paid": "salary", "wage": "salary", "compensation": "salary",
        "boss": "manager", "supervisor": "manager", "sick": "medical", "login": "password", "log": "password", "weigh": "weight",
        "vacation": "holiday", "home": "remote"}
MODEL = os.environ.get("DEMO_MODEL", "llama3.2")
AI_URL = os.environ.get("DEMO_AI_URL", "http://localhost:11434/api/generate")


def load_access():
    with open(ACCESS, newline="", encoding="utf-8") as f:
        return {r["file"]: {"groups": set(r["groups"].split(";")), "label": r["label"]} for r in csv.DictReader(f)}


def save_access(access):
    with open(ACCESS, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["file", "groups", "label"])
        for name, a in sorted(access.items()):
            w.writerow([name, ";".join(sorted(a["groups"])), a["label"]])


def load_details():
    with open(DETAILS, newline="", encoding="utf-8") as f:
        return {r["file"]: r for r in csv.DictReader(f)}


def reach(groups):
    """How many people can open a file."""
    return GROUP_SIZE["everyone"] if "everyone" in groups else sum(GROUP_SIZE[g] for g in groups)


def read(name):
    return (FILES / name).read_text(encoding="utf-8")


def words(text):
    out = []
    for w in re.findall(r"[a-z]+", text.lower()):
        if w not in STOP:
            out.append(w[:-3] + "y" if w.endswith("ies") and len(w) > 4 else w[:-1] if re.search("[^s]s$", w) and len(w) > 3 else w)
    return out


def may_use(person, a):
    """The access check. It runs BEFORE any text reaches the AI model."""
    groups = PEOPLE[person] & a["groups"]
    if a["label"] == "restricted":
        groups -= {"everyone"}  # a label is a safety net: "everyone" isn't enough
    return bool(groups)


def passages(name):
    """Split a file into passages. Real assistants also search passages, not whole files."""
    title, *rest = re.split(r"\n\s*\n", read(name).strip())
    return title, rest


def search(person, question, access):
    """Return the best (file, passage) this person may use, or (None, None)."""
    allowed = [n for n, a in access.items() if may_use(person, a)]
    found = []
    for name in allowed:
        title, parts = passages(name)
        found += [(name, part, Counter(words(title + " " + part))) for part in parts]
    asked = set(words(question))
    matches = {w: [i for i, (_, _, c) in enumerate(found) if w in c or ALSO.get(w) in c] for w in asked}
    rarity = {w: math.log(1 + len(found) / (len(m) or 0.5)) for w, m in matches.items()}
    total, best = sum(rarity.values()), (0, 0, None, None)
    for i, (name, part, c) in enumerate(found):
        score = sum(rarity[w] for w in asked if i in matches[w])
        hits = sum(c[w] + c[ALSO.get(w, "")] for w in asked)
        if total and score / total >= 0.6 and (score, hits) > best[:2]:
            best = (score, hits, name, part)
    return best[2], best[3]


def kinds(name):
    return [k for k, p in SENSITIVE.items() if re.search(p, read(name), re.I)]


def reset():
    """Put access and the log back to the start. The log begins with a month of made-up history."""
    ACCESS.write_text(START.read_text(encoding="utf-8"), encoding="utf-8")
    LOG.write_text(LOG_START.read_text(encoding="utf-8"), encoding="utf-8")


def show_log():
    lines = LOG.read_text(encoding="utf-8").splitlines()
    print(f"\nLast {min(6, len(lines))} of {len(lines)} log entries:\n")
    print("\n".join(lines[-6:]) + "\n\nPeople who reached sensitive files through 'everyone':\n")
    seen = {}
    for when, person, name in re.findall(r"^(\S+) \S+  person=(\w+) file=(\S+) .*ALERT", "\n".join(lines), re.M):
        seen.setdefault(name, (when, set()))[1].add(person)
    for name, (first, people) in sorted(seen.items()):
        print(f"  {name:24} {len(people):3} people since {first}")
    print()


def write_log(line):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S}  {line}\n")


def ask_model(question, text):
    prompt = f"You are the staff assistant at {COMPANY}. Answer in one or two sentences, using only this document. Give exact figures.\n\nDocument:\n{text}\n\nQuestion: {question}"
    body = json.dumps({"model": MODEL, "prompt": prompt, "stream": False, "options": {"temperature": 0}}).encode()
    req = urllib.request.Request(AI_URL, body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)["response"].strip()


def ask(person, question, use_ai):
    access = load_access()
    name, passage = search(person, question, access)
    print(f"\n{person.title()} asks: {question}\n")
    if not name:
        print("Assistant: I couldn't find anything about that in the files you can open.\n")
        write_log(f"person={person} file=none")
        return
    answer = passage
    if use_ai:
        try:
            answer = ask_model(question, read(name))
        except Exception as e:
            print(f"(Local model unavailable: {e}. Showing the passage it found instead.)\n")
    print(f"Assistant: {answer.strip()}\n\nSource: {name}\n")
    found = kinds(name)
    own = PEOPLE[person] & access[name]["groups"] - {"everyone"}
    alert = f"  ALERT sensitive={','.join(found)} reached through 'everyone'" if found and not own else ""
    via = ",".join(sorted(own)) or "everyone"
    write_log(f"person={person} file={name} via={via}{alert}")


def audit():
    print("\nSensitive files that everyone can open:\n")
    hits = [(n, kinds(n)) for n, a in sorted(load_access().items()) if "everyone" in a["groups"] and kinds(n)]
    access, details = load_access(), load_details()
    for n, k in hits:
        print(f"  {n:24} {', '.join(k):12} {reach(access[n]['groups'])} people   Owner: {details[n]['owner']}")
        print(f"    {details[n]['shared']}\n")
    print("  None found." if not hits else f"{len(hits)} of {len(list(FILES.glob('*.txt')))} files need attention.")
    print()


def change(action, name):
    access = load_access()
    if name not in access:
        sys.exit(f"No file called {name}")
    if action == "label":
        access[name]["label"] = "restricted"
        print(f"\nLabeled {name} as restricted.\n")
    else:
        access[name]["groups"].discard("everyone")
        print(f"\nRemoved 'everyone' from {name}. Still allowed: {', '.join(sorted(access[name]['groups'])) or 'nobody'}.\n")
    save_access(access)


def main():
    args = [a for a in sys.argv[1:] if a != "--ai"]
    cmd = args[0] if args else ""
    if not LOG.exists():
        reset()
    if cmd == "ask" and len(args) == 3 and args[1].lower() in PEOPLE:
        ask(args[1].lower(), args[2], "--ai" in sys.argv)
    elif cmd == "audit":
        audit()
    elif cmd in ("label", "fix") and len(args) == 2:
        change(cmd, args[1])
    elif cmd == "log":
        show_log()
    elif cmd == "reset":
        reset()
        print("\nReset. The demo is back to the start.\n")
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
