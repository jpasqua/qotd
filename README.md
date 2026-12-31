# Ham Question of the Day

A dependency-free Python WSGI application that serves an embeddable amateur radio practice question. Python 3.9 or newer is required, with IANA time zone data available (`America/Los_Angeles`). The standard library development server is for local testing only.

## Run locally

```sh
cd apps/qotd
python3 app.py
```

Open http://127.0.0.1:8000/. To use a different port, set `PORT` before starting. Run tests with `python3 -m unittest discover -s tests`.

## Embed

```html
<iframe
  src="https://kr4ml.net/qotd/"
  title="Ham Question of the Day"
  width="100%"
  height="500"
  style="border: 0;"
></iframe>
```

Replace the URL with the actual deployment URL. The host page controls the iframe's width and height; longer questions may require scrolling. No host-side JavaScript is required.

Optional query parameters:

- `allowfigs=false` excludes questions requiring figures. By default, a figure-bearing question shows a **View figure** link that requests a separate window.
- `figureonly=true` forces a figure-bearing question when one is available. This is useful for testing, for example: `http://127.0.0.1:8000/?figureonly=true`.
- `background`, `text`, and `accent` set colors using six hexadecimal digits, without `#`. For example: `?background=ffffff&text=243746&accent=166d78`. Choose colors with adequate contrast, including accent text on the background and button text on the accent.

Visitors get a randomly selected Technician question, can switch freely between classes while retaining their current questions and results, and can use the [Refresh] link to draw another question. Results and selections remain only while the frame is open. Reloading the page starts over. The answer is included in the question response; this is a practice widget, not a secure examination system.

## Answer statistics

Each answer selection is recorded as one compact JSON line in `stats/answers-YYYY-MM.jsonl` (UTC). Set `QOTD_STATS_DIR` to a writable directory outside the checkout to choose another location; keep it outside the web document root. The application process must be able to create and write there. Records contain version `v`, UTC time `at`, license class `c` (`T`, `G`, or `E`), question ID `q`, correctness `ok`, and figure presence `fig`. No visitor identifiers are recorded. Question views are not recorded. These client-reported events can be missed or fabricated and are intended only as approximate practice statistics. A logging failure does not prevent answering.

For example:

```json
{"v":1,"at":"2026-12-23T18:42:21+00:00","c":"T","q":"T1A01","ok":true,"fig":false}
```

A password-protected, unlinked dashboard is available at `?view=stats` on the application URL (for example, `https://kr4ml.net/qotd/?view=stats`). The widget and normal APIs remain public. The dashboard shows all history or the last 30 UTC calendar days including today, with answer attempts, correct answers, and success rates by day and class. The By day chart stacks each day’s attempts by license class, with bar lengths proportional to the busiest day. The By class section also shows a stacked bar and percentages for each class’s share of attempts in the selected period. Expand By question to load totals by class and question ID. It does not show question text or expose raw logs.

For a summary, run `python3 scripts/report_stats.py stats` or pass the configured statistics directory instead. Success rate is correct answers divided by answers submitted. Logs created under the former default `var/` remain there and can be reported separately or moved into `stats/` when the application is stopped.

To export individual answers for Excel, run:

```sh
python3 scripts/report_stats.py stats --csv > answers.csv
```

Open `answers.csv` in Excel. The export includes UTC time, class, question ID, correctness, and figure presence. Substitute the configured statistics directory if different; malformed records are skipped with a warning. The redirection replaces an existing `answers.csv`.

## Dashboard password setup

The dashboard requires HTTP Basic authentication for every period and on-demand section. Enter any nonempty username and the shared dashboard password. The app bundles `dashboard_auth_v1` version **0.1.0**; no third-party package, network service, or shared component installation is needed. The component is copied from its canonical source and must be updated there first, with a new version, before its complete directory is recopied and tested here.

**Use HTTPS for the dashboard.** Basic authentication sends credentials on every request. Configure a valid TLS certificate and an HTTP-to-HTTPS redirect at the web server, and prevent public access to the backend. The app does not enforce HTTPS or rate-limit authentication. Never enter the password over public HTTP. Do not log or share credentials, password hashes, or Authorization headers.

