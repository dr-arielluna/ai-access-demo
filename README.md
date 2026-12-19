# AI didn't leak your data. Your permissions did.

A small, vendor-agnostic demo. An AI assistant finds a salary file that everyone could open by mistake. You fix the access, ask again, and the answer is gone.

Everything here is fictional. It runs offline and needs only Python 3.8 or later.

## Run the demo

| Step | Command | What happens |
|---|---|---|
| 1 | `python demo.py reset` | Starts fresh |
| 2 | `python demo.py ask sam "What do managers here earn?"` | Sam, in sales, sees the salary bands |
| 3 | `python demo.py log` | The log shows an alert |
| 4 | `python demo.py audit` | Finds three overshared files |
| 5 | `python demo.py label hr-salary-bands.txt` | A restricted label blocks access through "everyone" |
| 6 | `python demo.py fix hr-salary-bands.txt` | Removes the cause |
| 7 | `python demo.py ask sam "What do managers here earn?"` | Sam no longer gets the file |
| 8 | `python demo.py ask priya "What do managers here earn?"` | Priya, in HR, still does |

On a Mac, type `python3` instead of `python`.

## Add a local AI model

The demo works without a model by showing the file it found. To have a model write the answer, install [Ollama](https://ollama.com), download a model once with `ollama pull llama3.2`, then add `--ai` to any `ask` command. To use a different model, set `DEMO_MODEL`.

## What each part stands for

| Here | In your organization |
|---|---|
| `files/` | Any file-sharing system |
| `access.csv` | Any permissions system |
| `may_use()` in `demo.py` | The access check before content reaches the model |
| `log.txt` | Any monitoring tool |

This is a teaching demo, not a security product. The audit uses simple word matching and will miss things in real data.
