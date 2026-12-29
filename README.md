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

- `allowfigs=false` excludes questions requiring figures. By default, a figure-bearing question shows a **View figure** link that opens the image in a new tab or window.
- `figureonly=true` forces a figure-bearing question when one is available. This is useful for testing, for example: `http://127.0.0.1:8000/?figureonly=true`.
- `background`, `text`, and `accent` set colors using six hexadecimal digits, without `#`. For example: `?background=ffffff&text=243746&accent=166d78`. Choose colors with adequate contrast, including accent text on the background and button text on the accent.

Visitors get a randomly selected Technician question, can switch freely between classes while retaining their current questions and results, and can use the [Refresh] link to draw another question. Results and selections remain only while the frame is open. Reloading the page starts over. The answer is included in the question response; this is a practice widget, not a secure examination system.

## Answer statistics

Each answer selection is recorded as one compact JSON line in `stats/answers-YYYY-MM.jsonl` (UTC). Set `QOTD_STATS_DIR` to a writable directory outside the checkout to choose another location; keep it outside the web document root. The application process must be able to create and write there. Records contain version `v`, UTC time `at`, license class `c` (`T`, `G`, or `E`), question ID `q`, correctness `ok`, and figure presence `fig`. No visitor identifiers are recorded. Question views are not recorded. These client-reported events can be missed or fabricated and are intended only as approximate practice statistics. A logging failure does not prevent answering.

For example:

```json
{"v":1,"at":"2026-12-23T18:42:21+00:00","c":"T","q":"T1A01","ok":true,"fig":false}
```

A public, unlinked dashboard is available at `?view=stats` on the application URL (for example, `https://kr4ml.net/qotd/?view=stats`). Anyone who knows the URL can view it. It shows all history or the last 30 UTC calendar days including today, with answer attempts, correct answers, and success rates by day and class. The By day chart stacks each day’s attempts by license class, with bar lengths proportional to the busiest day. The By class section also shows a stacked bar and percentages for each class’s share of attempts in the selected period. Expand By question to load totals by class and question ID. It does not show question text or expose raw logs.

For a summary, run `python3 scripts/report_stats.py stats` or pass the configured statistics directory instead. Success rate is correct answers divided by answers submitted. Logs created under the former default `var/` remain there and can be reported separately or moved into `stats/` when the application is stopped.

To export individual answers for Excel, run:

```sh
python3 scripts/report_stats.py stats --csv > answers.csv
```

Open `answers.csv` in Excel. The export includes UTC time, class, question ID, correctness, and figure presence. Substitute the configured statistics directory if different; malformed records are skipped with a warning. The redirection replaces an existing `answers.csv`.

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

Open `http://127.0.0.1:8002/?view=stats` to inspect the dashboard. Repeat the reduction to verify that no files are incorporated twice. Choose a new directory name for each fresh dataset; the generator refuses to overwrite an existing directory.

## Pools and figures

Place pools in `data/` as a dated directory: `technician_YYYY-MM-DD/technician.json`, `general_YYYY-MM-DD/general.json`, or `extra_YYYY-MM-DD/extra.json`. The date is the **inclusive last day** of applicability, in Pacific time. For each class, the earliest unexpired pool is used; install the next pool before the current pool expires. The app reports an error for a class with no unexpired pool. Each JSON file is an array of objects with `id`, `question`, `answers` (four strings), and `correct` (zero-based index). Every question may include a `figure` string; an empty string means that the question has no figure.

Figure files live beside their pool JSON and are named by the corresponding non-empty `figure` value. A figure-bearing question displays a **View figure** link that opens the image in a new tab or window. When embedding QOTD in a sandboxed iframe, include `allow-popups` in its `sandbox` attribute or the link will be blocked.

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
6. Save the startup settings and click **Restart** in Setup Python App. Once the domain certificate is installed, test the public HTTPS URL and use cPanel's **Namecheap SSL** tool to enable an HTTPS redirect. Verify the widget inside an iframe too: web server headers must permit framing, without conflicting `X-Frame-Options` or CSP `frame-ancestors` restrictions.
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