The app reads `.dashboard_password` in the **application process's home directory** by default—the same default as related apps. Before creating a hash, check whether that shared file already exists and whether the app process can read it. If it is already in use, **reuse it as-is**: do not run the creation command against it unless you intend to rotate the password for every app using it. No password file should to be copied into this repository.

If there is no shared file, create one outside the repository and web document root, using a long unique password:

```sh
python3 -m dashboard_auth_v1 "$HOME/.dashboard_password"
```

The utility prompts twice without echoing, writes a salted PBKDF2-SHA256 hash in an owner-only file, and atomically replaces the target. The account running the utility needs write permission on the parent directory; the app process needs permission to read the resulting file. Confirm `$HOME` refers to the app process's home, which can differ from the shell account. To rotate the password, run the same command for the actual shared file. Rotation affects every app using that file and takes effect on the next dashboard request without restarting; browsers may retain old credentials.

To use a different file, set `DASHBOARD_PASSWORD_FILE` to its absolute path in the application process environment. An explicitly configured empty, relative, missing, unreadable, or invalid path fails closed; it does not fall back to the default. A missing, malformed, or unsupported hash, or an unavailable authentication component, also returns a dashboard configuration error (503). A missing or incorrect credential returns a Basic challenge (401). Public pages and APIs remain available.

### Local HTTPS test

The standard-library development server does not provide TLS. For a local-only test, create a separate test hash and temporary self-signed certificate; do not overwrite the shared password file. With `openssl` available, from the project directory:

```sh
TEST_DIR="$(mktemp -d)"
python3 -m dashboard_auth_v1 "$TEST_DIR/password"
openssl req -x509 -newkey rsa:2048 -nodes -keyout "$TEST_DIR/key.pem" -out "$TEST_DIR/cert.pem" -days 1 -subj '/CN=localhost'
DASHBOARD_PASSWORD_FILE="$TEST_DIR/password" TEST_DIR="$TEST_DIR" python3 -c 'import os, ssl; from wsgiref.simple_server import make_server; from app import application; server = make_server("127.0.0.1", 8002, application); ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); ctx.load_cert_chain(os.path.join(os.environ["TEST_DIR"], "cert.pem"), os.path.join(os.environ["TEST_DIR"], "key.pem")); server.socket = ctx.wrap_socket(server.socket, server_side=True); server.serve_forever()'
```

Open `https://127.0.0.1:8002/?view=stats`, accept the self-signed certificate warning **only for this local test**, and sign in. Check the public widget separately. This development server and certificate are not a production HTTPS setup. Stop it with Ctrl-C and securely remove the temporary directory when finished.

### Existing Namecheap Setup Python App installation

1. Back up the app and statistics, record the current revision, and establish the actual app-process home and password-file permissions. Confirm the existing shared hash file works before changing the app. Do not overwrite that file just to install QOTD authentication.
2. Update the QOTD checkout or upload the complete app, including all files in `dashboard_auth_v1/`, to its existing application root outside the web document root. Use the existing Setup Python App virtual environment; no dependency installation is needed. A host may pick up code before an explicit restart, so prepare the password configuration first. The public widget remains accessible; the dashboard fails closed until authentication is ready.
3. The default uses the app-process home file. For a different absolute path, set `DASHBOARD_PASSWORD_FILE` in **Setup Python App**, apply the change, and restart the app. **Verify the running process actually receives it**: on the existing results-processor installation, a variable displayed in cPanel did not reach the app process, even though the file was readable. The default home path worked there. In an isolated test instance, temporarily configure a deliberately nonexistent absolute override and restart: `?view=stats` must return 503 while the widget remains available. If it still prompts or opens, the override may not be reaching the app. Restore the intended setting, restart, and retest. Do not rely solely on the cPanel display; use the process manager's supported environment configuration if needed.
4. Before entering credentials, visit the public HTTPS URL with a valid certificate and verify that HTTP redirects to HTTPS. Confirm the backend is not independently reachable over public HTTP. Verify the web server forwards the `Authorization` header to Passenger. On the results-processor installation, HTTPS redirect and forwarding worked, but this does not establish behavior for QOTD or another host.
5. In a fresh private browser session, confirm the widget and question API work without credentials. Visit `?view=stats`: it should prompt. Confirm a wrong password is rejected and the correct password opens the dashboard, its last-30-days view, and the expanded By question section. Use a separate private session to test unauthenticated access because browsers cache Basic credentials. If valid credentials repeatedly prompt, investigate header forwarding and the hash path without logging either secrets or the header. For an isolated missing-file test, confirm 503 for the dashboard and continued public access.
6. If rotation is appropriate for **all** apps sharing the hash, rotate it with the utility and verify the old password fails and the new one succeeds without restarting. Otherwise, test rotation with a separate temporary hash in an isolated installation. Verify that server logs do not record Authorization headers or credentials. Review hosting throttling and backend isolation: the app has no rate limiting, and password verification runs on every protected request. Namecheap throttling, log handling, and backend isolation were not confirmed for the results processor; independently assess them for this app. If checks fail, leave the dashboard closed and investigate or roll back using the recorded revision and backups.

