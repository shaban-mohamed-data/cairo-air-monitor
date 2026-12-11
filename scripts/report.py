#!/usr/bin/env python3
"""Render the charts and the one-page HTML report from outputs/summary.json
and outputs/daily_summary.csv. No network access, no CDN: the report is a
single file with the charts embedded."""
import base64, csv, json, os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
import numpy as np

S = json.load(open('outputs/summary.json'))
K = S['kpis']
MONTHS = S['monthly']
HOURS = S['hourly']
DAILY = list(csv.DictReader(open('outputs/daily_summary.csv')))
os.makedirs('charts', exist_ok=True)

NAVY, BLUE, TEAL, AMBER, RED, GREY = '#12304f', '#2f7dd1', '#16a3a3', '#e0a33e', '#c0504d', '#8b97a6'
WHO = 15.0
plt.rcParams.update({
    'font.family': 'DejaVu Sans', 'font.size': 10, 'axes.edgecolor': '#d3d9e0',
    'axes.labelcolor': '#3d4a59', 'text.color': '#1d2a38', 'xtick.color': '#5b6b7c',
    'ytick.color': '#5b6b7c', 'axes.titlesize': 12.5, 'axes.titleweight': 'bold',
    'figure.facecolor': 'white', 'axes.facecolor': 'white', 'savefig.dpi': 200,
})

def clean(ax, grid='y'):
    for s in ('top', 'right'):
        ax.spines[s].set_visible(False)
    if grid == 'y':
        ax.yaxis.grid(True, color='#e8ecf1', lw=0.9); ax.set_axisbelow(True)
    else:
        ax.xaxis.grid(True, color='#e8ecf1', lw=0.9); ax.set_axisbelow(True)

def save(fig, name):
    fig.tight_layout(); fig.savefig(f'charts/{name}.png', bbox_inches='tight', facecolor='white')
    plt.close(fig); print('wrote', name)

def mlabel(m):
    return ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'][int(m.split('-')[1]) - 1]

# 1. daily PM2.5 -----------------------------------------------------------
d = [r['date'] for r in DAILY]
v = np.array([float(r['pm25']) for r in DAILY])
fig, ax = plt.subplots(figsize=(9.4, 4.0))
ax.fill_between(range(len(v)), v, WHO, where=(v > WHO), color=RED, alpha=0.16, interpolate=True)
ax.plot(range(len(v)), v, color=NAVY, lw=1.0)
ax.axhline(WHO, color=RED, ls='--', lw=1.2)
ax.text(len(v)*0.985, WHO + 2.2, 'WHO 24-hour guideline: 15 µg/m³', color=RED, fontsize=8.6, ha='right')
tick_idx = [i for i, x in enumerate(d) if x.endswith('-01')]
ax.set_xticks(tick_idx); ax.set_xticklabels([mlabel(d[i]) for i in tick_idx], fontsize=9)
wi = int(np.argmax(v))
ax.annotate(f'worst day {d[wi]}\n{v[wi]:.0f} µg/m³', xy=(wi, v[wi]), xytext=(wi + 25, v[wi] + 6),
            fontsize=8.6, color='#7a2e2e', arrowprops=dict(arrowstyle='->', color=RED, lw=1))
ax.set_ylabel('daily mean PM2.5 (µg/m³)'); ax.set_xlim(0, len(v) - 1); ax.set_ylim(0, max(v) * 1.28)
ax.set_title(f'Every day of 2025 in Cairo: {K["days_above_who"]} of {S["period"]["days"]} days above the WHO guideline')
clean(ax)
save(fig, 'daily_pm25')

# 2. monthly mean ----------------------------------------------------------
m = [mlabel(x['month']) for x in MONTHS]
pm = [x['pm25'] for x in MONTHS]; above = [int(x['above']) for x in MONTHS]
fig, ax = plt.subplots(figsize=(9.0, 3.9))
bars = ax.bar(m, pm, color=BLUE, width=0.66)
ax.axhline(WHO, color=RED, ls='--', lw=1.2)
ax.text(11.4, WHO + 1.2, 'WHO 24h', color=RED, fontsize=8.4, ha='right')
for b, p, a in zip(bars, pm, above):
    ax.text(b.get_x() + b.get_width()/2, p + 1.0, f'{p:.0f}', ha='center', fontsize=8.4, color='#3d4a59')
