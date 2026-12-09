# Five-minute project demonstration

Use only the seeded demonstration accounts and fictional tickets. Start the application with the root README instructions. The shared local demo password is `LearnDesk!2026`; these accounts are for the local portfolio environment.

| Account | Role |
| --- | --- |
| `maya.requester` | Requester |
| `alex.agent` | Support agent |
| `sam.supervisor` | Supervisor |

Use the model card's actual supported labels.

## 0:00–0:30 — Explain the problem

"This is a portfolio service desk for a fictional software support team. It records requests, supports human-reviewed routing, preserves changes, and measures the queue. A text classifier suggests categories. I evaluated the classifier separately from the synthetic operational examples."

## 0:30–1:30 — Submit a request

Sign in as `maya.requester`. Submit:

- Title: `Page layout overlaps after resizing the window`
- Description: `When I make the application window narrower, the navigation overlaps the page content. I can reproduce it by resizing the window and opening the settings screen.`
- Priority: `Normal`

Record the ticket number and inspect the actual recommendation. An uncertain result demonstrates manual review; do not promise a particular category or score.

Explain: "The screen sends the request to the API. The backend validates and saves it. The recommendation does not confirm the assignment."

## 1:30–2:45 — Review and progress the ticket

Sign out and sign in as `sam.supervisor`. Find the ticket, inspect its text and suggestion, choose an appropriate supported category/team, and move it to Triaged. Explain any correction with a reason. Open the history.

Progress the ticket to In Progress, add a short work note, and resolve it with a clear explanation. Reopen it with a reason such as: `Requester reproduced the problem at another window width.`

Explain: "Status changes are controlled. Reopening requires a reason, and the history preserves what happened."

## 2:45–3:30 — Explain the system design

Show the architecture/API documentation. Explain one permission restriction and stale-edit conflict. Cite the actual validation evidence.

## 3:30–4:15 — Show one operational insight

Open Insights. Explain one metric, its scope, and its synthetic-data label. Describe a possible management action without claiming real savings.

## 4:15–5:00 — Show model evidence and limitations

Compare actual baseline/model results and discuss one error. Explain submission-time inputs. If artefacts are unavailable, show the fallback honestly.

Close with the development context: "This is an AI-assisted portfolio project. The repository documents its requirements, implementation, evaluation and checks." Then describe the parts you personally reviewed, studied or changed, using only claims that reflect your actual work.

## Before sharing

Use fictional identities and appropriate sample data. Keep unrelated files/tabs out of the recording. Include screenshots and the README for reviewers who will not run the app.