## Reducing historical statistics

Reduction is an optional, explicit maintenance operation. Stop the app and any reporting or reduction processes before running it. It incorporates a monthly file only when the whole UTC month is older than the last 30 UTC calendar days, including today. All individual log files retain their original names and contents. For example, on January 31, December is eligible, but January stays unreduced even though January 1 is outside the protected window.

The fixed-name `summary.json` stores daily counts by class and question ID, including attempts and correct answers, plus the exact filenames already incorporated. The dashboard and text and aggregate CSV reports combine that summary with unincorporated logs; a newly discovered older monthly file is incorporated on the next run. The summary does not track figure presence. Do not edit incorporated logs or reuse their names: changes to them are not detected. A shared `.stats.lock` coordinates operations, but stopping the app and other processes remains required for reduction.

Back up the complete statistics directory before reduction or manual archiving. Substitute the configured `QOTD_STATS_DIR` for `stats` when applicable:

```sh
python3 scripts/reduce_stats.py stats
python3 scripts/report_stats.py stats --aggregate-csv > answer-totals.csv
```

Reduction validates all eligible logs before updating the summary; an invalid record or a timestamp outside its filename's UTC month stops the operation without changing the summary. The command flushes a temporary summary and atomically replaces `summary.json`. If interrupted, rerun it: the old or new summary's file list prevents double-counting. An unreadable or unsupported summary stops reports and reduction with an error. Aggregate CSV contains UTC date, class, question ID, attempts, and correct answers.

You may manually move incorporated monthly logs to an archive outside the statistics directory to save local space; check the `files` list in `summary.json` first. Keep the archive and summary backed up together. The dashboard and aggregate reports continue to include archived months. Individual-event CSV (`--csv`) requires every incorporated monthly log to be present and fails with the missing filenames if any have been archived; restore those logs to the statistics directory to export the full history. The CSV retains figure presence. Moving an unincorporated log removes its events from reports, so do not archive it before reduction.

For recovery, stop the app and maintenance processes, preserve the damaged directory, and restore a consistent backup of the summary and logs. A backup predating later events cannot recover them by itself. Restart the app and check reports before reducing again. CSV redirection replaces an existing output file.

### Synthetic test data

Create a separate test directory that does not already exist. The generator writes five synthetic events across old and recent UTC dates; it never writes to the app's real statistics directory unless explicitly directed there.

```sh
python3 scripts/create_test_stats.py /tmp/qotd-test-stats
python3 scripts/report_stats.py /tmp/qotd-test-stats
python3 scripts/reduce_stats.py /tmp/qotd-test-stats
python3 scripts/report_stats.py /tmp/qotd-test-stats --csv
QOTD_STATS_DIR=/tmp/qotd-test-stats PORT=8002 python3 app.py
```