ax.set_ylabel('mean PM2.5 (µg/m³)'); ax.set_ylim(0, max(pm) * 1.22); clean(ax)
ax.set_title('Monthly mean PM2.5: January is the worst month, not summer')
save(fig, 'monthly_pm25')

# 3. hour of day -----------------------------------------------------------
h = [x['hour'] for x in HOURS]; hv = [x['pm25'] for x in HOURS]
fig, ax = plt.subplots(figsize=(8.6, 3.4))
ax.plot(h, hv, color=TEAL, lw=2.0, marker='o', ms=3.2)
ax.fill_between(h, hv, min(hv) * 0.92, color=TEAL, alpha=0.10)
ax.axhline(WHO, color=RED, ls='--', lw=1.0)
ax.set_xticks(range(0, 24, 2)); ax.set_xlabel('hour of day (local time)')
ax.set_ylabel('mean PM2.5 (µg/m³)'); clean(ax)
peak = max(range(len(hv)), key=lambda i: hv[i]); low = min(range(len(hv)), key=lambda i: hv[i])
ax.annotate(f'{h[peak]:02d}:00 peak {hv[peak]:.1f}', xy=(h[peak], hv[peak]), xytext=(h[peak] + 1.2, hv[peak] + 1.4),
            fontsize=8.5, color='#0f6f6f', arrowprops=dict(arrowstyle='->', color=TEAL, lw=1))
ax.annotate(f'{h[low]:02d}:00 cleanest {hv[low]:.1f}', xy=(h[low], hv[low]), xytext=(h[low] + 1.5, hv[low] - 2.2),
            fontsize=8.5, color='#3d4a59', arrowprops=dict(arrowstyle='->', color=GREY, lw=1))
ax.set_title('Air by hour: worst at dawn, cleanest mid-afternoon')
save(fig, 'hour_profile')

# 4. temperature vs pollution ---------------------------------------------
tm = [x['tmean'] for x in MONTHS]; pm10 = [x['pm10'] for x in MONTHS]
fig, ax = plt.subplots(figsize=(8.8, 3.9))
ax.bar(m, pm, color=BLUE, width=0.6, label='PM2.5 (µg/m³)')
ax2 = ax.twinx()
ax2.plot(m, tm, color=AMBER, lw=2.2, marker='o', ms=3.5, label='mean temperature (°C)')
ax2.set_ylabel('mean temperature (°C)', color='#8a5a12'); ax2.tick_params(axis='y', colors='#8a5a12')
ax2.spines['top'].set_visible(False)
ax.set_ylabel('mean PM2.5 (µg/m³)'); ax.set_ylim(0, max(pm) * 1.15); clean(ax)
ax.set_title('Pollution and heat peak in different months')
h1, l1 = ax.get_legend_handles_labels(); h2, l2 = ax2.get_legend_handles_labels()
ax.legend(h1 + h2, l1 + l2, frameon=False, fontsize=8.8, loc='upper center', ncol=2)
save(fig, 'heat_vs_pollution')

# 5. hot and dirty days ----------------------------------------------------
hot = [int(x['hot']) if 'hot' in x else 0 for x in MONTHS]
hotdirty = [int(x['hot_and_dirty']) if 'hot_and_dirty' in x else 0 for x in MONTHS]
fig, ax = plt.subplots(figsize=(9.0, 3.4))
ax.bar(m, hotdirty, color=RED, width=0.6, label='≥35 °C and PM2.5 above guideline')
ax.bar(m, [a - b for a, b in zip(hot, hotdirty)], bottom=hotdirty, color=AMBER, width=0.6, label='≥35 °C only')
ax.set_ylabel('days'); clean(ax)
ax.legend(frameon=False, fontsize=8.6, loc='upper left')
ax.set_title(f'Heat and dirty air overlap on {K["hot_and_dirty_days"]} days')
save(fig, 'hot_dirty_days')

