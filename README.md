# AI didn't leak your data. Your permissions did.

A small, vendor-agnostic demo. An AI assistant finds a salary file that everyone could open by mistake. You fix the access, ask again, and the answer is gone.

Everything here is fictional. It runs offline and needs only Python 3.8 or later.

Ready to fix your own files? Use the [30-day checklist](CHECKLIST.md).

## Run the demo

| Step | Command | What happens |
|---|---|---|
| 1 | `python demo.py reset` | Starts fresh |
| 2 | `python demo.py ask sam "What do managers here earn?"` | Sam, in sales, sees the salary bands |
| 3 | `python demo.py log` | Shows that 14 people opened it before Sam |
| 4 | `python demo.py audit` | Finds three overshared files |
| 5 | `python demo.py ask sam "What is the kiosk password?"` | Shows what an attacker with Sam's login could find |
| 6 | `python demo.py label hr-salary-bands.txt` | A restricted label blocks access through "everyone" |
| 7 | `python demo.py fix hr-salary-bands.txt` | Removes the cause |
| 8 | `python demo.py ask sam "What do managers here earn?"` | Sam no longer gets the file |
| 9 | `python demo.py ask priya "What do managers here earn?"` | Priya, in HR, still does |

On a Mac, type `python3` instead of `python`.

## Use the presenter screen

`python web.py` opens the same demo in your browser, in large type. Press the right arrow, the space bar or a presentation clicker to move through the nine steps. The last one shows which files still need fixing. Click any file to read it, see who can open it and how it was shared.

It works offline, and only your computer can reach it. Refreshing the page starts the demo over.

## Use the command shell

`python shell.py` runs the same nine steps in a terminal window, with no browser. Press the right arrow, space, Enter or a presentation clicker to move on. Press `a` to ask your own question, `o` to open the file, `r` to start over and `q` to quit.

## Add a local AI model

The demo works without a model by showing the passage it found. To have a model write the answer, install [Ollama](https://ollama.com), download a model once with `ollama pull llama3.2`, then add `--ai` to any `ask` command. To use a different model, set `DEMO_MODEL`. The presenter screen and shell version find the model on their own and keep it loaded.

## What each part stands for

| Here | In your organization |
|---|---|
| `files/` | Any file-sharing system |
| `access.csv` | Any permissions system |
| `may_use()` in `demo.py` | The access check before content reaches the model |
| `details.csv` | File owners and sharing history |
| `log.txt` | Any monitoring tool. `log-start.txt` holds a month of made-up history |

The company, Sunset Stoop Outfitters, has 240 made-up employees. Sam and Priya are two of them.

This is a teaching demo, not a security product. The search and audit use simple word matching and will miss things in real data.
