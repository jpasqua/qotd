"""Render a public, unlinked summary of answer statistics."""
from collections import defaultdict
import datetime as dt
from html import escape

from scripts.report_stats import events

CLASS_NAMES = {'T': 'Technician', 'G': 'General', 'E': 'Extra'}


def render(directory, period='all', now=None, section=None):
    if period not in ('all', '30'):
        raise ValueError('Invalid statistics period.')
    if section not in (None, 'questions'):
        raise ValueError('Invalid statistics section.')
    today = (now or dt.datetime.now(dt.timezone.utc)).date()
    first = today - dt.timedelta(days=29)
    days = defaultdict(lambda: [0, 0])
    classes = defaultdict(lambda: [0, 0])
    questions = defaultdict(lambda: [0, 0])
    for timestamp, license_class, question, correct, _ in events(directory):
        parsed = dt.datetime.fromisoformat(timestamp)
        day = (parsed.astimezone(dt.timezone.utc) if parsed.tzinfo else parsed).date()
        if period == '30' and not first <= day <= today:
            continue
        for counts in (days[day.isoformat()], classes[license_class], questions[(license_class, question)]):
            counts[0] += 1
            counts[1] += correct

    def results(counts):
        attempts, correct = counts
        return f'<td>{attempts:,}</td><td>{correct:,}</td><td>{correct / attempts:.1%}</td>'

    empty = '<tr><td colspan="5">No answers in this period.</td></tr>'
    if section == 'questions':
        rows = ''.join(f'<tr><td>{escape(CLASS_NAMES[cls])}</td><td>{escape(question)}</td>{results(counts)}</tr>'
                       for (cls, question), counts in sorted(questions.items()))
        return f'<div class="scroll"><table><thead><tr><th>Class</th><th>Question ID</th><th>Attempts</th><th>Correct</th><th>Success</th></tr></thead><tbody>{rows or empty}</tbody></table></div>'.encode('utf-8')
    maximum = max((counts[0] for counts in days.values()), default=1)
    daily = ''.join(f'<tr><th scope="row">{escape(day)}</th><td><span class="bar" style="width:{100 * counts[0] / maximum:.2f}%"></span></td>{results(counts)}</tr>'
                    for day, counts in sorted(days.items(), reverse=True))
    class_rows = ''.join(f'<tr><th scope="row">{escape(CLASS_NAMES[cls])}</th>{results(counts)}</tr>' for cls, counts in sorted(classes.items()))
    attempts = sum(counts[0] for counts in days.values())
    correct = sum(counts[1] for counts in days.values())
    success = f'{correct / attempts:.1%}' if attempts else '—'
    all_current = ' aria-current="page"' if period == 'all' else ''
    recent_current = ' aria-current="page"' if period == '30' else ''
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex, nofollow"><title>Question answer statistics</title><style>
body{{font:16px system-ui,sans-serif;max-width:1000px;margin:2rem auto;padding:0 1rem;color:#243746}} h1{{margin-bottom:.3rem}} nav{{display:flex;gap:.75rem;margin:1.5rem 0}} nav a{{color:#166d78;padding:.5rem .8rem;border:1px solid #166d78;border-radius:.35rem;text-decoration:none}} nav a[aria-current]{{background:#166d78;color:white}} .total{{font-size:1.3rem}} .scroll{{overflow-x:auto}} table{{border-collapse:collapse;width:100%;margin-bottom:2rem;text-align:left}} th,td{{padding:.55rem;border-bottom:1px solid #d9e1e3;vertical-align:top}} .bar{{display:block;background:#398a94;height:1rem;min-width:2px}} .daily td:nth-child(2){{width:45%}} details{{margin:1.5rem 0}} summary{{font-size:1.5rem;font-weight:700;cursor:pointer}}
</style></head><body><h1>Question answer statistics</h1><p>Answer attempts, not unique visitors or question views. Events are client-reported and approximate. Dates are UTC.</p><nav aria-label="Time period"><a href="?view=stats"{all_current}>All history</a><a href="?view=stats&amp;period=30"{recent_current}>Last 30 days</a></nav><p class="total"><strong>{attempts:,}</strong> attempts · <strong>{correct:,}</strong> correct · <strong>{success}</strong> success</p><details open><summary>By day</summary><div class="scroll"><table class="daily"><thead><tr><th>Date (UTC)</th><th>Activity</th><th>Attempts</th><th>Correct</th><th>Success</th></tr></thead><tbody>{daily or empty}</tbody></table></div></details><details open><summary>By class</summary><div class="scroll"><table><thead><tr><th>Class</th><th>Attempts</th><th>Correct</th><th>Success</th></tr></thead><tbody>{class_rows or empty}</tbody></table></div></details><details id="questions"><summary>By question</summary><div id="questions-content"><p>Loading…</p></div></details><noscript><p><a href="?view=stats&amp;period={period}&amp;section=questions">View questions table</a></p></noscript><script>
const section = document.getElementById('questions');
section.addEventListener('toggle', async () => {{
  if (!section.open || section.dataset.loaded || section.dataset.loading) return;
  section.dataset.loading = 'yes';
  const content = document.getElementById('questions-content');
  content.textContent = 'Loading…';
  try {{
    const url = new URL(window.location.href);
    url.searchParams.set('section', 'questions');
    const response = await fetch(url);
    if (!response.ok) throw new Error('Request failed');
    content.innerHTML = await response.text();
    section.dataset.loaded = 'yes';
  }} catch (_) {{
    content.textContent = 'Could not load questions. Close and reopen this section to retry.';
  }} finally {{
    delete section.dataset.loading;
  }}
}});
</script></body></html>'''.encode('utf-8')
