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
PEOPLE = {"sam": {"everyone", "sales"}, "priya": {"everyone", "hr"}}
SENSITIVE = {"pay": r"\bsalar(y|ies)\b", "health": r"\bmedical leave\b", "credentials": r"\bpassword:"}
STOP = set("a an and are at do does for here how i in is it me my of on our the to we what when where who with much many".split())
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


def read(name):
    return (FILES / name).read_text(encoding="utf-8")


def words(text):
    out = []
    for w in re.findall(r"[a-z]+", text.lower()):
        if w not in STOP:
            out.append(w[:-1] if w.endswith("s") and len(w) > 3 else w)
    return out


def may_use(person, a):
    """The access check. It runs BEFORE any text reaches the AI model."""
    groups = PEOPLE[person] & a["groups"]
    if a["label"] == "restricted":
        groups -= {"everyone"}  # a label is a safety net: "everyone" isn't enough
    return bool(groups)


def search(person, question, access):
    allowed = [n for n, a in access.items() if may_use(person, a)]
    docs = {n: Counter(words(read(n))) for n in allowed}
    q, best = set(words(question)), (0, None)
    for name, c in docs.items():
        score = sum((1 + math.log(c[w])) * math.log(1 + len(docs) / sum(w in d for d in docs.values())) for w in q if w in c)
        if score > best[0]:
            best = (score, name)
    return best[1] if best[0] >= 2.5 else None


def kinds(name):
    return [k for k, p in SENSITIVE.items() if re.search(p, read(name), re.I)]


def write_log(line):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S}  {line}\n")


def ask_model(question, text):
    prompt = f"Answer in one or two sentences, using only this document.\n\nDocument:\n{text}\n\nQuestion: {question}"
    body = json.dumps({"model": MODEL, "prompt": prompt, "stream": False, "options": {"temperature": 0}}).encode()
    req = urllib.request.Request(AI_URL, body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)["response"].strip()


def ask(person, question, use_ai):
    access = load_access()
    name = search(person, question, access)
    print(f"\n{person.title()} asks: {question}\n")
    if not name:
        print("Assistant: I couldn't find anything about that in the files you can open.\n")
        write_log(f"person={person} file=none")
        return
    answer = read(name)
    if use_ai:
        try:
            answer = ask_model(question, answer)
        except Exception as e:
            print(f"(Local model unavailable: {e}. Showing the file instead.)\n")
    print(f"Assistant: {answer.strip()}\n\nSource: {name}\n")
    found = kinds(name)
    own = PEOPLE[person] & access[name]["groups"] - {"everyone"}
    alert = f"  ALERT sensitive={','.join(found)} reached through 'everyone'" if found and not own else ""
    write_log(f"person={person} file={name}{alert}")


def audit():
    print("\nSensitive files that everyone can open:\n")
    hits = [(n, kinds(n)) for n, a in sorted(load_access().items()) if "everyone" in a["groups"] and kinds(n)]
    for n, k in hits:
        print(f"  {n:32} {', '.join(k)}")
    print("  None found." if not hits else f"\n{len(hits)} of {len(list(FILES.glob('*.txt')))} files need attention.")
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
    if cmd == "ask" and len(args) == 3 and args[1].lower() in PEOPLE:
        ask(args[1].lower(), args[2], "--ai" in sys.argv)
    elif cmd == "audit":
        audit()
    elif cmd in ("label", "fix") and len(args) == 2:
        change(cmd, args[1])
    elif cmd == "log":
        print("\n" + (LOG.read_text(encoding="utf-8") if LOG.exists() else "The log is empty.\n"))
    elif cmd == "reset":
        ACCESS.write_text(START.read_text(encoding="utf-8"), encoding="utf-8")
        LOG.unlink(missing_ok=True)
        print("\nReset. The demo is back to the start.\n")
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
