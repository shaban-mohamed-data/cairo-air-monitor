#!/usr/bin/env python3
"""Cairo air-quality and heat pipeline.

fetch  -> cache the raw API responses in data/raw/
clean  -> one hourly frame, with every data-quality problem counted
analyse-> monthly and hourly summaries, WHO exceedance days, heat days
write  -> outputs/clean_hourly.csv, outputs/summary.json, outputs/data_quality.csv

Run:  python scripts/pipeline.py            (uses the cache when it exists)
      python scripts/pipeline.py --refresh  (re-downloads from the APIs)
"""
import argparse, json, os, sys, time
from datetime import datetime, timedelta
import pandas as pd
import requests

LAT, LON = 30.0444, 31.2357          # Cairo
START, END = '2025-01-01', '2025-12-31'
TZ = 'Africa/Cairo'
RAW = 'data/raw'
WHO_PM25_24H = 15.0                  # WHO 2021 guideline, 24-hour mean, ug/m3

AIR_URL = 'https://air-quality-api.open-meteo.com/v1/air-quality'
WX_URL = 'https://archive-api.open-meteo.com/v1/archive'

def fetch(refresh=False):
    os.makedirs(RAW, exist_ok=True)
    jobs = [
        ('air_quality.json', AIR_URL, {'hourly': 'pm2_5,pm10', 'start_date': START,
                                       'end_date': END, 'timezone': TZ}),
        ('weather.json', WX_URL, {'hourly': 'temperature_2m,relative_humidity_2m,wind_speed_10m,precipitation',
                                  'start_date': START, 'end_date': END, 'timezone': TZ}),
    ]
    for name, url, params in jobs:
        path = os.path.join(RAW, name)
        if os.path.exists(path) and not refresh:
            print(f'  cache hit  {name}')
            continue
        t0 = time.time()
        r = requests.get(url, params={'latitude': LAT, 'longitude': LON, **params}, timeout=60)
        r.raise_for_status()
        with open(path, 'w') as f:
            f.write(r.text)
        print(f'  fetched    {name}  {len(r.content)/1024:.0f} KB  {time.time()-t0:.1f}s')

def load():
    air = json.load(open(f'{RAW}/air_quality.json'))
    wx = json.load(open(f'{RAW}/weather.json'))
    a = pd.DataFrame(air['hourly']).rename(columns={'time': 'ts'})
    w = pd.DataFrame(wx['hourly']).rename(columns={'time': 'ts'})
    df = a.merge(w, on='ts', how='outer').sort_values('ts').reset_index(drop=True)
    df['ts'] = pd.to_datetime(df['ts'])
    return df, air, wx

def validate(df):
    """Count every problem before fixing it. Nothing is dropped silently."""
    expected = pd.date_range(f'{START} 00:00', f'{END} 23:00', freq='h')
    checks = []
    checks.append(('rows returned', len(df)))
    checks.append(('hours expected for the period', len(expected)))
    checks.append(('duplicate timestamps', int(df['ts'].duplicated().sum())))
    missing_hours = sorted(set(expected) - set(df['ts']))
    checks.append(('missing hours', len(missing_hours)))
    checks.append(('pm2_5 nulls', int(df['pm2_5'].isna().sum())))
    checks.append(('pm10 nulls', int(df['pm10'].isna().sum())))
    checks.append(('temperature nulls', int(df['temperature_2m'].isna().sum())))
    checks.append(('negative pm2_5 values', int((df['pm2_5'] < 0).sum())))
    checks.append(('pm10 < pm2_5 hours (physically impossible)', int((df['pm10'] < df['pm2_5']).sum())))
    # a value repeated for more than 24 consecutive hours is a model fill, not weather
    flat = 0
    for col in ('pm2_5', 'pm10', 'temperature_2m'):
        s = df[col]
        run = (s != s.shift()).cumsum()
        sizes = s.groupby(run).transform('size')
        flat += int(((sizes > 24) & s.notna()).sum())
    checks.append(('hours in a >24h flat run (filled values)', flat))
    checks.append(('temperature above 45 C', int((df['temperature_2m'] > 45).sum())))
    checks.append(('temperature below 0 C', int((df['temperature_2m'] < 0).sum())))
    return pd.DataFrame(checks, columns=['check', 'value']), missing_hours

