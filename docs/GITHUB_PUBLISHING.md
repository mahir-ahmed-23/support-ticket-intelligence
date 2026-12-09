# GitHub publication and future copies

The project is published publicly at [mahir-ahmed-23/support-ticket-intelligence](https://github.com/mahir-ahmed-23/support-ticket-intelligence). Its initial release passed all three operating-system CI jobs; the [validation record](VALIDATION.md) links the exact commit and run. Publishing the repository shares the files; it does not host the working Python application.

Repository name: **support-ticket-intelligence**.

Description: **A local support desk with human-reviewed text classification, permission-controlled workflows, SQL analytics and reproducible evaluation.**

Topics: `python`, `fastapi`, `streamlit`, `sqlite`, `scikit-learn`, `data-analysis`, `business-analysis`, `portfolio-project`.

For the existing project, clone the repository and follow its README. The instructions below are retained for publishing a separate copy from a release ZIP; the original publication is already complete.

## 1. Use the project folder as the repository root

Extract the release ZIP. Open the inner `support-ticket-system` folder—the folder containing `README.md`, `app.py` and `run.py`. The repository should show those files directly at its top level. Do not upload only the ZIP, or an extra outer folder containing the ZIP.

Keep `docs`, `tests`, `scripts`, `supportdesk`, `artifacts` and any supplied repository configuration together. Preserve dotfiles such as `.gitignore` and `.github` when present. They may be hidden by a file manager.

The release includes the small model and evaluation artefacts needed for the offline demonstration. It excludes local databases, raw issue text, `.venv`, temporary sessions and caches. Keep these exclusions when making later commits. The intentionally documented demo accounts are fictional; do not add personal passwords, tokens or real support data.

## 2. Run the project and checks

Follow `README.md` to install the pinned dependencies and run the app. Then use the virtual-environment Python for:

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
python scripts/reproduce_evaluation.py
```

These commands assume the project environment is activated. Without activation, replace `python` with `.venv/bin/python` on macOS/Linux or `.\.venv\Scripts\python.exe` in Windows PowerShell.

Review the [validation evidence](VALIDATION.md), [source notes](SOURCE_NOTES.md) and [case study](CASE_STUDY.md). Keep the synthetic-data labels and limitations in the public README and demonstration.

## 3. Create and push a new repository

Use the GitHub account that should own the project. Create an **empty** repository with the chosen name and visibility. For a new Git push, leave GitHub's optional README, licence and gitignore templates unselected because this project already supplies those files. GitHub documents this import approach in [Creating a new repository](https://docs.github.com/en/repositories/creating-and-managing-repositories/creating-a-new-repository).

For a public portfolio, Public makes the source visible to hiring managers without an invitation. Choose that visibility deliberately; local demo hosting remains separate.

From the extracted project directory, initialise Git only if it is not already a repository:

```bash
git init -b main
git add .
git status --short
git diff --cached --stat
```

Before committing, inspect the staged list. It should contain project files and intended documentation/artefacts, not `data/`, a virtual environment, private credentials or unrelated files. If Git asks for a commit name/email, set your own intended public commit identity; do not copy another person's identity.

```bash
git commit -m "Add support desk portfolio project"
```

Authenticate using GitHub's supported sign-in flow. Copy the exact HTTPS repository URL displayed by GitHub. In the next command, replace `YOUR-REPOSITORY-URL` with that copied URL:

```bash
git remote add origin YOUR-REPOSITORY-URL
git push -u origin main
```

If `origin` already exists, inspect it with `git remote -v` before making changes; do not blindly replace a remote or force-push. These instructions assume a new, empty destination. Follow GitHub's [local-code import guide](https://docs.github.com/en/migrations/importing-source-code/using-the-command-line-to-import-source-code/adding-locally-hosted-code-to-github) for authentication and platform-specific alternatives.

## 4. Verify the public result

- The root README renders and its relative documentation/image links open.
- The licence and third-party source notes are both present.
- All source folders and model artefacts are present; ignored local data is absent.
- If a workflow is included, review its **actual** Actions result after pushing. A local test run is not a completed GitHub CI run.
- Clone into a new folder and follow the README. Record the commit ID and outcome.
- Add the description/topics, then link the repository from your portfolio or CV once you can explain the work accurately.

The project does not need a paid API or live cloud host to be reviewed. A reviewer can inspect the case study, design, screenshots when included, tests and model evidence without running it. The application itself runs locally.

## Browser-upload alternative

Git is preferable because it respects ignored files and preserves the complete directory structure. If using GitHub's browser upload, upload the **contents of the extracted project folder**, including necessary dotfiles, to the repository root. Review the resulting paths before committing. A file manager may hide dotfiles, and a web upload does not apply local Git ignore rules for you—select the clean release files, not a used project folder containing `data/` or `.venv`.

GitHub's [file-upload documentation](https://docs.github.com/en/repositories/working-with-files/managing-files/adding-a-file-to-a-repository) describes the current upload controls and limits. Use Git if the release exceeds a browser upload limit or the browser omits required files.

No GitHub password or access token belongs in this project, its screenshots, an issue, or a chat message.