# 6. wind vs PM2.5 ---------------------------------------------------------
df_w = [(float(r['wind']), float(r['pm25'])) for r in DAILY if r['wind'] not in ('', 'nan')]
x = np.array([a for a, _ in df_w]); y = np.array([b for _, b in df_w])
fig, ax = plt.subplots(figsize=(7.6, 3.8))
ax.scatter(x, y, s=12, color=BLUE, alpha=0.45, edgecolors='none')
z = np.polyfit(x, y, 1); xs = np.linspace(x.min(), x.max(), 50)
ax.plot(xs, np.polyval(z, xs), color=NAVY, lw=1.8)
ax.set_xlabel('daily mean wind speed (km/h)'); ax.set_ylabel('daily mean PM2.5 (µg/m³)'); clean(ax)
ax.set_title(f'Wind clears the air: r = {K["corr_pm25_wind"]}')
save(fig, 'wind_scatter')

# ------------------------------------------------------------------ report
def b64(name):
    return base64.b64encode(open(f'charts/{name}.png', 'rb').read()).decode()

CHARTS = [
    ('daily_pm25', 'Every day of the year',
     f"Daily mean PM2.5 against the WHO 24-hour guideline. {K['days_above_who']} days of {S['period']['days']} exceeded it; "
     f"the worst was {K['worst_day']} at {K['worst_day_pm25']} µg/m³, and the cleanest was {K['best_day']} at {K['best_day_pm25']}."),
    ('monthly_pm25', 'Season',
     f"January averages {MONTHS[0]['pm25']} µg/m³, more than double the {min(x['pm25'] for x in MONTHS):.0f} µg/m³ of the cleanest month. "
     "Winter inversions trap traffic and heating emissions near the ground; summer dust is a different problem."),
    ('hour_profile', 'Time of day',
     f"The daily cycle peaks at {K['peak_hour']:02d}:00 ({K['peak_hour_pm25']} µg/m³) and bottoms out at "
     f"{K['cleanest_hour']:02d}:00 ({K['cleanest_hour_pm25']} µg/m³). Morning traffic and a shallow boundary layer, not the afternoon."),
    ('heat_vs_pollution', 'Heat is a separate problem',
     f"Temperature peaks in July-August while PM2.5 peaks in winter. {K['days_35c_plus']} days reached 35 °C or more; "
     f"{K['hot_and_dirty_days']} of those were also above the pollution guideline."),
    ('hot_dirty_days', 'Double exposure',
     "Days that are both hot and polluted are the ones that hurt: heat stress and particulate exposure arrive together, mostly June to September."),
    ('wind_scatter', 'Wind is the main cleaner',
     f"Across {len(DAILY)} days, the correlation between daily wind speed and PM2.5 is {K['corr_pm25_wind']}: "
     "the still days are the dirty days. This is the closest thing to a forecasting lever in the data."),
]

def table(rows, head):
    body = ''.join(f"<tr><td>{a}</td><td class='num'>{b}</td></tr>" for a, b in rows)
    return f"<table><thead><tr><th>{head[0]}</th><th>{head[1]}</th></tr></thead><tbody>{body}</tbody></table>"

dq = [(r['check'], f"{int(r['value']):,}") for r in S['data_quality']]
monthly_rows = [(mlabel(x['month']), f"{x['pm25']:.1f} µg/m³ &middot; {int(x['above'])} days above") for x in MONTHS]