def analyse(df):
    df = df.copy()
    df['date'] = df['ts'].dt.date
    df['month'] = df['ts'].dt.strftime('%Y-%m')
    df['hour'] = df['ts'].dt.hour
    daily = df.groupby('date').agg(pm25=('pm2_5', 'mean'), pm10=('pm10', 'mean'),
                                   tmean=('temperature_2m', 'mean'),
                                   tmax=('temperature_2m', 'max'),
                                   wind=('wind_speed_10m', 'mean')).reset_index()
    daily['above_who'] = daily['pm25'] > WHO_PM25_24H
    daily['hot'] = daily['tmax'] >= 35
    daily['hot_and_dirty'] = daily['above_who'] & daily['hot']
    daily['dusty'] = (daily['pm10'] / daily['pm25']) > 3

    monthly = df.groupby('month').agg(pm25=('pm2_5', 'mean'), pm10=('pm10', 'mean'),
                                      tmean=('temperature_2m', 'mean'),
                                      tmax=('temperature_2m', 'max'),
                                      wind=('wind_speed_10m', 'mean'),
                                      rain=('precipitation', 'sum')).reset_index()
    daily['month'] = pd.to_datetime(daily['date']).dt.strftime('%Y-%m')
    exceed = daily.groupby('month').agg(days=('date', 'count'), above=('above_who', 'sum'),
                                     hot=('hot', 'sum'), hot_and_dirty=('hot_and_dirty', 'sum')).reset_index()
    monthly = monthly.merge(exceed, on='month', how='left')

    hourly = df.groupby('hour').agg(pm25=('pm2_5', 'mean'), pm10=('pm10', 'mean'),
                                    wind=('wind_speed_10m', 'mean')).reset_index()
    corr_wind = df[['pm2_5', 'wind_speed_10m']].corr().iloc[0, 1]

    summary = {
        'generated_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'location': {'name': 'Cairo', 'lat': LAT, 'lon': LON, 'timezone': TZ},
        'period': {'start': START, 'end': END, 'hours': int(len(df)), 'days': int(len(daily))},
        'kpis': {
            'pm25_mean': round(float(df['pm2_5'].mean()), 1),
            'pm25_median': round(float(df['pm2_5'].median()), 1),
            'pm25_max_daily': round(float(daily['pm25'].max()), 1),
            'pm25_max_hour': round(float(df['pm2_5'].max()), 1),
            'pm10_mean': round(float(df['pm10'].mean()), 1),
            'days_above_who': int(daily['above_who'].sum()),
            'days_above_who_pct': round(100 * daily['above_who'].mean(), 1),
            'days_below_who': int((~daily['above_who']).sum()),
            'worst_day': str(daily.loc[daily['pm25'].idxmax(), 'date']),
            'worst_day_pm25': round(float(daily['pm25'].max()), 1),
            'best_day': str(daily.loc[daily['pm25'].idxmin(), 'date']),
            'best_day_pm25': round(float(daily['pm25'].min()), 1),
            'tmean_year': round(float(df['temperature_2m'].mean()), 1),
            'tmax_year': round(float(df['temperature_2m'].max()), 1),
            'tmax_date': str(df.loc[df['temperature_2m'].idxmax(), 'ts']),
            'days_35c_plus': int(daily['hot'].sum()),
            'hot_and_dirty_days': int(daily['hot_and_dirty'].sum()),
            'dust_days': int(daily['dusty'].sum()),
            'rain_mm': round(float(df['precipitation'].sum()), 1),
            'wind_mean': round(float(df['wind_speed_10m'].mean()), 1),
            'corr_pm25_wind': round(float(corr_wind), 2),
            'peak_hour': int(hourly.loc[hourly['pm25'].idxmax(), 'hour']),
            'cleanest_hour': int(hourly.loc[hourly['pm25'].idxmin(), 'hour']),
            'peak_hour_pm25': round(float(hourly['pm25'].max()), 1),
            'cleanest_hour_pm25': round(float(hourly['pm25'].min()), 1),
        },
        'monthly': monthly.round(2).to_dict(orient='records'),
        'hourly': hourly.round(2).to_dict(orient='records'),
        'worst_days': daily.nlargest(5, 'pm25').assign(date=lambda d: d['date'].astype(str)).round(1).to_dict(orient='records'),
    }
    return df, daily, summary

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--refresh', action='store_true')
    a = ap.parse_args()
    t0 = time.time()
    print('1/4 fetch')
    fetch(a.refresh)
    print('2/4 load + validate')
    df, air, wx = load()
    checks, missing_hours = validate(df)
    print('3/4 analyse')
    df, daily, summary = analyse(df)
    print('4/4 write outputs')
    os.makedirs('outputs', exist_ok=True)
    df[['ts', 'pm2_5', 'pm10', 'temperature_2m', 'relative_humidity_2m',
        'wind_speed_10m', 'precipitation']].to_csv('outputs/clean_hourly.csv', index=False)
    daily.to_csv('outputs/daily_summary.csv', index=False)
    checks.to_csv('outputs/data_quality.csv', index=False)
    summary['data_quality'] = checks.to_dict(orient='records')
    summary['missing_hours'] = [str(m) for m in missing_hours[:50]]
    summary['runtime_seconds'] = round(time.time() - t0, 1)
    summary['sources'] = {
        'air_quality': 'Open-Meteo Air Quality API (CAMS global atmospheric composition)',
        'weather': 'Open-Meteo Historical Weather API (ERA5 reanalysis, ECMWF/Copernicus)',
        'licence': 'CC BY 4.0, https://open-meteo.com/en/license',
    }
    json.dump(summary, open('outputs/summary.json', 'w'), indent=2)
    print(json.dumps(summary['kpis'], indent=2))
    print(f"done in {summary['runtime_seconds']}s")

if __name__ == '__main__':
    main()