The dashboard requires a password; use the local HTTPS test above with `QOTD_STATS_DIR` set to the synthetic directory to inspect it. Repeat the reduction to verify that no files are incorporated twice. Choose a new directory name for each fresh dataset; the generator refuses to overwrite an existing directory.

## Pools and figures

Place pools in `data/` as a dated directory: `technician_YYYY-MM-DD/technician.json`, `general_YYYY-MM-DD/general.json`, or `extra_YYYY-MM-DD/extra.json`. The date is the **inclusive last day** of applicability, in Pacific time. For each class, the earliest unexpired pool is used; install the next pool before the current pool expires. The app reports an error for a class with no unexpired pool. Each JSON file is an array of objects with `id`, `question`, `answers` (four strings), and `correct` (zero-based index). Every question may include a `figure` string; an empty string means that the question has no figure.

Figure files live beside their pool JSON and are named by the corresponding non-empty `figure` value. The **View figure** link requests a separate viewer window; its magnifying glass opens the original full-size image. The browser may open a tab instead; if the popup is blocked, the link attempts to open the original image directly. When embedding QOTD in a sandboxed iframe, include `allow-popups` in its `sandbox` attribute; the viewer script also needs `allow-scripts` in the inherited sandbox or `allow-popups-to-escape-sandbox`.

## Namecheap Shared Hosting deployment

As with the ExamTools Results Processor, use cPanel's **Setup Python App** and Passenger, with the application root outside the domain's document root. The following example uses `kr4ml.net`, `/qotd`, and `~/python_apps/kr4ml/qotd`; substitute the actual settings as needed.

1. In cPanel **Domains**, add the domain if needed without sharing the primary domain's document root. Point it to Namecheap Web Hosting DNS and wait for it to resolve.
2. In cPanel **Terminal**, clone the public repository outside the document root:

   ```sh
   mkdir -p ~/python_apps
   cd ~/python_apps
   git clone https://github.com/jpasqua/qotd.git kr4ml/qotd
   ```

   This creates `~/python_apps/kr4ml/qotd`. If that directory already exists and is not empty, do not overwrite it; preserve its contents and reconcile them before cloning.
3. Under **Software → Setup Python App**, create an application. Choose Python 3.13 when available (3.9 or newer is required), and configure:

   | Setting | Example value |
   | --- | --- |
   | Application root | `python_apps/kr4ml/qotd` |
   | Application URL domain | `kr4ml.net` |
   | Application URL path | `/qotd` |
   | Application startup file | `passenger_wsgi.py` |
   | Application entry point | `application` |

   Use the public domain, not cPanel's internal addon subdomain.
   Confirm that the repository's `passenger_wsgi.py` remains in the application root; preserve any cPanel-generated file separately if cPanel creates one.
4. No third-party dependencies or database are required. Use the activation command shown by Setup Python App. it will be of the form:
`source /home/BASE_DOMAIN_ID/virtualenv/python_apps/kr4ml/qotd/3.13/bin/activate && cd /home/surfnygb/python_apps/kr4ml/qotd`
5. Check `python --version` if verifying the selected environment. The host must provide IANA time zone data for `America/Los_Angeles`.
6. Save the startup settings and click **Restart** in Setup Python App. Once the domain certificate is installed, test the public HTTPS URL and use cPanel's **Namecheap SSL** tool to enable an HTTPS redirect. Follow **Dashboard password setup** to configure and verify authentication and header forwarding. Verify the widget inside an iframe too: web server headers must permit framing, without conflicting `X-Frame-Options` or CSP `frame-ancestors` restrictions.
7. For a 500 error, reproduce it and check **Metrics → Errors** in cPanel for Passenger/Python messages.

### Updating the app

For a Git-based installation, in cPanel **Terminal** run the following from the application root, using the actual branch name:

```bash
cd ~/python_apps/kr4ml/qotd
git pull origin main
mkdir -p tmp
touch tmp/restart.txt
```

The last command requests a Passenger restart on the next request. If files are uploaded instead, update the relevant files in the same application root and request the same restart. Test the public page and its embedded view after updating. If future versions introduce dependencies, install them in the application's cPanel virtual environment before restarting.
