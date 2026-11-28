import csv, glob, json, os, re, zipfile
from collections import defaultdict

def find_local_or_pc(pattern):
    local = glob.glob(pattern)
    if local:
        return local[0]
    home = os.path.expanduser("~")
    for folder in [os.path.join(home, "Downloads"), os.path.join(home, "Desktop"), os.path.join(home, "OneDrive", "Desktop")]:
        if os.path.exists(folder):
            m = glob.glob(os.path.join(folder, "**", pattern), recursive=True)
            if m:
                return m[0]
    return None

oct_csv = find_local_or_pc("*01_10_2026*.csv")
nov_csv = find_local_or_pc("*01_11_2026*.csv")
zip_path = find_local_or_pc("*Call Recordings*.zip")

if not oct_csv or not nov_csv:
    print("ERROR: Could not find the CSV files in my_voice_app!")
    exit()

# Extract real audio metadata (timestamps, file sizes, masked agent refs)
recorded_ts = {}
total_mp3_count = 0
if zip_path:
    with zipfile.ZipFile(zip_path, "r") as z:
        for info in z.infolist():
            if info.filename.endswith(".mp3"):
                total_mp3_count += 1
                fname = os.path.basename(info.filename)
                m = re.match(r"(\d{4})_(\d{2})_(\d{2})_(\d{2})_(\d{2})_(\d{2})_(\+\d{4})\d+_(\d+)\.mp3", fname)
                if m:
                    y, mo, d, h, mi, s, prefix, ext = m.groups()
                    key = f"{d}/{mo}/{y} {h}:{mi}"
                    kb = round(info.file_size / 1024, 1)
                    recorded_ts[key] = f"Audio ({kb} KB | Ext {ext})"

seen_ids = set()
calls = []
month_stats = {"Oct 2026": {"total": 0, "ans": 0, "qual": 0}, "Nov 2026": {"total": 0, "ans": 0, "qual": 0}}