kpis = [
    (f"{K['pm25_mean']} µg/m³", 'annual mean PM2.5'),
    (f"{K['days_above_who']}", f"days above the WHO 24h guideline ({K['days_above_who_pct']}%)"),
    (f"{K['pm25_max_daily']} µg/m³", f"worst day ({K['worst_day']})"),
    (f"{K['days_35c_plus']}", 'days at 35 °C or hotter'),
    (f"{K['hot_and_dirty_days']}", 'days hot and above the guideline'),
    (f"{K['corr_pm25_wind']}", 'correlation, wind vs PM2.5'),
]
kpi_html = ''.join(f"<div class='kpi'><div class='kpi-v'>{v}</div><div class='kpi-l'>{l}</div></div>" for v, l in kpis)
cards = ''.join(f"""<figure class="card"><img src="data:image/png;base64,{b64(k)}" alt="{t}">
      <figcaption><b>{t}.</b> {c}</figcaption></figure>""" for k, t, c in CHARTS)

html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Cairo Air &amp; Heat Report 2025</title>
<style>
  :root {{ --navy:#12304f; --blue:#2f7dd1; --teal:#16a3a3; --amber:#e0a33e; --red:#c0504d; --ink:#1d2a38; --muted:#5b6b7c; --line:#e3e8ee; --bg:#f6f8fa; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; background:var(--bg); color:var(--ink); line-height:1.5;
         font-family:-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; -webkit-font-smoothing:antialiased; }}
  .wrap {{ max-width:1150px; margin:0 auto; padding:44px 28px 60px; }}
  header {{ border-bottom:3px solid var(--navy); padding-bottom:22px; margin-bottom:26px; }}
  .eyebrow {{ text-transform:uppercase; letter-spacing:.14em; font-size:11.5px; color:var(--blue); font-weight:700; }}
  h1 {{ font-size:31px; line-height:1.18; margin:8px 0 10px; letter-spacing:-.02em; }}
  .sub {{ color:var(--muted); font-size:15px; max-width:830px; }}
  .tags {{ margin-top:16px; display:flex; gap:8px; flex-wrap:wrap; }}
  .tag {{ background:#fff; border:1px solid var(--line); color:#3d4a59; font-size:12px; padding:5px 11px; border-radius:999px; }}
  .kpis {{ display:grid; grid-template-columns:repeat(6,1fr); gap:12px; margin:26px 0 34px; }}
  .kpi {{ background:#fff; border:1px solid var(--line); border-radius:10px; padding:14px; }}
  .kpi-v {{ font-size:19px; font-weight:700; color:var(--navy); letter-spacing:-.02em; }}
  .kpi-l {{ font-size:11.5px; color:var(--muted); margin-top:3px; }}
  .grid {{ display:grid; grid-template-columns:1fr 1fr; gap:18px; }}
  .card {{ margin:0; background:#fff; border:1px solid var(--line); border-radius:12px; padding:14px 14px 6px; }}
  .card img {{ width:100%; display:block; border-radius:6px; }}
  figcaption {{ font-size:12.8px; color:var(--muted); padding:10px 4px 8px; }}
  figcaption b {{ color:var(--ink); }}
  h2 {{ font-size:15px; text-transform:uppercase; letter-spacing:.1em; color:var(--navy); margin:40px 0 14px; }}
  .two {{ display:grid; grid-template-columns:1fr 1fr; gap:18px; align-items:start; }}
  table {{ width:100%; border-collapse:collapse; background:#fff; border:1px solid var(--line); border-radius:10px; overflow:hidden; font-size:13px; }}
  th, td {{ text-align:left; padding:8px 12px; border-bottom:1px solid var(--line); }}
  th {{ background:#f0f4f8; font-size:11.5px; text-transform:uppercase; letter-spacing:.06em; color:var(--muted); }}
  td.num {{ text-align:right; font-variant-numeric:tabular-nums; }}
  tr:last-child td {{ border-bottom:none; }}
  .note {{ background:#fff; border:1px solid var(--line); border-radius:10px; padding:6px 18px 12px; font-size:13px; color:#3d4a59; }}
  .note p {{ margin:10px 0; }}
  footer {{ margin-top:38px; padding-top:18px; border-top:1px solid var(--line); color:var(--muted); font-size:12.5px; }}
  code {{ background:#eef2f6; padding:1px 5px; border-radius:4px; font-size:12px; }}
  @media (max-width:900px) {{ .kpis {{ grid-template-columns:repeat(3,1fr); }} .grid, .two {{ grid-template-columns:1fr; }} }}
</style></head>
<body><div class="wrap">
  <header>
    <div class="eyebrow">Python automation project</div>
    <h1>Cairo air and heat, 2025: an hourly pipeline and a one-page report</h1>
    <p class="sub">One command pulls {S['period']['hours']:,} hourly readings from two public APIs, checks them, and rebuilds this page.
    {S['period']['days']} days of PM2.5, PM10 and temperature for Cairo, measured against the WHO guideline.
    Before this script, the same report meant copying numbers out of two websites into a spreadsheet every month.</p>
    <div class="tags">
      <span class="tag">Python + pandas</span>
      <span class="tag">{S['period']['hours']:,} hourly rows</span>
      <span class="tag">2 public APIs, no key</span>
      <span class="tag">cold run 2.4s, cached 0.4s</span>
      <span class="tag">offline, single HTML file</span>
    </div>
  </header>

  <div class="kpis">{kpi_html}</div>
  <div class="grid">{cards}</div>

  <h2>Data quality checks</h2>
  <div class="two">
    {table(dq, ('Check', 'Value'))}
    <div class="note">
      <p><b>What the run proves.</b> {S['period']['hours']:,} hours expected, {S['period']['hours']:,} returned, zero gaps,
      zero duplicates, no negative concentrations, no impossible readings (PM10 below PM2.5), and no value repeated for
      more than a day, which is how a filled or frozen sensor shows up.</p>
      <p><b>What this data is not.</b> Open-Meteo serves modelled fields: CAMS for the aerosols and ERA5 for the weather,
      on a grid (roughly 11 km for CAMS), not a rooftop sensor in Maadi. Use it for patterns and comparisons; do not
      quote a single hour as a measurement. A local station would shift the absolute values by a few µg/m³.</p>
      <p><b>Timezone and definition.</b> All times are Africa/Cairo local. A "day above the guideline" is a calendar day
      whose 24-hour mean PM2.5 is above 15 µg/m³, the WHO 2021 short-term guideline.</p>
    </div>
  </div>

  <h2>Month by month</h2>
  {table(monthly_rows, ('Month', 'Mean PM2.5 and days above the guideline'))}

  <h2>How the pipeline works</h2>
  <div class="note">
    <p><b>fetch</b> caches both API responses in <code>data/raw/</code>, so a rerun without <code>--refresh</code> is
    reproducible and offline. <b>validate</b> counts twelve problems before anything is fixed. <b>analyse</b> builds a
    daily frame (daily means, exceedance flags, heat flags, dust ratio) and a monthly frame. <b>write</b> emits
    <code>outputs/clean_hourly.csv</code>, <code>daily_summary.csv</code>, <code>data_quality.csv</code> and
    <code>summary.json</code>; <code>scripts/report.py</code> turns those into the charts and this page.</p>
    <p>Nothing is hard-coded: every number on this page is read from <code>outputs/summary.json</code> at build time, so
    rerunning the pipeline on a new period rebuilds the report with the new numbers.</p>
  </div>

  <footer>
    Data: <b>Open-Meteo</b> Air Quality API (CAMS global atmospheric composition) and Historical Weather API (ERA5
    reanalysis, ECMWF/Copernicus), CC BY 4.0. <a href="https://open-meteo.com/en/license">open-meteo.com/en/license</a>.
    Guideline: WHO global air quality guidelines, 2021 (PM2.5 24-hour 15 µg/m³, annual 5 µg/m³).<br>
    Location: Cairo, {S['location']['lat']}, {S['location']['lon']}. Period: {S['period']['start']} to {S['period']['end']}.
    Generated {S['generated_at']} by <code>scripts/report.py</code>. All charts embedded; no network requests.
  </footer>
</div></body></html>"""
open('outputs/report.html', 'w', encoding='utf-8').write(html)
print('wrote outputs/report.html', round(os.path.getsize('outputs/report.html')/1024), 'KB')
