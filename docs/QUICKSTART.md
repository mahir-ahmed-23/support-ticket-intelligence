# Run Support Desk

Use Python 3.12 and an internet connection to install dependencies. The app and model run locally.

```bash
git clone https://github.com/mahir-ahmed-23/support-ticket-intelligence.git
cd support-ticket-intelligence
```

## macOS and Linux

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python run.py
```

## Windows PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run.py
```

## Start a session

Open [Support Desk](http://127.0.0.1:8501) or the [API explorer](http://127.0.0.1:8000/docs). Press **Ctrl+C** in the terminal to stop both services.

## Demo accounts

All accounts use `LearnDesk!2026`. Use fictional requests only. Keep both services on localhost.

| Username | Role | Scope |
| --- | --- | --- |
| `maya.requester` | Requester | Own requests |
| `jules.requester` | Requester | Own requests |
| `alex.agent` | Agent | Rendering team |
| `riley.agent` | Agent | Connectivity team |
| `casey.agent` | Agent | Runtime team |
| `taylor.agent` | Agent | Media team |
| `sam.supervisor` | Supervisor | Full queue and assignment decisions |

## Follow a ticket

1. Sign in as `maya.requester` and submit **Settings overlap on narrow screens** with normal priority. Enter “At 400 pixels wide, the settings menu covers the Save button.”
2. Sign in as `sam.supervisor` and open the new ticket. Choose **Layout**, verify the **Rendering** team, assign Alex and set **Triaged**.
3. Sign in as `alex.agent`. Move the ticket to **In Progress**, add a public comment and resolve it with a reason.
4. Return as Maya to check the reply and ticket history.

## Local settings

The database persists in `data/supportdesk.db`. Set `SUPPORTDESK_DB` to a new file before starting a fresh demo. To change ports, append `--api-port 8001 --ui-port 8502` to the launch command.
