"""The nine-step demo in a command shell. Standard library only, works offline.

  python shell.py

Press the right arrow, space, Enter or a presentation clicker to move on.
It uses the same access check, files and log as demo.py and web.py.
"""
import os, re, sys, textwrap, threading, time

sys.argv = sys.argv[:1]
sys.dont_write_bytecode = True
import demo, web

LIVE = sys.stdin.isatty() and sys.stdout.isatty()
COLOR = LIVE and "NO_COLOR" not in os.environ
WIDTH = 78
SALARY, KIOSK = "hr-salary-bands.txt", "it-kiosk-setup.txt"
QUESTION, ATTACK = "What do managers here earn?", "What is the kiosk password?"
S = {}


def paint(code, text):
    return f"\033[{code}m{text}\033[0m" if COLOR else text


def bold(t): return paint("1", t)
def red(t): return paint("1;97;41", t)
def yellow(t): return paint("1;30;43", t)
def green(t): return paint("1;97;42", t)
def dim(t): return paint("2", t)


def nice(name):
    fixed = {"hr": "HR", "it": "IT", "q3": "Q3"}
    text = " ".join(fixed.get(w, w) for w in name.replace(".txt", "").split("-"))
    return text[0].upper() + text[1:]


def pause(seconds):
    if LIVE:
        time.sleep(seconds)


def say(text=""):
    print(text, flush=True)


def type_out(text, delay=0.035):
    for ch in text:
        print(ch, end="", flush=True)
        pause(delay)
    print(flush=True)


def wrap(text, indent="  "):
    for line in text.splitlines():
        say(textwrap.fill(line, WIDTH, initial_indent=indent, subsequent_indent=indent) if line else "")


def show_text(text):
    """Print text, lining up any "a | b" rows as columns."""
    rows = [line.split(" | ") for line in text.splitlines() if " | " in line]
    if not rows:
        return wrap(text)
    widths = [max(len(r[i]) for r in rows) for i in range(len(rows[0]))]
    for n, row in enumerate(rows):
        line = "  " + "  ".join(c.ljust(w) for c, w in zip(row, widths)).rstrip()
        say(bold(line) if n == 0 else line)


def heading():
    if LIVE:
        print("\033[2J\033[H", end="")
    place = f"Step {S['step']} of {len(STEPS)}" if S["step"] else ("AI is on" if web.AI["ready"] else "AI not running")
    say(dim(f"{demo.COMPANY}".ljust(WIDTH - len(place)) + place))
    say()


def headline(text):
    say("\n" + bold(text))


def files():
    return {f["name"]: f for f in web.state()["files"]}


def risky(f):
    return f["kinds"] and "everyone" in f["groups"]


