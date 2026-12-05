# GitHub Repository Analyzer

**Student:** Samad Shabirbhai Kureshi  
**Enrollment number:** 2410040515  
**Project type:** GitHub API Client

## Introduction

GitHub Repository Analyzer is a beginner-friendly Flask application that retrieves public repository information through GitHub's official REST API. Enter a GitHub repository URL or an `owner/repository` name to see its statistics, language distribution, and contributors. The comparison page can compare two to five repositories.

The application does not scrape GitHub web pages. It supports the optional `GITHUB_TOKEN` environment variable and an optional short-lived SQLite cache.

## Objectives and features

- Validate public repository URLs and `owner/repository` names.
- Display owner, description, stars, forks, open issues, watchers, default branch, dates, and license.
- Show language byte counts and percentages.
- Show contributor profile images, usernames, contribution counts, and profile links.
- Compare two to five repositories.
- Explain API errors, rate limits, and incomplete contributor results.
- Use a 15-minute SQLite cache by default. A cache failure does not prevent an API request.
- Keep credentials in environment variables rather than source code.

## Technologies and requirements

- Python 3.10 or later
- Flask, Requests, python-dotenv, SQLite (included with Python)
- HTML5, CSS3, Bootstrap 5, and JavaScript
- pytest for automated tests
- Internet access to `api.github.com` for live repository analysis

## Project structure

```text
app.py                    Flask routes and application factory
github_analyzer.py        Input validation, REST API client, analysis
config.py                 Environment-based configuration
database.py               Optional SQLite cache
requirements.txt          Python dependencies and test runner
run_project.bat           Windows setup and launch helper
templates/                Jinja HTML pages
static/css/style.css      Responsive theme
static/js/script.js       Small browser-side form helpers
tests/                    Offline unit tests (mocked API)
database/                 SQLite cache location
screenshots/              Place project screenshots here
```

## Installation

### Windows 10 PowerShell (manual)

Open PowerShell in this project folder and run:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

If PowerShell prevents environment activation, either use
`.\.venv\Scripts\python.exe -m pip install -r requirements.txt` and
`.\.venv\Scripts\python.exe app.py`, or choose an appropriate PowerShell execution
policy for your machine. Add a token to `.env` only if you want the higher
authenticated API quota. Never publish `.env`.

### Automatic Windows setup

Double-click `run_project.bat`, or run:

```powershell
.\run_project.bat
```

The script creates `.venv` only when it is missing, installs requirements, and
starts the development server. To activate an existing environment yourself:

```powershell
.\.venv\Scripts\Activate.ps1
```

## Execution

With the virtual environment active:

```powershell
python app.py
```

Open <http://127.0.0.1:5065>. The analyzer listens on 127.0.0.1 at port 5065 by
default, separate from the other local projects using ports 5000 and 5055. To
stop the local server, press `Ctrl+C` in the terminal.

To configure a token, copy `.env.example` to `.env` and set `GITHUB_TOKEN` to
your own GitHub token. The token is sent only to GitHub's API as an authorization
header and is never included in the page or logs. Do not commit the `.env` file.

## GitHub API endpoints

The client uses these public REST API endpoints:

- `GET https://api.github.com/repos/{owner}/{repo}`
- `GET https://api.github.com/repos/{owner}/{repo}/languages`
- `GET https://api.github.com/repos/{owner}/{repo}/contributors?per_page=100&page=1`

Requests include GitHub's JSON `Accept` header, API version header, a
descriptive user agent, and a 10-second timeout. Repository details are required;
language or contributor endpoint failures are reported as data warnings.

## API rate limits

Unauthenticated GitHub REST API requests are generally limited to 60 requests per
hour per originating IP. Authenticated requests are generally limited to 5,000
per hour, subject to GitHub policy and token type. GitHub may change these
limits. When a rate-limit response supplies a reset timestamp, the application
shows the reset time in UTC. The short cache can reduce repeated requests.

## Metric explanations

- **Stars:** `stargazers_count`, a repository's star count.
- **Forks:** `forks_count`.
- **Open issues:** `open_issues_count`; GitHub counts open pull requests in this
  field too, so it is not strictly an issue-only count.
- **Watchers:** `subscribers_count` (people watching for notifications), falling
  back to `watchers_count` when not supplied.
- **Languages:** GitHub's language endpoint reports bytes by detected language.
  Percentages are each byte count divided by the total returned byte count.
- **Contributors:** the API's first page, up to 100 entries. Results may be
  paginated or incomplete; anonymous and bot contributors may be represented
  differently by GitHub.
- **Dates:** timestamps reported by GitHub. Collection time is shown in UTC.

## Limitations

- Only public repositories are supported; private repository authentication
  scope is not requested or needed.
- Contributor data is limited to the first 100 results.
- Repository analysis requires a working connection to GitHub's API.
- GitHub may omit fields, apply rate limits, or change its API policies.
- This Flask development server is intended for local/student use, not production
  deployment.

## Testing and syntax checks

Tests use mocked HTTP responses and do not call live GitHub:

```powershell
python -m pytest -q
python -m compileall -q app.py github_analyzer.py config.py database.py tests
```

## Uploading to GitHub

Create a new repository on GitHub, then from PowerShell in this project folder:

```powershell
git init
git add .
git commit -m "Build GitHub Repository Analyzer"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/YOUR-REPOSITORY.git
git push -u origin main
```

Replace the remote URL with your repository's URL. Check `git status` before
committing and make sure `.env`, `.venv`, and the SQLite database are not staged.