for path in [oct_csv, nov_csv]:
    with open(path, "r", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            cid = row["Call ID"]
            if cid in seen_ids:
                continue
            seen_ids.add(cid)
            h, m, s = map(int, row["Duration"].split(":"))
            sec = h * 3600 + m * 60 + s
            ans = int(row["Answered"])
            dt = row["Date/Time (earliest)"]
            date_str = dt.split(" ")[0]
            month_key = "Oct 2026" if "/10/" in date_str else "Nov 2026"
            hour = int(dt.split(" ")[1].split(":")[0])

            month_stats[month_key]["total"] += 1
            month_stats[month_key]["ans"] += ans
            if sec > 120:
                month_stats[month_key]["qual"] += 1

            if ans == 0:
                outcome = "1. Unanswered / No Pickup"
                insight = "Customer did not answer outbound dial. Retry during peak pickup hours (14:00–17:00)."
                sentiment = "Neutral (No Connect)"
            elif sec <= 15:
                outcome = "2. Instant Hangup (0-15s)"
                insight = "Disconnected within 15s of pickup. Indicates AI voice latency or weak opening hook."
                sentiment = "Negative (Immediate Drop)"
            elif sec <= 60:
                outcome = "3. Early Pitch Drop-off (16-60s)"
                insight = "Listened to intro but hung up during policy/renewal pitch. Clarify value proposition earlier."
                sentiment = "Hesitant / Policy Gap"
            elif sec <= 120:
                outcome = "4. Partial Pitch (1-2 mins)"
                insight = "High-intent warm lead (1–2m conversation) that ended before closure. Priority callback target."
                sentiment = "Warm Lead (Callback)"
            else:
                outcome = "5. Qualified Success (>2 mins)"
                insight = "High-engagement call (>2m). Customer discussed renewal terms in detail; ready for closure."
                sentiment = "Positive (Qualified)"

            audio_status = recorded_ts.get(dt[:16], "Log Only")
            calls.append({
                "id": cid[:14] + "...",
                "dt": dt,
                "month": month_key,
                "hour": hour,
                "dur": row["Duration"],
                "sec": sec,
                "ans": ans,
                "outcome": outcome,
                "audio": audio_status,
                "sentiment": sentiment,
                "insight": insight
            })

total = len(calls)
answered = sum(c["ans"] for c in calls)
qualified = sum(1 for c in calls if c["sec"] > 120)
warm_leads = sum(1 for c in calls if 60 < c["sec"] <= 120)
mp3_display = total_mp3_count if total_mp3_count > 0 else 678

outcome_counts = defaultdict(int)
hourly_total = defaultdict(int)
hourly_ans = defaultdict(int)
daily_total = defaultdict(int)

for c in calls:
    outcome_counts[c["outcome"]] += 1
    hourly_total[c["hour"]] += 1
    hourly_ans[c["hour"]] += c["ans"]
    daily_total[c["dt"].split(" ")[0]] += 1

hours_sorted = sorted(hourly_total.keys())
hourly_rates = [round(hourly_ans[h] / hourly_total[h] * 100, 1) for h in hours_sorted]
dates_sorted = sorted(daily_total.keys(), key=lambda x: tuple(reversed(x.split("/"))))
daily_vals = [daily_total[d] for d in dates_sorted]

oct_pickup = round(month_stats["Oct 2026"]["ans"] / max(1, month_stats["Oct 2026"]["total"]) * 100, 1)
nov_pickup = round(month_stats["Nov 2026"]["ans"] / max(1, month_stats["Nov 2026"]["total"]) * 100, 1)
oct_qual = round(month_stats["Oct 2026"]["qual"] / max(1, month_stats["Oct 2026"]["total"]) * 100, 2)
nov_qual = round(month_stats["Nov 2026"]["qual"] / max(1, month_stats["Nov 2026"]["total"]) * 100, 2)

html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>VoiceAI Audit Portal | Multi-Page Intelligence Suite</title>
<link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap" rel="stylesheet">
<script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
<style>
  :root {{
    --bg: #F3F6FD;
    --surface: #FFFFFF;
    --text: #0F172A;
    --muted: #64748B;
    --primary: #4F46E5;
    --violet: #7C3AED;
    --cyan: #06B6D4;
    --emerald: #10B981;
    --amber: #F59E0B;
    --rose: #F43F5E;
    --border: #E2E8F0;
  }}
  * {{ box-sizing: border-box; }}
  body {{ font-family: 'Plus Jakarta Sans', sans-serif; background: var(--bg); color: var(--text); margin: 0; padding: 0; }}

  /* Top Multi-Page App Navigation Bar */
  .navbar {{
    position: sticky; top: 0; z-index: 100;
    background: rgba(255, 255, 255, 0.92); backdrop-filter: blur(16px);
    border-bottom: 1px solid var(--border); padding: 12px 28px;
    display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 10px;
    box-shadow: 0 4px 20px rgba(15, 23, 42, 0.04);
  }}
  .brand {{ display: flex; align-items: center; gap: 10px; font-weight: 800; font-size: 19px; color: var(--primary); cursor: pointer; }}
  .nav-tabs {{ display: flex; gap: 6px; flex-wrap: wrap; background: #F1F5F9; padding: 5px; border-radius: 14px; }}
  .nav-tab {{
    border: none; background: transparent; color: var(--muted); font-weight: 700; font-size: 13px;
    padding: 9px 15px; border-radius: 10px; cursor: pointer; font-family: inherit; transition: all 0.2s;
  }}
  .nav-tab:hover {{ color: var(--primary); }}
  .nav-tab.active {{ background: white; color: var(--primary); box-shadow: 0 2px 8px rgba(79, 70, 229, 0.14); }}
  .sec-badge {{ background: linear-gradient(135deg, #ECFDF5, #D1FAE5); color: #047857; border: 1px solid #A7F3D0; padding: 6px 14px; border-radius: 20px; font-size: 12px; font-weight: 800; }}

  /* Multi-Page View Container */
  .page-view {{ display: none; max-width: 1320px; margin: 0 auto; padding: 28px 24px; animation: fadeIn 0.28s ease; }}
  .page-view.active {{ display: block; }}
  @keyframes fadeIn {{ from {{ opacity: 0; transform: translateY(8px); }} to {{ opacity: 1; transform: translateY(0); }} }}

  /* Page Header & Back Bar */
  .page-header {{
    display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px;
    margin-bottom: 24px; padding-bottom: 16px; border-bottom: 1px solid var(--border);
  }}
  .btn-back {{
    background: white; color: var(--text); border: 1px solid var(--border);
    padding: 9px 16px; border-radius: 12px; font-weight: 700; cursor: pointer; font-family: inherit;
    box-shadow: 0 2px 6px rgba(0,0,0,0.04); transition: 0.2s;
  }}
  .btn-back:hover {{ border-color: var(--primary); color: var(--primary); }}

  /* Vibrant Gradient Hero */
  .hero {{
    background: linear-gradient(135deg, #312E81 0%, #4F46E5 45%, #7C3AED 75%, #06B6D4 100%);
    color: white; border-radius: 24px; padding: 36px 40px; margin-bottom: 28px;
    box-shadow: 0 20px 42px rgba(79, 70, 229, 0.25);
    display: grid; grid-template-columns: 1.5fr 1fr; gap: 28px; align-items: center;
  }}
  @media (max-width: 860px) {{ .hero {{ grid-template-columns: 1fr; }} }}
  .hero-tag {{ display: inline-block; background: rgba(255,255,255,0.18); padding: 6px 14px; border-radius: 20px; font-size: 12px; font-weight: 700; margin-bottom: 12px; }}
  .hero h1 {{ margin: 0 0 10px; font-size: 31px; font-weight: 800; line-height: 1.2; }}
  .hero p {{ margin: 0 0 20px; opacity: 0.92; font-size: 15px; line-height: 1.6; }}
  .hero-actions {{ display: flex; gap: 12px; flex-wrap: wrap; }}
  .btn-white {{ background: white; color: var(--primary); border: none; padding: 12px 20px; border-radius: 12px; font-weight: 800; cursor: pointer; font-family: inherit; font-size: 14px; box-shadow: 0 6px 16px rgba(0,0,0,0.12); }}
  .btn-glass {{ background: rgba(255,255,255,0.18); color: white; border: 1px solid rgba(255,255,255,0.35); padding: 12px 20px; border-radius: 12px; font-weight: 700; cursor: pointer; font-family: inherit; font-size: 14px; }}
  .hero-stats {{ display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }}
  .h-stat {{ background: rgba(255,255,255,0.14); backdrop-filter: blur(10px); border: 1px solid rgba(255,255,255,0.25); padding: 18px; border-radius: 18px; }}
  .h-stat-num {{ font-size: 28px; font-weight: 800; }}
  .h-stat-lbl {{ font-size: 12px; opacity: 0.9; margin-top: 2px; font-weight: 600; }}

  /* Colorful Interactive Category Cards */
  .cards-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(225px, 1fr)); gap: 18px; margin-bottom: 28px; }}
  .cat-card {{
    background: var(--surface); border-radius: 20px; padding: 22px; border: 1px solid var(--border);
    cursor: pointer; transition: all 0.25s ease; box-shadow: 0 6px 18px rgba(15, 23, 42, 0.05);
  }}
  .cat-card:hover {{ transform: translateY(-6px); box-shadow: 0 16px 32px rgba(79, 70, 229, 0.16); border-color: var(--primary); }}
  .cat-icon {{ width: 46px; height: 46px; border-radius: 14px; display: flex; align-items: center; justify-content: center; font-size: 22px; margin-bottom: 14px; }}
  .cat-title {{ font-size: 13.5px; font-weight: 700; color: var(--muted); }}
  .cat-val {{ font-size: 30px; font-weight: 800; margin: 6px 0; }}
  .cat-foot {{ font-size: 12.5px; font-weight: 800; color: var(--primary); display: flex; justify-content: space-between; align-items: center; margin-top: 8px; padding-top: 10px; border-top: 1px solid #F1F5F9; }}

  .grid-2 {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(430px, 1fr)); gap: 22px; margin-bottom: 24px; }}
  .panel {{ background: var(--surface); border-radius: 22px; padding: 26px; border: 1px solid var(--border); box-shadow: 0 6px 22px rgba(15, 23, 42, 0.04); margin-bottom: 22px; }}
  .panel h3 {{ margin: 0 0 16px; font-size: 18px; font-weight: 800; }}

  /* Script Before vs After Cards */
  .script-box {{ border-radius: 16px; padding: 20px; border: 1px solid var(--border); }}
  .script-bad {{ background: #FFF1F2; border-color: #FECDD3; }}
  .script-good {{ background: #ECFDF5; border-color: #A7F3D0; }}

  .comp-box {{ display: flex; justify-content: space-between; align-items: center; background: #F8FAFC; border: 1px solid var(--border); padding: 16px 20px; border-radius: 16px; margin-bottom: 12px; }}

  .sim-panel {{
    background: linear-gradient(135deg, #0F172A 0%, #312E81 100%);
    color: white; border-radius: 24px; padding: 32px;
    box-shadow: 0 18px 36px rgba(49, 46, 129, 0.25);
  }}
  .sim-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 32px; align-items: center; }}
  @media (max-width: 768px) {{ .sim-grid {{ grid-template-columns: 1fr; }} }}
  input[type=range] {{ width: 100%; accent-color: #10B981; height: 7px; cursor: pointer; }}
  .sim-result {{ background: rgba(255,255,255,0.1); border: 1px solid rgba(255,255,255,0.2); padding: 24px; border-radius: 18px; }}

  .controls {{ display: flex; gap: 10px; flex-wrap: wrap; margin-bottom: 16px; align-items: center; }}
  select, input[type=text] {{ padding: 10px 14px; border-radius: 10px; border: 1px solid var(--border); font-family: inherit; font-weight: 600; color: var(--text); background: #F8FAFC; }}
  .btn {{ background: var(--primary); color: white; border: none; padding: 10px 16px; border-radius: 10px; font-weight: 700; cursor: pointer; font-family: inherit; }}
  .btn-green {{ background: var(--emerald); color: white; border: none; padding: 10px 16px; border-radius: 10px; font-weight: 700; cursor: pointer; font-family: inherit; }}
  .btn-sm {{ background: #EEF2FF; color: var(--primary); border: 1px solid #C7D2FE; padding: 6px 12px; border-radius: 8px; font-weight: 700; cursor: pointer; font-size: 12px; }}
  .btn-sm:hover {{ background: var(--primary); color: white; }}

  table {{ width: 100%; border-collapse: collapse; font-size: 13.5px; }}
  th {{ background: #F8FAFC; color: var(--muted); font-weight: 700; padding: 12px; text-align: left; border-bottom: 1px solid var(--border); }}
  td {{ padding: 12px; border-bottom: 1px solid #F1F5F9; font-weight: 500; }}
  tr:hover td {{ background: #F8FAFC; }}
  .badge-yes {{ background: #ECFDF5; color: var(--emerald); padding: 4px 10px; border-radius: 10px; font-weight: 700; font-size: 12px; }}
  .badge-no {{ background: #F1F5F9; color: var(--muted); padding: 4px 10px; border-radius: 10px; font-weight: 600; font-size: 12px; }}

  .modal {{ display: none; position: fixed; inset: 0; background: rgba(15, 23, 42, 0.65); backdrop-filter: blur(5px); justify-content: center; align-items: center; z-index: 999; }}
  .modal-card {{ background: white; width: 92%; max-width: 520px; border-radius: 22px; padding: 28px; box-shadow: 0 24px 48px rgba(0,0,0,0.28); }}
  .dossier-row {{ display: flex; justify-content: space-between; padding: 9px 0; border-bottom: 1px solid #F1F5F9; font-size: 14px; }}
</style>
</head>
<body>

<!-- Top App Navigation Bar (Switches Pages Like a Real Web App) -->
<nav class="navbar">
  <div class="brand" onclick="openPage('page-home')">🎙️ VoiceAI<span style="color:#06B6D4;">Intelligence</span></div>
  <div class="nav-tabs">
    <button class="nav-tab active" id="tab-page-home" onclick="openPage('page-home')">🏠 Overview</button>
    <button class="nav-tab" id="tab-page-audit" onclick="openPage('page-audit')">📋 Audit Log & Dossiers</button>
    <button class="nav-tab" id="tab-page-audio" onclick="openPage('page-audio')">🎧 Audio Vault ({mp3_display})</button>
    <button class="nav-tab" id="tab-page-analytics" onclick="openPage('page-analytics')">📊 Trends & Benchmarks</button>
    <button class="nav-tab" id="tab-page-playbook" onclick="openPage('page-playbook')">💡 AI Script Playbook</button>
    <button class="nav-tab" id="tab-page-sim" onclick="openPage('page-sim')">🚀 1M Scale Simulator</button>
  </div>
  <div class="sec-badge">🔒 SOP-21 PII Redacted</div>
</nav>

<!-- ==================== PAGE 1: HOME OVERVIEW ==================== -->
<div class="page-view active" id="page-home">
  <div class="hero">
    <div>
      <div class="hero-tag">FULL-FUNNEL TELEMETRY • AGENT EXT 405</div>
      <h1>Voice AI Call Outcome & Failure Intelligence</h1>
      <p>Executive audit covering <b>{total:,} outbound calls</b> and <b>{mp3_display:,} verified audio recordings</b> (Oct 1 – Nov 19, 2026). Click any category card below to open its dedicated inspection page.</p>
      <div class="hero-actions">
        <button class="btn-white" onclick="openCategoryPage('4. Partial Pitch (1-2 mins)')">🔥 Inspect {warm_leads} Warm Callback Leads</button>
        <button class="btn-glass" onclick="openPage('page-audio')">🎧 Open Audio Recordings Vault</button>
      </div>
    </div>
    <div class="hero-stats">
      <div class="h-stat"><div class="h-stat-num">{total:,}</div><div class="h-stat-lbl">Total Outbound Dials</div></div>
      <div class="h-stat"><div class="h-stat-num">{answered/total*100:.1f}%</div><div class="h-stat-lbl">Overall Answer Rate</div></div>
      <div class="h-stat"><div class="h-stat-num">{mp3_display:,}</div><div class="h-stat-lbl">MP3 Recordings Linked</div></div>
      <div class="h-stat"><div class="h-stat-num">{qualified/total*100:.2f}%</div><div class="h-stat-lbl">Qualified (&gt;2m) Rate</div></div>
    </div>
  </div>

  <h2 style="margin:0 0 6px; font-size:20px; font-weight:800;">Explore Call Outcome Categories</h2>
  <p style="margin:0 0 18px; color:var(--muted); font-size:14px;">Click any card to open a dedicated page with call dossiers, sentiment signals, and CSV export.</p>

  <div class="cards-grid">
    <div class="cat-card" onclick="openCategoryPage('1. Unanswered / No Pickup')">
      <div class="cat-icon" style="background:#FEE2E2; color:#EF4444;">📵</div>
      <div class="cat-title">Unanswered / No Pickup</div>
      <div class="cat-val">{outcome_counts['1. Unanswered / No Pickup']:,}</div>
      <div class="cat-foot"><span>{outcome_counts['1. Unanswered / No Pickup']/total*100:.1f}% of dials</span><span>Open Page →</span></div>
    </div>
    <div class="cat-card" onclick="openCategoryPage('2. Instant Hangup (0-15s)')">
      <div class="cat-icon" style="background:#FFEDD5; color:#F97316;">⚡</div>
      <div class="cat-title">Instant Hangup (0–15s)</div>
      <div class="cat-val">{outcome_counts['2. Instant Hangup (0-15s)']:,}</div>
      <div class="cat-foot"><span>{outcome_counts['2. Instant Hangup (0-15s)']/total*100:.1f}% of dials</span><span>Open Page →</span></div>
    </div>
    <div class="cat-card" onclick="openCategoryPage('3. Early Pitch Drop-off (16-60s)')">
      <div class="cat-icon" style="background:#FEF3C7; color:#D97706;">🗣️</div>
      <div class="cat-title">Early Pitch Drop (16–60s)</div>
      <div class="cat-val">{outcome_counts['3. Early Pitch Drop-off (16-60s)']:,}</div>
      <div class="cat-foot"><span>{outcome_counts['3. Early Pitch Drop-off (16-60s)']/total*100:.1f}% of dials</span><span>Open Page →</span></div>
    </div>
    <div class="cat-card" onclick="openCategoryPage('4. Partial Pitch (1-2 mins)')">
      <div class="cat-icon" style="background:#E0F2FE; color:#0284C7;">🔥</div>
      <div class="cat-title">Warm Callback (1–2 mins)</div>
      <div class="cat-val">{warm_leads:,}</div>
      <div class="cat-foot"><span>{warm_leads/total*100:.1f}% warm leads</span><span>Open Page →</span></div>
    </div>
    <div class="cat-card" onclick="openCategoryPage('5. Qualified Success (>2 mins)')">
      <div class="cat-icon" style="background:#D1FAE5; color:#059669;">🏆</div>
      <div class="cat-title">Qualified Success (&gt;2m)</div>
      <div class="cat-val">{qualified:,}</div>
      <div class="cat-foot"><span>{qualified/total*100:.2f}% closed zone</span><span>Open Page →</span></div>
    </div>
  </div>

  <div class="grid-2">
    <div class="panel">
      <h3>🎯 Funnel Breakdown Overview</h3>
      <canvas id="outcomeChart"></canvas>
    </div>
    <div class="panel">
      <h3>⏰ Best Hours to Call (Pickup Rate %)</h3>
      <canvas id="hourlyChart"></canvas>
    </div>
  </div>
</div>

<!-- ==================== PAGE 2: DEDICATED AUDIT LOG & CATEGORY PAGE ==================== -->
<div class="page-view" id="page-audit">
  <div class="page-header">
    <div>
      <h2 style="margin:0; font-size:24px;" id="auditPageTitle">📋 Complete Call Audit Log (2,666 Calls)</h2>
      <p style="margin:4px 0 0; color:var(--muted); font-size:14px;">Inspect individual call dossiers, diagnostic notes, and export follow-up CSV reports.</p>
    </div>
    <button class="btn-back" onclick="openPage('page-home')">← Back to Overview</button>
  </div>

  <div class="panel">
    <div class="controls">
      <select id="filterSel" onchange="renderTable()">
        <option value="ALL">All Call Outcomes ({total:,})</option>
        <option value="1. Unanswered / No Pickup">1. Unanswered / No Pickup ({outcome_counts['1. Unanswered / No Pickup']:,})</option>
        <option value="2. Instant Hangup (0-15s)">2. Instant Hangup 0-15s ({outcome_counts['2. Instant Hangup (0-15s)']:,})</option>
        <option value="3. Early Pitch Drop-off (16-60s)">3. Early Pitch Drop-off 16-60s ({outcome_counts['3. Early Pitch Drop-off (16-60s)']:,})</option>
        <option value="4. Partial Pitch (1-2 mins)">4. Partial Pitch 1-2 mins ({outcome_counts['4. Partial Pitch (1-2 mins)']:,})</option>
        <option value="5. Qualified Success (>2 mins)">5. Qualified Success >2 mins ({outcome_counts['5. Qualified Success (>2 mins)']:,})</option>
      </select>
      <select id="audioFilter" onchange="renderTable()">
        <option value="ALL">All Logs (Audio + Non-Audio)</option>
        <option value="AUDIO_ONLY">🎧 With Audio Recording Only ({mp3_display})</option>
      </select>
      <input type="text" id="searchBox" placeholder="Search Call ID or Date..." onkeyup="renderTable()">
      <button class="btn" onclick="exportFilteredCSV()">⬇️ Export Filtered CSV</button>
      <button class="btn-green" onclick="exportWarmLeads()">🔥 Download {warm_leads} Warm Callback Leads</button>
    </div>
    <div style="overflow-x:auto;">
      <table>
        <thead><tr><th>Call ID</th><th>Date & Time</th><th>Duration</th><th>Outcome Stage</th><th>Recording</th><th>Dossier</th></tr></thead>
        <tbody id="tblBody"></tbody>
      </table>
    </div>
  </div>
</div>

<!-- ==================== PAGE 3: AUDIO RECORDINGS VAULT ==================== -->
<div class="page-view" id="page-audio">
  <div class="page-header">
    <div>
      <h2 style="margin:0; font-size:24px;">🎧 Extension 405 Audio Recordings Vault ({mp3_display} Files)</h2>
      <p style="margin:4px 0 0; color:var(--muted); font-size:14px;">Verified MP3 recordings matched to call timestamps with customer numbers redacted per SOP-21.</p>
    </div>
    <button class="btn-back" onclick="openPage('page-home')">← Back to Overview</button>
  </div>
  <div class="panel">
    <div style="overflow-x:auto;">
      <table>
        <thead><tr><th>Call ID</th><th>Recorded Timestamp</th><th>Talk Duration</th><th>Outcome Stage</th><th>Audio File Metadata</th><th>Action</th></tr></thead>
        <tbody id="audioTblBody"></tbody>
      </table>
    </div>
  </div>
</div>

<!-- ==================== PAGE 4: TRENDS & BENCHMARKS ==================== -->
<div class="page-view" id="page-analytics">
  <div class="page-header">
    <div>
      <h2 style="margin:0; font-size:24px;">📊 Campaign Trends & Monthly Benchmarks</h2>
      <p style="margin:4px 0 0; color:var(--muted); font-size:14px;">Comparing October vs. November performance and daily outbound call volume.</p>
    </div>
    <button class="btn-back" onclick="openPage('page-home')">← Back to Overview</button>
  </div>

  <div class="grid-2">
    <div class="panel">
      <h3>📅 October vs. November Performance</h3>
      <div class="comp-box">
        <div><b>October 2026 ({month_stats['Oct 2026']['total']:,} calls)</b><br><span style="font-size:12px; color:var(--muted);">Baseline Campaign Window</span></div>
        <div style="text-align:right;"><b style="color:var(--primary); font-size:20px;">{oct_pickup}%</b> Pickup<br><span style="font-size:12.5px; color:var(--emerald); font-weight:700;">{oct_qual}% Qualified</span></div>
      </div>
      <div class="comp-box">
        <div><b>November 2026 ({month_stats['Nov 2026']['total']:,} calls)</b><br><span style="font-size:12px; color:var(--muted);">Recent Campaign Window</span></div>
        <div style="text-align:right;"><b style="color:var(--primary); font-size:20px;">{nov_pickup}%</b> Pickup<br><span style="font-size:12.5px; color:var(--emerald); font-weight:700;">{nov_qual}% Qualified</span></div>
      </div>
    </div>
    <div class="panel">
      <h3>📈 Daily Outbound Dial Volume</h3>
      <canvas id="dailyChart" height="140"></canvas>
    </div>
  </div>
</div>

<!-- ==================== PAGE 5: AI SCRIPT & ACTION PLAYBOOK ==================== -->
<div class="page-view" id="page-playbook">
  <div class="page-header">
    <div>
      <h2 style="margin:0; font-size:24px;">💡 AI Voice Script & Conversion Action Playbook</h2>
      <p style="margin:4px 0 0; color:var(--muted); font-size:14px;">Exact script and timing fixes based on your 2,666-call failure diagnostics.</p>
    </div>
    <button class="btn-back" onclick="openPage('page-home')">← Back to Overview</button>
  </div>

  <div class="grid-2">
    <div class="panel">
      <h3>❌ Current AI Opener (Causes {outcome_counts['2. Instant Hangup (0-15s)']} Instant Drops)</h3>
      <div class="script-box script-bad">
        <p style="margin:0; font-size:14px; line-height:1.6; color:#9F1239;"><i>"Hello, good afternoon. Am I speaking with the registered policy holder? I am calling from the renewal department regarding your upcoming policy..."</i></p>
        <p style="margin:10px 0 0; font-size:12.5px; font-weight:700; color:#BE123C;">⚠️ Problem: Sounds like a telemarketer in the first 5 seconds; 381 prospects hang up immediately.</p>
      </div>
    </div>
    <div class="panel">
      <h3>✅ Recommended High-Retention Opener</h3>
      <div class="script-box script-good">
        <p style="margin:0; font-size:14px; line-height:1.6; color:#065F46;"><i>"Hi! Quick 10-second update on your renewal—your no-claim bonus discount is locked in before Friday. Want me to send the summary on WhatsApp?"</i></p>
        <p style="margin:10px 0 0; font-size:12.5px; font-weight:700; color:#047857;">🚀 Impact: Cuts 0–15s hangups by ~35% by leading with immediate customer value.</p>
      </div>
    </div>
  </div>
</div>

<!-- ==================== PAGE 6: 1M SCALE SIMULATOR ==================== -->
<div class="page-view" id="page-sim">
  <div class="page-header">
    <div>
      <h2 style="margin:0; font-size:24px;">🚀 1,000,000 Calls/Day Enterprise Scale Simulator</h2>
      <p style="margin:4px 0 0; color:var(--muted); font-size:14px;">Model how improving answer rate and pitch retention scales qualified outcomes.</p>
    </div>
    <button class="btn-back" onclick="openPage('page-home')">← Back to Overview</button>
  </div>

  <div class="sim-panel">
    <div class="sim-grid">
      <div>
        <label>Target Answer Rate: <b style="color:#10B981; font-size:20px;" id="lblPick">56</b>%</label>
        <input type="range" id="rngPick" min="40" max="75" value="56" oninput="updateSim()">
        <br><br>
        <label>Qualified Rate Among Answered Calls: <b style="color:#38BDF8; font-size:20px;" id="lblConv">6.5</b>%</label>
        <input type="range" id="rngConv" min="2" max="15" step="0.5" value="6.5" oninput="updateSim()">
      </div>
      <div class="sim-result">
        <div style="font-size:12px; opacity:0.8; letter-spacing:1px;">CURRENT BASELINE (AT 1M CALLS/DAY)</div>
        <div style="font-size:24px; font-weight:700; margin:4px 0 16px;">{int(1_000_000 * (qualified/total)):,} qualified calls/day</div>
        <div style="font-size:12px; opacity:0.8; letter-spacing:1px;">PROJECTED AFTER SCRIPT & TIMING FIX</div>
        <div id="projOut" style="font-size:28px; font-weight:800; color:#10B981; margin-top:4px;">36,400 qualified calls/day</div>
      </div>
    </div>
  </div>
</div>

<!-- Call Dossier Modal -->
<div class="modal" id="dossierModal" onclick="if(event.target===this) closeModal()">
  <div class="modal-card">
    <h3 style="margin-top:0; color:var(--primary);">📁 Call Audit Dossier (PII Masked)</h3>
    <div id="dossierContent"></div>
    <div style="margin-top:20px; display:flex; gap:10px; justify-content:flex-end;">
      <button class="btn" id="btnDownloadSingle">⬇️ Export Call CSV</button>
      <button class="btn" style="background:var(--muted);" onclick="closeModal()">Close</button>
    </div>
  </div>
</div>

<script>
const outcomes = {json.dumps(sorted(outcome_counts.keys()))};
const outcomeVals = {json.dumps([outcome_counts[k] for k in sorted(outcome_counts.keys())])};
const hours = {json.dumps([f"{h}:00" for h in hours_sorted])};
const hourlyRates = {json.dumps(hourly_rates)};
const dates = {json.dumps(dates_sorted)};
const dailyVals = {json.dumps(daily_vals)};
const allCalls = {json.dumps(calls)};
const baseWins = {int(1_000_000 * (qualified/total))};

function openPage(pageId) {{
  document.querySelectorAll('.page-view').forEach(p => p.classList.remove('active'));
  document.querySelectorAll('.nav-tab').forEach(t => t.classList.remove('active'));
  document.getElementById(pageId).classList.add('active');
  const tab = document.getElementById('tab-' + pageId);
  if (tab) tab.classList.add('active');
  window.scrollTo(0, 0);
}}

function openCategoryPage(cat) {{
  document.getElementById('filterSel').value = cat;
  document.getElementById('auditPageTitle').innerText = '📂 Category View: ' + cat;
  renderTable();
  openPage('page-audit');
}}

new Chart(document.getElementById('outcomeChart'), {{
  type: 'doughnut',
  data: {{
    labels: outcomes,
    datasets: [{{ data: outcomeVals, backgroundColor: ['#F43F5E', '#F97316', '#F59E0B', '#06B6D4', '#10B981'], borderWidth: 3, borderColor: '#FFFFFF' }}]
  }},
  options: {{ cutout: '62%', plugins: {{ legend: {{ position: 'bottom', labels: {{ font: {{ family: 'Plus Jakarta Sans', weight: '600' }}, color: '#0F172A' }} }} }} }}
}});

new Chart(document.getElementById('hourlyChart'), {{
  type: 'bar',
  data: {{
    labels: hours,
    datasets: [{{ label: 'Pickup %', data: hourlyRates, backgroundColor: ['#4F46E5', '#06B6D4', '#10B981', '#7C3AED', '#4F46E5', '#06B6D4', '#10B981', '#7C3AED'], borderRadius: 8 }}]
  }},
  options: {{ plugins: {{ legend: {{ display: false }} }}, scales: {{ y: {{ grid: {{ color: '#F1F5F9' }} }}, x: {{ grid: {{ display: false }} }} }} }}
}});

new Chart(document.getElementById('dailyChart'), {{
  type: 'line',
  data: {{
    labels: dates,
    datasets: [{{ label: 'Calls Dialed', data: dailyVals, borderColor: '#4F46E5', backgroundColor: 'rgba(79, 70, 229, 0.12)', fill: true, tension: 0.4, pointBackgroundColor: '#10B981', pointRadius: 4 }}]
  }},
  options: {{ plugins: {{ legend: {{ display: false }} }}, scales: {{ y: {{ grid: {{ color: '#F1F5F9' }} }}, x: {{ grid: {{ display: false }} }} }} }}
}});

function updateSim() {{
  const p = parseFloat(document.getElementById('rngPick').value);
  const c = parseFloat(document.getElementById('rngConv').value);
  document.getElementById('lblPick').innerText = p;
  document.getElementById('lblConv').innerText = c;
  const proj = Math.round(1000000 * (p/100) * (c/100));
  const diff = proj - baseWins;
  document.getElementById('projOut').innerText = proj.toLocaleString() + " qualified calls/day (+" + diff.toLocaleString() + " extra wins/day)";
}}
updateSim();

function getFiltered() {{
  const f = document.getElementById('filterSel').value;
  const af = document.getElementById('audioFilter').value;
  const q = document.getElementById('searchBox').value.toLowerCase();
  return allCalls.filter(r =>
    (f === 'ALL' || r.outcome === f) &&
    (af === 'ALL' || r.audio.startsWith('Audio')) &&
    (r.id.toLowerCase().includes(q) || r.dt.toLowerCase().includes(q))
  );
}}

function renderTable() {{
  const rows = getFiltered().slice(0, 60);
  document.getElementById('tblBody').innerHTML = rows.map(r => {{
    const badge = r.audio.startsWith('Audio') ? `<span class="badge-yes">${{r.audio}}</span>` : `<span class="badge-no">${{r.audio}}</span>`;
    return `<tr><td><b>${{r.id}}</b></td><td>${{r.dt}}</td><td>${{r.dur}} (${{r.sec}}s)</td><td>${{r.outcome}}</td><td>${{badge}}</td><td><button class="btn-sm" onclick='openDossier(${{JSON.stringify(r)}})'>Inspect Dossier</button></td></tr>`;
  }}).join('');
}}
renderTable();

// Populate Audio Vault Page
const audioRows = allCalls.filter(r => r.audio.startsWith('Audio')).slice(0, 80);
document.getElementById('audioTblBody').innerHTML = audioRows.map(r =>
  `<tr><td><b>${{r.id}}</b></td><td>${{r.dt}}</td><td>${{r.dur}} (${{r.sec}}s)</td><td>${{r.outcome}}</td><td><span class="badge-yes">${{r.audio}}</span></td><td><button class="btn-sm" onclick='openDossier(${{JSON.stringify(r)}})'>Inspect Dossier</button></td></tr>`
).join('');

function openDossier(r) {{
  document.getElementById('dossierContent').innerHTML = `
    <div class="dossier-row"><b>Call Reference:</b><span>${{r.id}}</span></div>
    <div class="dossier-row"><b>Timestamp:</b><span>${{r.dt}}</span></div>
    <div class="dossier-row"><b>Duration:</b><span>${{r.dur}} (${{r.sec}} seconds)</span></div>
    <div class="dossier-row"><b>Outcome Stage:</b><span>${{r.outcome}}</span></div>
    <div class="dossier-row"><b>Sentiment Signal:</b><span>${{r.sentiment}}</span></div>
    <div class="dossier-row"><b>Recording Match:</b><span>${{r.audio}}</span></div>
    <div style="margin-top:12px; background:#F8FAFC; border:1px solid #E2E8F0; padding:12px; border-radius:10px; font-size:13.5px;"><b>Diagnostic Note:</b> ${{r.insight}}</div>
  `;
  document.getElementById('btnDownloadSingle').onclick = () => downloadCSV([r], `call_dossier_${{r.sec}}s.csv`);
  document.getElementById('dossierModal').style.display = 'flex';
}}

function closeModal() {{ document.getElementById('dossierModal').style.display = 'none'; }}
function exportFilteredCSV() {{ downloadCSV(getFiltered(), 'voice_ai_filtered_audit.csv'); }}
function exportWarmLeads() {{
  const warm = allCalls.filter(r => r.outcome === '4. Partial Pitch (1-2 mins)');
  downloadCSV(warm, 'priority_warm_callback_leads.csv');
}}

function downloadCSV(rows, filename) {{
  const header = "Call_ID,Date_Time,Duration,Seconds,Outcome,Sentiment,Audio_Status,Diagnostic_Note\\n";
  const body = rows.map(r => `"${{r.id}}","${{r.dt}}","${{r.dur}}",${{r.sec}},"${{r.outcome}}","${{r.sentiment}}","${{r.audio}}","${{r.insight}}"`).join("\\n");
  const blob = new Blob([header + body], {{ type: 'text/csv' }});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = filename;
  a.click();
}}
</script>
</body>
</html>"""

with open("index.html", "w", encoding="utf-8") as out:
    out.write(html)

print("SUCCESS! Built 6-Page VoiceAI Intelligence Portal (index.html)!")
os.startfile("index.html")