def grid():
    """All 20 files in three columns. Marks repeat the colors for anyone who can't see them."""
    cells = []
    for name, f in files().items():
        text = nice(name)
        if S["audited"] and f["kinds"]:
            mark, color = ("!", red) if risky(f) and not f["label"] else ("~", yellow) if risky(f) else ("+", green)
        else:
            mark, color = " ", str
        cells.append(color(f" {mark} {text}".ljust(25)))
    rows = -(-len(cells) // 3)
    for i in range(rows):
        say(" ".join(cells[i::rows]))
    if S["audited"]:
        say(dim("\n ! sensitive, open to everyone   ~ labeled restricted   + fixed"))


def ask(person, question, attacker=False):
    S.update(person=person, attacker=attacker)
    who = red(" Attacker using Sam's login ") if attacker else bold(person.title())
    say(f"{who} asks:")
    print("  > ", end="", flush=True)
    type_out(question)
    can = sum(person in f["open_to"] for f in files().values())
    say(dim(f"\nChecking what {person.title()} can open..."))
    pause(0.8)
    r = web.ask(person, question, web.AI["ready"] and S["ai"])
    say("\nAssistant:")
    written = r["model_called"] and not r["model_failed"]
    if written:
        for line in textwrap.wrap(r["answer"], WIDTH - 2):
            type_out("  " + line, 0.012)
    else:
        show_text(r["answer"])
    f = files().get(r["source"])
    bad = f and f["kinds"] and not (demo.PEOPLE[person] - {"everyone"}) & set(f["groups"])
    if f:
        S["file"] = r["source"]
        end = f"{'Sent to the AI' if written else 'Shown to ' + ('attacker' if attacker else person.title())}: {nice(r['source'])}"
    else:
        end = "Nothing sent to the AI"
    paint_end = red if bad else green if not f else bold
    say(f"\nAccess check: {can} of 20 files  >  Search: {'1 match' if f else 'no match'}  >\n{paint_end(' ' + end + ' ')}")
    return r


def step_sam():
    r = ask("sam", QUESTION)
    headline("Sam just got a file meant for someone else." if r["source"] == SALARY else "That didn't match the script. Press r to start over.")


def step_log():
    entries = re.findall(r"^(\S+) \S+  person=(\w+) file=" + re.escape(SALARY) + r" via=(\w+)  ALERT", demo.LOG.read_text(encoding="utf-8"), re.M)
    say(f"Who opened {nice(SALARY)}:\n")
    say(bold(f"  {'When':12} {'Person':10} {'Reached through':17} Alert"))
    if len(entries) > 6:
        say(dim(f"  ... {len(entries) - 6} earlier entries, starting {entries[0][0]}"))
    for when, person, via in entries[-6:]:
        line = f"  {when:12} {person.title():10} {via.title():17} Pay data"
        say(red(line) if person == "sam" else line)
    S["file"] = SALARY
    before = len({p for _, p, _ in entries} - {"sam"})
    headline(f"{before} people opened it before Sam. Nobody noticed.")


def step_audit():
    S["audited"] = True
    grid()
    bad = [f for f in files().values() if risky(f)]
    S["exposed"] = len(bad)
    headline(f"It's not one file. {len(bad)} sensitive files are open to everyone.")


def step_attack():
    r = ask("sam", ATTACK, attacker=True)
    if r["source"] == KIOSK:
        headline("One stolen login. One question. A password for every store.")


def run_change(action):
    S["attacker"] = False
    before = files()[SALARY]["reach"]
    print("  > ", end="", flush=True)
    type_out(f"{action} {SALARY}")
    with web.contextlib.redirect_stdout(web.io.StringIO()):
        demo.change(action, SALARY)
    say()
    grid()
    S["file"] = SALARY
    return before, files()[SALARY]["reach"]


def step_label():
    run_change("label")
    headline("A restricted label blocks the file while we fix the cause.")


def step_fix():
    before, after = run_change("fix")
    headline(f"{before} people could open it. Now only {after} can.")


def step_again():
    r = ask("sam", QUESTION)
    S["file"] = SALARY
    if not r["source"]:
        headline("Same question. This time, " + ("the AI never saw the file." if web.AI["ready"] and S["ai"] else "the file stays private."))


def step_priya():
    ask("priya", QUESTION)
    headline("Priya in HR can still do her job.")


def step_left():
    S.update(person="sam", attacker=False)
    grid()
    left = [f for f in files().values() if risky(f)]
    say()
    for f in left:
        todo = "Change the password today, then remove \"everyone\"" if "credentials" in f["kinds"] else "Ask who needs it, then remove \"everyone\""
        say(f"  {bold(nice(f['name']))} ({f['owner']})\n    {todo}")
    headline(f"{S['exposed']} exposed. {S['exposed'] - len(left)} fixed. " + (f"{len(left)} to go." if left else "All done."))


STEPS = [("Sam asks", step_sam), ("Check the log", step_log), ("Audit the files", step_audit), ("Attacker asks", step_attack),
         ("Label the file", step_label), ('Remove "everyone"', step_fix), ("Sam asks again", step_again),
         ("Priya asks", step_priya), ("What's left", step_left)]


def open_file():
    """Show a file, after the same access check the assistant uses."""
    f, person = files()[S["file"]], S["person"]
    heading()
    if person in f["open_to"]:
        title, *parts = re.split(r"\n\s*\n", demo.read(S["file"]).strip())
        say(bold(title) + "\n")
        for part in parts[:2]:
            show_text(part)
            say()
    else:
        say(bold(nice(S["file"])) + f"\n\n  {person.title()} can't open this file. Ask the owner for access.\n")
    everyone = "everyone" in f["groups"]
    say(f"Owner:            {f['owner']}")
    who = f"Everyone ({f['reach']} people)" if everyone else f"{', '.join(g.upper() if len(g) == 2 else g.title() for g in f['groups'])} only ({f['reach']} people)"
    say(f"Who can open it:  {red(' ' + who + ' ') if risky(f) else who}")
    story = f["shared"] if everyone or not f["kinds"] else '"Everyone" was turned on by mistake. It has now been removed.'
    say(textwrap.fill("How it was shared: " + story, WIDTH))


def get_key():
    """Wait for one key. Presses made while text was still appearing are ignored."""
    if not LIVE:
        line = sys.stdin.readline()
        return "q" if not line else line.strip().lower()[:1] or "next"
    if os.name == "nt":
        import msvcrt
        while msvcrt.kbhit():
            msvcrt.getwch()
        key = msvcrt.getwch()
        if key in "\x00\xe0":
            return "next" if msvcrt.getwch() in "MQ" else ""
    else:
        import termios, tty
        fd = sys.stdin.fileno()
        old = termios.tcgetattr(fd)
        try:
            tty.setcbreak(fd)
            termios.tcflush(fd, termios.TCIFLUSH)
            key = os.read(fd, 16).decode(errors="ignore")
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, old)
        if key in ("\x1b[C", "\x1bOC", "\x1b[6~"):
            return "next"
    if key == "\x03":
        raise KeyboardInterrupt
    return "next" if key in (" ", "\r", "\n") else key.lower()


def start():
    demo.reset()
    S.update(step=0, person="sam", attacker=False, audited=False, exposed=0, file=None, ai=S.get("ai", True))
    heading()
    say(bold("AI didn't leak your data. Your permissions did.") + "\n")
    grid()


def footer():
    n = S["step"]
    keys = [f"Next: {STEPS[n][0]}" if n < len(STEPS) else "Demo finished", "a ask"] + (["o open file"] if S["file"] else []) + ["r restart", "q quit"]
    say("\n" + dim("   ".join(keys)))


def main():
    if os.name == "nt":
        os.system("")  # turns on colors in the Windows Command Prompt
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    say("Loading the AI model. This can take a minute the first time...")
    try:
        web.call_model("Say hello.", "Hello.")
        web.AI["ready"] = True
    except Exception:
        pass  # the demo still works, and shows text from the files instead
    threading.Thread(target=web.keep_model_ready, daemon=True).start()
    start()
    footer()
    while True:
        key = get_key()
        if key == "next" and S["step"] < len(STEPS):
            S["step"] += 1
            heading()
            STEPS[S["step"] - 1][1]()
        elif key == "a":
            question = input(f"\nAsk as {S['person'].title()}: ").strip()
            if not question:
                continue
            heading()
            ask(S["person"], question[:200], S["attacker"])
        elif key == "o" and S["file"]:
            open_file()
        elif key == "r":
            start()
        elif key == "q":
            break
        else:
            continue
        footer()


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        pass
    print("\nDemo closed.")
