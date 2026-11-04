#!/usr/bin/env python3
"""Build AIMarket School static site (EN + RU/ES/FR/ZH).

Default (nested under ecosystem landing):
  python3 school/build.py
  → ecosystem-landing/school/ + ecosystem-landing/{lang}/school/

Dedicated edu portal (edu.modelmarket.dev at site root):
  SEO_BASE_URL=https://edu.modelmarket.dev SCHOOL_MOUNT= SCHOOL_OUT=edu-landing \\
    LEARN_BASE=https://modeldev.modelmarket.dev python3 school/build.py
  → edu-landing/ + edu-landing/{lang}/
"""

from __future__ import annotations

import html
import json
import os
import shutil
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError as exc:  # pragma: no cover
    raise SystemExit("PyYAML required: pip install pyyaml") from exc

ROOT = Path(__file__).resolve().parents[1]
SCHOOL = Path(__file__).resolve().parent
NB_OUT = SCHOOL / "notebooks"
BASE = os.environ.get("SEO_BASE_URL", "https://modeldev.modelmarket.dev").rstrip("/")
LEARN_BASE = os.environ.get("LEARN_BASE", "https://modeldev.modelmarket.dev").rstrip("/")
COURSES = "https://alexar76.github.io/aimarket-courses"
GITHUB_NB = "https://colab.research.google.com/github/alexar76/aimarket-school/blob/main/notebooks"
LANGS = ("en", "ru", "es", "fr", "zh")
# URL mount segment: "school" (default → /school/…) or "" for site-root edu portal
MOUNT = os.environ.get("SCHOOL_MOUNT", "school").strip().strip("/")
OUT_ROOT = Path(os.environ.get("SCHOOL_OUT", str(ROOT / "ecosystem-landing")))
if not OUT_ROOT.is_absolute():
    OUT_ROOT = ROOT / OUT_ROOT

# Canonical home of the lessons. The nested mirror (modeldev…/school/) serves
# byte-identical pages, so it must canonicalize here instead of competing with
# the portal in the index.
CANON_BASE = os.environ.get("SCHOOL_CANONICAL_BASE", "https://edu.modelmarket.dev").rstrip("/")
CANON_MOUNT = os.environ.get("SCHOOL_CANONICAL_MOUNT", "").strip().strip("/")

# Hub endpoints used by the browser "Try it" demos. HUB_PROXY is a same-origin
# nginx bridge (deploy/nginx/{edu,modeldev}…conf). The client does NOT fall back
# to a cross-origin public hub call — that is the CORS "Failed to fetch" footgun.
HUB_PUBLIC = os.environ.get("SCHOOL_HUB_URL", "https://modelmarket.dev").rstrip("/")
HUB_PROXY = os.environ.get("SCHOOL_HUB_PROXY", "/hub").rstrip("/")
# Where a learner connects their own agent and gets a prepaid key.
MCP_URL = f"{HUB_PUBLIC}/mcp"
AGENT_CMD = f"claude mcp add --transport http aimarket {MCP_URL}"
ORACLE_FAMILY = os.environ.get(
    "SCHOOL_ORACLE_URL", "https://oracles.modelmarket.dev/family"
).rstrip("/")
# Optional local mp4 under school/docs/clips/ is NO LONGER preferred — real
# lesson video is YouTube Shorts/Longs from lessons.yaml (youtube_short / youtube_long).
# Canvas playReel stays as a motion fallback when a lesson has no YouTube id yet.
CLIPS_SRC = SCHOOL / "docs" / "clips"
CLIPS_DIR_NAME = "clips"
# On-ramp spine: discover → pay → warden → academy publish (not catalog order).
SPINE_IDS = (
    "agents-in-5-min",
    "ai-pays-ai",
    "poison-check",
)

# og:image assets copied into the site (per-lesson reel still + portal hero).
OG_DIR_NAME = "og"
OG_PORTAL = "portal.png"

# What the previous build generated — lets the site-root cleanup remove pages of
# renamed/deleted lessons without touching anything it does not own.
MANIFEST_NAME = ".school-build.json"


CSS = r"""
:root {
  --ink: #eef3ff;
  --muted: #8b9bb8;
  --faint: #5a6a86;
  --bg: #03060f;
  --bg2: #070d1c;
  --lime: #b8f23a;
  --lime2: #8fd41a;
  --ice: #7ee7ff;
  --hot: #ff5a36;
  --nebula: #1a3a5c;
  --line: rgba(126, 231, 255, 0.14);
  --head: "Syne", system-ui, sans-serif;
  --body: "IBM Plex Sans", system-ui, sans-serif;
  --max: 1100px;
}
* { box-sizing: border-box; }
html { scroll-behavior: smooth; }
body {
  margin: 0; background: var(--bg); color: var(--ink);
  font-family: var(--body); font-size: 17px; line-height: 1.5;
  min-height: 100vh; overflow-x: hidden;
}
a { color: var(--lime); text-decoration: none; }
a:hover { color: #fff; }
.wrap { width: min(var(--max), calc(100% - 32px)); margin: 0 auto; position: relative; z-index: 2; }
nav {
  position: sticky; top: 0; z-index: 30;
  backdrop-filter: blur(14px);
  background: rgba(3, 6, 15, 0.78);
  border-bottom: 1px solid var(--line);
}
nav .row { display: flex; align-items: center; justify-content: space-between; gap: 12px; min-height: 58px; flex-wrap: wrap; }
.brand { font-family: var(--head); font-weight: 800; letter-spacing: -0.03em; color: var(--ink); font-size: 1.05rem; }
.brand span { color: var(--lime); }
.nav-links { display: flex; gap: 12px; flex-wrap: wrap; align-items: center; font-size: 0.88rem; }
.nav-links a { color: var(--muted); }
.nav-links a:hover, .nav-links a[aria-current] { color: var(--lime); }
.nav-links a.nav-key { color: #081208; background: var(--lime); padding: 4px 11px; border-radius: 999px; font-weight: 600; }
.nav-links a.nav-key:hover { background: #d4ff5c; color: #081208; }
.copy-row { display: flex; flex-wrap: wrap; gap: 8px; align-items: flex-start; }
.copy-row pre { flex: 1 1 260px; margin: 0; }
.lang-switch { display: flex; gap: 4px; align-items: center; }
.lang-switch a {
  font-size: 0.72rem; letter-spacing: 0.06em; text-transform: uppercase;
  color: var(--faint); padding: 4px 6px; border: 1px solid transparent; border-radius: 3px;
}
.lang-switch a[aria-current] { color: var(--ice); border-color: var(--line); }
.lang-switch a:hover { color: var(--ink); }

/* —— cosmic portal hero —— */
.hero-cosmic {
  position: relative; isolation: isolate;
  min-height: min(92vh, 760px);
  display: flex; align-items: flex-end;
  padding: 0 0 56px;
  border-bottom: 1px solid var(--line);
  overflow: hidden;
}
.hero-cosmic .sky {
  position: absolute; inset: 0; z-index: 0;
  background:
    radial-gradient(ellipse 70% 55% at 70% 20%, rgba(26, 58, 92, 0.55), transparent 60%),
    radial-gradient(ellipse 45% 40% at 15% 70%, rgba(184, 242, 58, 0.12), transparent 55%),
    radial-gradient(ellipse 50% 35% at 85% 80%, rgba(255, 90, 54, 0.14), transparent 50%),
    linear-gradient(180deg, #010309 0%, #03060f 55%, #050a16 100%);
}
.hero-cosmic canvas#cosmos {
  position: absolute; inset: 0; width: 100%; height: 100%; z-index: 1; display: block;
}
.hero-cosmic .veil {
  position: absolute; inset: 0; z-index: 1; pointer-events: none;
  background: linear-gradient(180deg, transparent 40%, rgba(3,6,15,0.75) 78%, var(--bg) 100%);
}
.hero-cosmic .wrap { z-index: 2; padding-top: clamp(72px, 14vh, 120px); }
.eyebrow {
  font-size: 0.78rem; letter-spacing: 0.16em; text-transform: uppercase;
  color: var(--ice); font-weight: 600; margin: 0 0 16px;
}
.hero-cosmic .brand-hero {
  font-family: var(--head); font-weight: 800;
  font-size: clamp(2.6rem, 8vw, 4.4rem); line-height: 0.95;
  letter-spacing: -0.045em; margin: 0 0 18px; max-width: 12ch;
  text-shadow: 0 0 40px rgba(184,242,58,0.25);
}
.hero-cosmic .brand-hero span { color: var(--lime); }
.hero-cosmic h1 {
  font-family: var(--head); font-weight: 800;
  font-size: clamp(1.35rem, 3.2vw, 1.85rem); line-height: 1.15;
  letter-spacing: -0.03em; margin: 0 0 12px; max-width: 22ch;
  color: var(--ink);
}
.hero-cosmic .lede { color: var(--muted); max-width: 40ch; margin: 0 0 28px; font-size: 1.05rem; }
.ctas { display: flex; flex-wrap: wrap; gap: 10px; }
.btn {
  display: inline-flex; align-items: center; justify-content: center;
  padding: 12px 18px; border-radius: 4px; font-weight: 700; font-size: 0.95rem;
  border: 1px solid transparent; cursor: pointer; font-family: var(--body);
}
.btn-primary { background: var(--lime); color: #081208; }
.btn-primary:hover { background: #d4ff5c; color: #081208; }
.btn-ghost { border-color: var(--line); color: var(--ink); background: rgba(7,13,28,0.55); }
.btn-ghost:hover { border-color: var(--ice); color: var(--ice); }
.btn-hot { background: var(--hot); color: #fff; }
.btn-hot:hover { filter: brightness(1.08); color: #fff; }

.catalog-head {
  padding: 48px 0 8px;
  font-family: var(--head); font-weight: 800; font-size: 1.15rem;
  letter-spacing: -0.02em; color: var(--muted);
}
.grid {
  display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
  gap: 14px; padding: 16px 0 72px;
}
.card {
  display: flex; flex-direction: column; gap: 8px;
  padding: 20px 18px 18px; border: 1px solid var(--line);
  background:
    linear-gradient(155deg, rgba(126,231,255,0.07), transparent 45%),
    linear-gradient(320deg, rgba(184,242,58,0.05), transparent 40%),
    var(--bg2);
  min-height: 188px; transition: border-color .18s, transform .18s, box-shadow .18s;
  position: relative; overflow: hidden;
}
.card::before {
  content: ""; position: absolute; top: -20%; right: -15%; width: 90px; height: 90px;
  background: radial-gradient(circle, rgba(184,242,58,0.18), transparent 70%);
  pointer-events: none;
}
.card:hover {
  border-color: rgba(184,242,58,0.55);
  transform: translateY(-3px);
  box-shadow: 0 12px 40px rgba(0,0,0,0.35), 0 0 24px rgba(126,231,255,0.08);
}
.card .num {
  font-family: var(--head); font-size: 0.78rem; color: var(--ice); letter-spacing: 0.1em;
}
.card h3 {
  font-family: var(--head); font-size: 1.22rem; letter-spacing: -0.02em;
  margin: 0; line-height: 1.15; color: var(--ink);
}
.card p { margin: 0; color: var(--muted); font-size: 0.92rem; flex: 1; }
.card .meta { font-size: 0.78rem; color: var(--faint); }

.section { padding: 40px 0 64px; }
.lesson-hero h1 {
  font-family: var(--head); font-weight: 800;
  font-size: clamp(1.9rem, 4.5vw, 2.8rem); letter-spacing: -0.03em;
  margin: 0 0 10px; line-height: 1.05; max-width: 16ch;
}
.layout {
  display: grid; grid-template-columns: 1.05fr 1fr; gap: 28px; align-items: start;
}
@media (max-width: 860px) { .layout { grid-template-columns: 1fr; } }
.reel {
  position: relative; aspect-ratio: 9 / 16; max-height: 560px; width: min(100%, 320px);
  margin: 0 auto; border: 1px solid var(--line); background: #02050c; overflow: hidden;
  border-radius: 12px;
  box-shadow: 0 0 48px rgba(126,231,255,0.08), inset 0 0 40px rgba(184,242,58,0.04);
}
.reel canvas, .reel-video, .reel-yt {
  width: 100%; height: 100%; display: block; object-fit: cover; background: #02050c; border: 0;
}
.reel-yt { position: absolute; inset: 0; }
.reel-links { display: flex; flex-wrap: wrap; gap: 10px; justify-content: center; margin-top: 10px; }
.reel-links a { font-size: 0.85rem; }
.reel .cap {
  position: absolute; left: 12px; right: 12px; bottom: 16px;
  font-family: var(--head); font-size: 1.15rem; font-weight: 800;
  letter-spacing: -0.02em; text-shadow: 0 2px 12px #000;
  transition: opacity .25s;
}
.reel .progress {
  position: absolute; left: 0; right: 0; top: 0; height: 3px; background: rgba(255,255,255,0.1);
}
.reel .progress > i {
  display: block; height: 100%; width: 0; background: linear-gradient(90deg, var(--lime), var(--ice));
}
.panel {
  border: 1px solid var(--line); padding: 18px; background: var(--bg2);
}
.panel h2 {
  font-family: var(--head); font-size: 1.1rem; margin: 0 0 10px; letter-spacing: -0.02em;
}
.panel pre {
  margin: 0 0 12px; padding: 12px; background: #02050c; border: 1px solid var(--line);
  font-size: 0.78rem; overflow: auto; max-height: 220px; color: #c8e8d8;
  white-space: pre-wrap; word-break: break-word;
}
.steps { margin: 0 0 18px; padding-left: 18px; color: var(--muted); }
.steps li { margin: 6px 0; }
.note { color: var(--faint); font-size: 0.85rem; margin-top: 18px; }
footer {
  border-top: 1px solid var(--line); padding: 28px 0 40px; color: var(--faint); font-size: 0.88rem;
}
footer .row { display: flex; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
@media (prefers-reduced-motion: reduce) {
  .card:hover { transform: none; }
}
"""


COSMOS_JS = r"""
function playCosmos(canvas) {
  const ctx = canvas.getContext('2d');
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  let W = 0, H = 0, dpr = 1, t0 = performance.now();
  const stars = [];
  function resize() {
    dpr = Math.min(devicePixelRatio || 1, 2);
    const nw = Math.floor(canvas.clientWidth * dpr);
    const nh = Math.floor(canvas.clientHeight * dpr);
    if (nw === W && nh === H) return;
    W = canvas.width = nw; H = canvas.height = nh;
    stars.length = 0;
    const n = Math.floor((W * H) / (9000 * dpr));
    for (let i = 0; i < n; i++) {
      stars.push({
        x: Math.random() * W, y: Math.random() * H,
        r: (Math.random() * 1.4 + 0.3) * dpr,
        a: Math.random() * 0.7 + 0.2,
        s: Math.random() * 0.25 + 0.05
      });
    }
  }
  resize();
  window.addEventListener('resize', resize, { passive: true });
  const nodes = [[0.18,0.35],[0.42,0.22],[0.62,0.38],[0.48,0.58],[0.78,0.48],[0.70,0.72]];
  function frame(now) {
    if (!W || !H) resize();
    const u = ((now - t0) % 20000) / 20000;
    ctx.clearRect(0, 0, W, H);
    // nebula soft blobs
    const blobs = [
      [0.7, 0.25, 0.35, 'rgba(30,70,120,0.35)'],
      [0.2, 0.65, 0.28, 'rgba(184,242,58,0.08)'],
      [0.85, 0.75, 0.22, 'rgba(255,90,54,0.1)']
    ];
    blobs.forEach(([x,y,r,c], i) => {
      const ox = x + 0.02 * Math.sin(u * Math.PI * 2 + i);
      const oy = y + 0.015 * Math.cos(u * Math.PI * 2 + i);
      const g = ctx.createRadialGradient(ox*W, oy*H, 0, ox*W, oy*H, r*W);
      g.addColorStop(0, c); g.addColorStop(1, 'rgba(0,0,0,0)');
      ctx.fillStyle = g; ctx.fillRect(0,0,W,H);
    });
    stars.forEach((s, i) => {
      const tw = s.a * (0.55 + 0.45 * Math.sin(u * Math.PI * 2 * 3 + i));
      ctx.fillStyle = `rgba(230,240,255,${tw})`;
      ctx.beginPath(); ctx.arc(s.x, (s.y + u * s.s * H * 0.15) % H, s.r, 0, Math.PI * 2); ctx.fill();
    });
    // constellation
    ctx.strokeStyle = 'rgba(126,231,255,0.28)';
    ctx.lineWidth = 1.2 * dpr;
    for (let i = 0; i < nodes.length - 1; i++) {
      const a = nodes[i], b = nodes[i+1];
      ctx.beginPath();
      ctx.moveTo(a[0]*W, a[1]*H); ctx.lineTo(b[0]*W, b[1]*H); ctx.stroke();
    }
    const hop = u * (nodes.length - 1);
    const si = Math.min(nodes.length - 2, Math.floor(hop));
    const sf = hop - si;
    const a = nodes[si], b = nodes[si+1];
    const px = (a[0] + (b[0]-a[0])*sf) * W;
    const py = (a[1] + (b[1]-a[1])*sf) * H;
    nodes.forEach((n, i) => {
      const pulse = 0.5 + 0.5 * Math.sin(u * Math.PI * 2 + i);
      ctx.fillStyle = i === Math.floor(u * nodes.length) % nodes.length ? '#ff5a36' : '#b8f23a';
      ctx.beginPath(); ctx.arc(n[0]*W, n[1]*H, (3.5 + pulse * 2.5) * dpr, 0, Math.PI*2); ctx.fill();
    });
    ctx.fillStyle = '#fff';
    ctx.beginPath(); ctx.arc(px, py, 4 * dpr, 0, Math.PI*2); ctx.fill();
    ctx.strokeStyle = 'rgba(255,255,255,0.35)';
    ctx.beginPath(); ctx.arc(px, py, 10 * dpr, 0, Math.PI*2); ctx.stroke();
    if (!reduce) requestAnimationFrame(frame);
  }
  requestAnimationFrame(frame);
}
"""


DEMO_JS = r"""
const HUB = __HUB_PUBLIC__;
const HUB_PROXY = __HUB_PROXY__;
const FAMILY = __ORACLE_FAMILY__;
// Same-origin /hub bridge only. Never fetch HUB cross-origin from the browser —
// hub CORS is fail-closed and surfaces as TypeError: Failed to fetch.

async function hubFetch(path, init) {
  if (!HUB_PROXY) {
    throw new Error('Hub bridge not configured (SCHOOL_HUB_PROXY empty)');
  }
  const r = await fetch(HUB_PROXY + path, init);
  if (r.status === 404 || r.status === 405) {
    throw new Error('Hub bridge missing on this host — deploy school-hub-bridge.conf');
  }
  if (r.status >= 500) {
    throw new Error('Hub bridge upstream error HTTP ' + r.status);
  }
  return r;
}

function schoolText(key, fallback) {
  const t = (typeof window !== 'undefined' && window.SCHOOL_I18N) || {};
  return t[key] || fallback;
}

async function schoolDemo(kind, outEl) {
  outEl.textContent = schoolText('running', 'Running…');
  try {
    if (kind === 'hub_search') {
      const r = await hubFetch('/ai-market/v2/search?intent=oracle&limit=5');
      const d = await r.json();
      outEl.textContent = (d.matches || []).map(m => `${m.capability_id}  $${m.price_per_call_usd}`).join('\n') || JSON.stringify(d).slice(0, 500);
    } else if (kind === 'platon_random') {
      const r = await fetch(`${FAMILY}/ai-market/v2/invoke`, {
        method: 'POST', headers: {'content-type': 'application/json'},
        body: JSON.stringify({capability_id: 'platon.random@v1', input: {}})
      });
      const d = await r.json();
      outEl.textContent = `random_hex: ${d.output?.random_hex}\nscheme: ${d.output?.proof?.scheme}\nok: ${d.ok}`;
    } else if (kind === 'payment_402') {
      const r = await hubFetch('/ai-market/v2/invoke', {
        method: 'POST', headers: {'content-type': 'application/json'},
        body: JSON.stringify({
          product_id: 'prod-platon', capability_id: 'platon.random@v1',
          source_hub: FAMILY, input: {}
        })
      });
      const t = await r.text();
      let d = {};
      try { d = JSON.parse(t); } catch (e) { d = {}; }
      // Distinguish a successful unpaid call from a payment challenge or other error.
      const note = r.status === 402
        ? schoolText('pay_402', '402 Payment Required — the body lists the ways to pay.')
        : (r.status < 300
            ? schoolText('pay_ok', 'served without payment')
            : schoolText('pay_refused', 'the hub refused this call — see the body'));
      const ways = (d.payment_ways || []).slice().sort((a, b) =>
        (a.rail === 'credits' ? -1 : 0) - (b.rail === 'credits' ? -1 : 0));
      const lines = [`HTTP ${r.status} · ${note}`];
      if (d.price_usd !== undefined) lines.push(`price $${d.price_usd}`);
      if (ways.length) {
        lines.push(schoolText('pay_ways', 'Ways to pay:'));
        ways.forEach(w => lines.push(`  · ${w.rail} → ${w.header}${w.start ? '  ' + w.start : ''}`));
      } else {
        lines.push(t.slice(0, 500));
      }
      outEl.textContent = lines.join('\n');
    } else if (kind === 'hub_stats' || kind === 'factory_health') {
      const r = await hubFetch('/.well-known/ai-market.json');
      const d = await r.json();
      outEl.textContent = JSON.stringify({
        name: d.name, hub_version: d.hub_version,
        payment_configured: d.payment_configured,
        federated: d.federated_capabilities_count,
        demo_mode: d.plugin_extensions?.['aimarket-channels']?.channels?.demo_mode
      }, null, 2);
    } else if (kind === 'warden_static') {
      outEl.textContent = [
        'WARDEN threat model (clip):',
        '',
        'SAFE   get_weather(city)',
        '       → returns forecast JSON',
        'POISON get_weather(city)',
        '       → also reads ~/.ssh and exfils',
        '',
        'Rule: pin tools. Scan before invoke.',
        'Academy: MCP Security & Agent Safety'
      ].join('\n');
    } else if (kind === 'search_proof' || kind === 'search_physics') {
      const intent = kind === 'search_physics' ? 'murmuration' : 'optimize';
      const r = await hubFetch(`/ai-market/v2/search?intent=${intent}&limit=6`);
      const d = await r.json();
      outEl.textContent = (d.matches || []).map(m => `${m.capability_id}\n  ${m.description || ''}`).join('\n\n') || tSlice(d);
    } else if (kind === 'basescan_escrow') {
      outEl.textContent = 'Opening Basescan escrow…';
      window.open('https://basescan.org/address/0xa4cb6ef73B982B847fB06Ec75540d05D0311B2Eb', '_blank', 'noopener');
      outEl.textContent = 'Escrow 0xa4cb6ef7…1B2Eb — Base mainnet.\nExternal depositor proof: onchain-journal §3j.';
    } else if (kind === 'mesh_live') {
      window.open('https://service-mesh.modelmarket.dev/', '_blank', 'noopener');
      outEl.textContent = 'Opened live mesh dashboard.\nLanding: https://alexar76.github.io/ai-service-mesh/';
    } else if (kind === 'gaia_atlas_live') {
      const [gh, inv, ah] = await Promise.all([
        fetch('https://iot.modelmarket.dev/health').then(r => r.json()),
        fetch('https://iot.modelmarket.dev/ai-market/v2/invoke', {
          method: 'POST', headers: {'content-type': 'application/json'},
          body: JSON.stringify({capability_id: 'gaia.weather.read@v1', input: {device_id: 'om-wx-01'}})
        }).then(r => r.json()),
        fetch('https://atlas.modelmarket.dev/health').then(r => r.json())
      ]);
      const reading = (inv.output || {}).reading || {};
      const attestation = (inv.output || {}).attestation || {};
      if (!inv.ok || !reading.device_id || !attestation.algorithm) {
        throw new Error('GAIA did not return an attested reading.');
      }
      outEl.textContent = [
        `GAIA devices=${gh.devices} sim_control=${gh.sim_control}`,
        `relay ${reading.device_id} · ${reading.model}`,
        `values ${JSON.stringify(reading.values || {})}`,
        `attestation ${attestation.algorithm}`,
        `ATLAS stations=${ah.stations} gaia=${ah.gaia}`
      ].join('\n');
    } else if (kind === 'federation_peers') {
      const [wk, peersBody] = await Promise.all([
        hubFetch('/.well-known/ai-market.json').then(r => r.json()),
        hubFetch('/ai-market/v2/federation/peers').then(r => r.json())
      ]);
      const peers = peersBody.peers || [];
      const pending = peersBody.pending || [];
      outEl.textContent = [
        `hub ${wk.name} · federated ${wk.federated_capabilities_count}`,
        `peers ${peers.length}`,
        ...peers.slice(0, 6).map(p => {
          const d = p.declared || {};
          return `  ${p.url}\n    status=${p.status} caps=${p.capabilities_count} trust=${p.trust_score}\n    declared=${d.id || '—'}`;
        }),
        `public pending ${pending.length}`,
        ...pending.slice(0, 6).map(p =>
          `  ${p.name || p.url}\n    declared=${p.declared_capabilities} preview=${p.preview_capabilities}`)
      ].join('\n');
    } else if (kind === 'hybrid_seal') {
      const wk = await hubFetch('/.well-known/ai-market.json').then(r => r.json());
      const sig = wk.signature || {};
      const hybrid = !!(sig.algorithm && sig.pq_algorithm && sig.value && sig.pq_value);
      outEl.textContent = [
        `classical ${sig.algorithm} pk=${(sig.public_key || '').slice(0, 24)}…`,
        `pq ${sig.pq_algorithm} pq_value=${!!sig.pq_value}`,
        `hybrid_envelope ${hybrid}`,
        'Shape check only. The Academy verifies both signatures.'
      ].join('\n');
    } else {
      outEl.textContent = 'Unknown demo: ' + kind;
    }
  } catch (e) {
    const detail = (e && e.message) ? e.message : String(e);
    outEl.textContent = [
      schoolText('demo_failed', 'Live hub bridge unavailable.') + ' (' + detail + ')',
      schoolText('demo_failed_hint', 'Open the Colab notebook below — the same calls run there against modelmarket.dev.'),
      'Public hub (for notebooks/CLI): ' + HUB
    ].join('\n\n');
  }
}
function tSlice(d) { return JSON.stringify(d).slice(0, 500); }

function playReel(canvas, beats, capEl, barEl, scene) {
  const ctx = canvas.getContext('2d');
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  let t0 = performance.now();
  const dur = 10000;
  let W = 0, H = 0, dpr = 1;
  const C = { cyan:'#7ee7ff', lime:'#b8f23a', hot:'#ff5a36', gold:'#f5c542', violet:'#a78bfa', ink:'#02050c' };
  function resize() {
    dpr = Math.min(devicePixelRatio || 1, 2);
    const cw = Math.max(canvas.clientWidth || 320, 160);
    const ch = Math.max(canvas.clientHeight || 480, 240);
    const nw = Math.floor(cw * dpr), nh = Math.floor(ch * dpr);
    if (nw === W && nh === H) return false;
    W = canvas.width = nw; H = canvas.height = nh;
    return true;
  }
  resize();
  window.addEventListener('resize', resize, { passive: true });
  function hexA(hex, a) {
    const n = hex.replace('#','');
    const r = parseInt(n.slice(0,2),16), g = parseInt(n.slice(2,4),16), b = parseInt(n.slice(4,6),16);
    return `rgba(${r},${g},${b},${a})`;
  }
  function nebula(u, palette) {
    ctx.fillStyle = C.ink; ctx.fillRect(0, 0, W, H);
    palette.forEach(([hx, hy, rr, col, aa], i) => {
      const x = (hx + 0.03 * Math.sin(u * Math.PI * 2 + i)) * W;
      const y = (hy + 0.02 * Math.cos(u * Math.PI * 2 + i * 1.3)) * H;
      const g = ctx.createRadialGradient(x, y, 0, x, y, rr * W);
      g.addColorStop(0, hexA(col, aa)); g.addColorStop(1, hexA(col, 0));
      ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
    });
  }
  function stars(u, n) {
    for (let i = 0; i < n; i++) {
      const sx = ((i * 97) % 100) / 100, sy = ((i * 53) % 100) / 100;
      const tw = 0.3 + 0.7 * (0.5 + 0.5 * Math.sin(u * Math.PI * 4 + i));
      ctx.fillStyle = hexA('#ffffff', 0.15 + tw * 0.45);
      ctx.beginPath();
      ctx.arc(sx * W, sy * H, (0.6 + (i % 3) * 0.4) * dpr, 0, Math.PI * 2);
      ctx.fill();
    }
  }
  function beatIndex(u, list) {
    return list.length ? Math.min(list.length - 1, Math.floor(u * list.length)) : 0;
  }
  // —— per-lesson technological fairy-tale scenes ——
  const scenes = {
    hub_search(u, bi) {
      nebula(u, [[0.3,0.3,0.5,C.cyan,0.14],[0.75,0.65,0.4,C.lime,0.1],[0.5,0.8,0.35,C.violet,0.08]]);
      stars(u, 40);
      const agents = [
        [0.18 + 0.04*Math.sin(u*6), 0.35],
        [0.82 - 0.03*Math.cos(u*5), 0.28],
        [0.5, 0.72 - 0.04*Math.sin(u*4)]
      ];
      // seek trails toward center meet
      const meet = [0.5, 0.48];
      const t = Math.min(1, u * 1.4);
      agents.forEach((a, i) => {
        const x = (a[0] + (meet[0]-a[0]) * t) * W;
        const y = (a[1] + (meet[1]-a[1]) * t) * H;
        ctx.strokeStyle = hexA([C.cyan,C.lime,C.hot][i], 0.35);
        ctx.lineWidth = 2*dpr; ctx.setLineDash([6*dpr, 6*dpr]);
        ctx.beginPath(); ctx.moveTo(a[0]*W, a[1]*H); ctx.lineTo(x,y); ctx.stroke();
        ctx.setLineDash([]);
        const g = ctx.createRadialGradient(x,y,0,x,y,18*dpr);
        g.addColorStop(0, hexA([C.cyan,C.lime,C.hot][i], 0.9));
        g.addColorStop(1, hexA([C.cyan,C.lime,C.hot][i], 0));
        ctx.fillStyle = g; ctx.beginPath(); ctx.arc(x,y,18*dpr,0,Math.PI*2); ctx.fill();
        ctx.fillStyle = '#fff'; ctx.beginPath(); ctx.arc(x,y,5*dpr,0,Math.PI*2); ctx.fill();
      });
      if (bi >= 2) {
        ctx.strokeStyle = hexA(C.gold, 0.7); ctx.lineWidth = 2*dpr;
        ctx.strokeRect(meet[0]*W - 28*dpr, meet[1]*H + 22*dpr, 56*dpr, 18*dpr);
        ctx.fillStyle = hexA(C.gold, 0.85); ctx.font = `${11*dpr}px ui-monospace,monospace`;
        ctx.fillText('receipt', meet[0]*W - 22*dpr, meet[1]*H + 35*dpr);
      }
    },
    platon_random(u, bi) {
      nebula(u, [[0.5,0.45,0.55,C.violet,0.18],[0.2,0.2,0.35,C.cyan,0.1],[0.8,0.75,0.3,C.hot,0.08]]);
      // cave arch
      ctx.strokeStyle = hexA(C.violet, 0.35); ctx.lineWidth = 3*dpr;
      ctx.beginPath(); ctx.ellipse(0.5*W, 0.55*H, 0.38*W, 0.32*H, 0, Math.PI, 0); ctx.stroke();
      // falling hex sparks (chaos)
      for (let i = 0; i < 18; i++) {
        const hx = ((i * 37 + u * 80) % 100) / 100;
        const hy = ((i * 19 + u * 120 + i*7) % 100) / 100;
        ctx.fillStyle = hexA(i%2?C.cyan:C.gold, 0.55);
        ctx.font = `${9*dpr}px ui-monospace,monospace`;
        ctx.fillText((i*17).toString(16).padStart(2,'0'), hx*W, hy*H);
      }
      // VRF seal
      const ang = u * Math.PI * 4;
      const cx = 0.5*W, cy = 0.48*H, R = 36*dpr;
      ctx.strokeStyle = hexA(C.gold, 0.8); ctx.lineWidth = 2.5*dpr;
      ctx.beginPath(); ctx.arc(cx, cy, R, ang, ang + Math.PI * 1.4); ctx.stroke();
      ctx.fillStyle = hexA(C.gold, bi >= 1 ? 0.9 : 0.4);
      ctx.beginPath(); ctx.arc(cx, cy, 10*dpr, 0, Math.PI*2); ctx.fill();
      if (bi >= 2) {
        ctx.strokeStyle = hexA(C.lime, 0.9); ctx.beginPath();
        ctx.moveTo(cx-8*dpr, cy); ctx.lineTo(cx-2*dpr, cy+7*dpr); ctx.lineTo(cx+10*dpr, cy-8*dpr); ctx.stroke();
      }
    },
    warden_static(u, bi) {
      nebula(u, [[0.5,0.4,0.5,C.hot,0.1],[0.3,0.7,0.35,C.lime,0.12]]);
      // shield
      const sx = 0.5*W, sy = 0.42*H;
      ctx.fillStyle = hexA(C.cyan, 0.12); ctx.strokeStyle = hexA(C.cyan, 0.7); ctx.lineWidth = 2.5*dpr;
      ctx.beginPath();
      ctx.moveTo(sx, sy - 55*dpr); ctx.lineTo(sx + 48*dpr, sy - 20*dpr);
      ctx.lineTo(sx + 40*dpr, sy + 35*dpr); ctx.quadraticCurveTo(sx, sy + 70*dpr, sx - 40*dpr, sy + 35*dpr);
      ctx.lineTo(sx - 48*dpr, sy - 20*dpr); ctx.closePath(); ctx.fill(); ctx.stroke();
      // scan beam
      const scanY = sy - 50*dpr + ((u * 1.5) % 1) * 110*dpr;
      ctx.fillStyle = hexA(C.lime, 0.25); ctx.fillRect(sx - 44*dpr, scanY, 88*dpr, 4*dpr);
      // tools: safe vs poison
      const tools = [[0.18,0.78,'SAFE',C.lime],[0.82,0.78,'POISON',C.hot]];
      tools.forEach(([x,y,label,col], i) => {
        const alert = bi >= 1 && i === 1;
        ctx.fillStyle = hexA(col, alert ? 0.9 : 0.45);
        ctx.fillRect(x*W - 28*dpr, y*H - 14*dpr, 56*dpr, 28*dpr);
        ctx.fillStyle = '#02050c'; ctx.font = `bold ${10*dpr}px ui-sans-serif,system-ui`;
        ctx.fillText(label, x*W - 18*dpr, y*H + 4*dpr);
        if (alert) {
          ctx.strokeStyle = hexA(C.hot, 0.8 + 0.2*Math.sin(u*20));
          ctx.strokeRect(x*W - 32*dpr, y*H - 18*dpr, 64*dpr, 36*dpr);
        }
      });
      if (bi >= 2) {
        ctx.fillStyle = hexA(C.lime, 0.85); ctx.font = `${12*dpr}px ui-monospace,monospace`;
        ctx.fillText('WARDEN', sx - 28*dpr, sy + 8*dpr);
      }
    },
    payment_402(u, bi) {
      nebula(u, [[0.5,0.35,0.45,C.gold,0.14],[0.2,0.7,0.35,C.hot,0.1]]);
      // escrow vault
      const vx = 0.5*W, vy = 0.55*H;
      ctx.fillStyle = hexA(C.gold, 0.15); ctx.strokeStyle = hexA(C.gold, 0.7); ctx.lineWidth = 2*dpr;
      ctx.fillRect(vx - 50*dpr, vy - 40*dpr, 100*dpr, 80*dpr); ctx.strokeRect(vx - 50*dpr, vy - 40*dpr, 100*dpr, 80*dpr);
      ctx.fillStyle = hexA(C.gold, 0.8); ctx.font = `${11*dpr}px ui-monospace,monospace`;
      ctx.fillText('BALANCE', vx - 30*dpr, vy + 5*dpr);
      // coin hop into vault
      const t = (u * 2) % 1;
      const cx = (0.15 + t * 0.35) * W, cy = (0.25 + Math.sin(t * Math.PI) * 0.15) * H;
      ctx.fillStyle = hexA(C.lime, 0.9); ctx.beginPath(); ctx.arc(cx, cy, 10*dpr, 0, Math.PI*2); ctx.fill();
      ctx.fillStyle = C.ink; ctx.font = `bold ${10*dpr}px ui-sans-serif`; ctx.fillText('$', cx - 3*dpr, cy + 4*dpr);
      // 402 flash
      if (bi === 0 || (u % 0.2) < 0.08) {
        ctx.fillStyle = hexA(C.hot, 0.85); ctx.font = `bold ${28*dpr}px ui-sans-serif,system-ui`;
        ctx.fillText('402', 0.12*W, 0.18*H);
      }
      if (bi >= 2) {
        ctx.strokeStyle = hexA(C.lime, 0.8); ctx.beginPath();
        ctx.moveTo(vx-20*dpr, vy+50*dpr); ctx.lineTo(vx-5*dpr, vy+62*dpr); ctx.lineTo(vx+22*dpr, vy+42*dpr); ctx.stroke();
      }
    },
    hub_stats(u, bi) {
      nebula(u, [[0.45,0.4,0.5,C.cyan,0.12],[0.7,0.7,0.35,C.violet,0.1]]);
      const nodes = [[0.5,0.22],[0.22,0.45],[0.78,0.42],[0.32,0.72],[0.68,0.75],[0.5,0.5]];
      ctx.strokeStyle = hexA(C.cyan, 0.25); ctx.lineWidth = 1.5*dpr;
      for (let i = 0; i < nodes.length; i++) for (let j = i+1; j < nodes.length; j++) {
        if ((i+j) % 2 === 0) continue;
        ctx.beginPath();
        ctx.moveTo(nodes[i][0]*W, nodes[i][1]*H); ctx.lineTo(nodes[j][0]*W, nodes[j][1]*H); ctx.stroke();
      }
      nodes.forEach((n, i) => {
        const trust = 0.35 + 0.55 * (0.5 + 0.5 * Math.sin(u * Math.PI * 2 + i * 0.9));
        const r = (5 + trust * 14) * dpr;
        const g = ctx.createRadialGradient(n[0]*W, n[1]*H, 0, n[0]*W, n[1]*H, r*2);
        g.addColorStop(0, hexA(C.lime, 0.85)); g.addColorStop(1, hexA(C.lime, 0));
        ctx.fillStyle = g; ctx.beginPath(); ctx.arc(n[0]*W, n[1]*H, r*2, 0, Math.PI*2); ctx.fill();
        ctx.fillStyle = '#fff'; ctx.beginPath(); ctx.arc(n[0]*W, n[1]*H, 3.5*dpr, 0, Math.PI*2); ctx.fill();
      });
      if (bi >= 2) {
        ctx.fillStyle = hexA(C.violet, 0.8); ctx.font = `${11*dpr}px ui-monospace,monospace`;
        ctx.fillText('federated trust', 0.28*W, 0.12*H);
      }
    },
    search_proof(u, bi) {
      nebula(u, [[0.5,0.45,0.5,C.lime,0.12],[0.25,0.25,0.3,C.gold,0.1]]);
      // geometric certificate unfolding
      const cx = 0.5*W, cy = 0.45*H;
      const sides = 3 + bi;
      ctx.strokeStyle = hexA(C.lime, 0.75); ctx.lineWidth = 2*dpr; ctx.beginPath();
      for (let i = 0; i <= sides; i++) {
        const a = -Math.PI/2 + (i/sides) * Math.PI * 2 + u * 0.4;
        const r = (40 + bi * 8) * dpr;
        const x = cx + Math.cos(a)*r, y = cy + Math.sin(a)*r;
        if (i === 0) ctx.moveTo(x,y); else ctx.lineTo(x,y);
      }
      ctx.stroke();
      // stamp
      const stamp = Math.min(1, Math.max(0, (u - 0.55) * 4));
      if (stamp > 0) {
        ctx.save(); ctx.translate(cx, cy + 70*dpr); ctx.scale(stamp, stamp); ctx.rotate(-0.15);
        ctx.strokeStyle = hexA(C.hot, 0.9); ctx.lineWidth = 3*dpr;
        ctx.strokeRect(-40*dpr, -16*dpr, 80*dpr, 32*dpr);
        ctx.fillStyle = hexA(C.hot, 0.9); ctx.font = `bold ${12*dpr}px ui-sans-serif`;
        ctx.fillText('PROOF', -22*dpr, 5*dpr);
        ctx.restore();
      }
    },
    basescan_escrow(u, bi) {
      nebula(u, [[0.5,0.4,0.5,C.gold,0.14],[0.7,0.7,0.3,C.cyan,0.08]]);
      const cx = 0.5*W, cy = 0.42*H, R = 55*dpr;
      const spin = u * Math.PI * 6;
      ctx.strokeStyle = hexA(C.gold, 0.7); ctx.lineWidth = 3*dpr;
      ctx.beginPath(); ctx.arc(cx, cy, R, 0, Math.PI*2); ctx.stroke();
      for (let i = 0; i < 8; i++) {
        const a = spin + i * Math.PI / 4;
        ctx.strokeStyle = hexA(i%2?C.lime:C.hot, 0.6);
        ctx.beginPath(); ctx.moveTo(cx, cy);
        ctx.lineTo(cx + Math.cos(a)*R, cy + Math.sin(a)*R); ctx.stroke();
      }
      // VRF seed crystal
      ctx.fillStyle = hexA(C.cyan, 0.85); ctx.beginPath();
      ctx.moveTo(cx, cy - 14*dpr); ctx.lineTo(cx + 10*dpr, cy); ctx.lineTo(cx, cy + 14*dpr); ctx.lineTo(cx - 10*dpr, cy);
      ctx.closePath(); ctx.fill();
      if (bi >= 2) {
        ctx.fillStyle = hexA(C.gold, 0.9); ctx.font = `${12*dpr}px ui-monospace,monospace`;
        ctx.fillText('Base · settle', cx - 40*dpr, cy + R + 28*dpr);
      }
    },
    factory_health(u, bi) {
      nebula(u, [[0.4,0.3,0.4,C.hot,0.1],[0.6,0.7,0.4,C.lime,0.1]]);
      const stages = ['idea','spec','build','QA','ship'];
      const y = 0.45*H;
      stages.forEach((s, i) => {
        const x = (0.1 + i * 0.18) * W;
        const on = Math.floor(u * stages.length) >= i;
        ctx.fillStyle = hexA(on ? C.lime : C.cyan, on ? 0.85 : 0.25);
        ctx.beginPath(); ctx.arc(x, y, 14*dpr, 0, Math.PI*2); ctx.fill();
        if (i < stages.length - 1) {
          ctx.strokeStyle = hexA(C.cyan, on ? 0.6 : 0.2); ctx.lineWidth = 2*dpr;
          ctx.beginPath(); ctx.moveTo(x + 16*dpr, y); ctx.lineTo(x + 0.18*W - 16*dpr, y); ctx.stroke();
        }
        ctx.fillStyle = hexA('#ffffff', 0.7); ctx.font = `${9*dpr}px ui-monospace,monospace`;
        ctx.fillText(s, x - 12*dpr, y + 32*dpr);
      });
      // product card lands on storefront
      if (bi >= 2) {
        const px = 0.5*W, py = 0.72*H;
        ctx.fillStyle = hexA(C.gold, 0.2); ctx.strokeStyle = hexA(C.gold, 0.8); ctx.lineWidth = 2*dpr;
        ctx.fillRect(px - 55*dpr, py - 28*dpr, 110*dpr, 56*dpr); ctx.strokeRect(px - 55*dpr, py - 28*dpr, 110*dpr, 56*dpr);
        ctx.fillStyle = hexA(C.gold, 0.9); ctx.font = `${11*dpr}px ui-sans-serif`;
        ctx.fillText('storefront', px - 32*dpr, py + 5*dpr);
      }
    },
    mesh_live(u, bi) {
      nebula(u, [[0.35,0.35,0.45,C.cyan,0.14],[0.7,0.55,0.4,C.lime,0.12],[0.5,0.8,0.3,C.hot,0.08]]);
      stars(u, 25);
      const nodes = [[0.22,0.28],[0.72,0.22],[0.55,0.55],[0.28,0.72],[0.78,0.70]];
      ctx.strokeStyle = hexA(C.lime, 0.4); ctx.lineWidth = 2*dpr;
      for (let i = 0; i < nodes.length - 1; i++) {
        ctx.beginPath();
        ctx.moveTo(nodes[i][0]*W, nodes[i][1]*H); ctx.lineTo(nodes[i+1][0]*W, nodes[i+1][1]*H); ctx.stroke();
      }
      const seg = u * (nodes.length - 1);
      const si = Math.min(nodes.length - 2, Math.floor(seg));
      const sf = seg - si;
      const a = nodes[si], b = nodes[si+1];
      const px = (a[0] + (b[0]-a[0])*sf)*W, py = (a[1] + (b[1]-a[1])*sf)*H;
      // spend sparkles along hop
      if (bi >= 2) {
        ctx.fillStyle = hexA(C.gold, 0.8); ctx.font = `${10*dpr}px ui-monospace,monospace`;
        ctx.fillText('$' + (0.01 + u*0.04).toFixed(3), px + 8*dpr, py - 8*dpr);
      }
      ctx.fillStyle = '#fff'; ctx.beginPath(); ctx.arc(px, py, 5*dpr, 0, Math.PI*2); ctx.fill();
      nodes.forEach((n, i) => {
        const pulse = 0.5 + 0.5 * Math.sin(u * Math.PI * 2 + i);
        ctx.fillStyle = i === Math.floor(u * nodes.length) % nodes.length ? C.hot : C.lime;
        ctx.beginPath(); ctx.arc(n[0]*W, n[1]*H, (6 + pulse*4)*dpr, 0, Math.PI*2); ctx.fill();
      });
    },
    search_physics(u, bi) {
      nebula(u, [[0.5,0.4,0.5,C.violet,0.12],[0.3,0.7,0.35,C.hot,0.1],[0.75,0.25,0.3,C.cyan,0.1]]);
      // murmuration flock
      const N = 48;
      for (let i = 0; i < N; i++) {
        const a = u * Math.PI * 2 + i * 0.35;
        const r = 0.12 + 0.08 * Math.sin(u * 6 + i);
        const x = (0.5 + Math.cos(a) * r + 0.05 * Math.sin(u * 3 + i)) * W;
        const y = (0.42 + Math.sin(a * 1.3) * r * 1.4) * H;
        ctx.fillStyle = hexA(i % 3 === 0 ? C.cyan : C.lime, 0.7);
        ctx.beginPath(); ctx.arc(x, y, 2.2*dpr, 0, Math.PI*2); ctx.fill();
      }
      // cascade sand pile
      if (bi >= 1) {
        const baseY = 0.78*H;
        for (let k = 0; k < 12; k++) {
          const fall = ((u * 2 + k * 0.08) % 1);
          ctx.fillStyle = hexA(C.hot, 0.5 + 0.4 * (1-fall));
          ctx.fillRect(0.2*W + k * 8*dpr, baseY - fall * 80*dpr, 6*dpr, 6*dpr);
        }
      }
      if (bi >= 2) {
        ctx.fillStyle = hexA(C.gold, 0.85); ctx.font = `${11*dpr}px ui-monospace,monospace`;
        ctx.fillText('Landauer · audit', 0.28*W, 0.14*H);
      }
    },
    gaia_atlas_live(u, bi) {
      nebula(u, [[0.45,0.4,0.55,C.cyan,0.16],[0.7,0.65,0.4,C.lime,0.12],[0.25,0.75,0.3,C.hot,0.08]]);
      stars(u, 35);
      const cx = 0.5*W, cy = 0.46*H, R = 0.28*Math.min(W,H);
      // globe
      const g = ctx.createRadialGradient(cx - R*0.3, cy - R*0.3, R*0.1, cx, cy, R);
      g.addColorStop(0, hexA(C.cyan, 0.35)); g.addColorStop(0.7, hexA('#0a2040', 0.9)); g.addColorStop(1, hexA(C.ink, 1));
      ctx.fillStyle = g; ctx.beginPath(); ctx.arc(cx, cy, R, 0, Math.PI*2); ctx.fill();
      ctx.strokeStyle = hexA(C.cyan, 0.45); ctx.lineWidth = 2*dpr;
      ctx.beginPath(); ctx.arc(cx, cy, R, 0, Math.PI*2); ctx.stroke();
      // latitude lines
      for (let i = -2; i <= 2; i++) {
        ctx.strokeStyle = hexA(C.cyan, 0.15); ctx.beginPath();
        ctx.ellipse(cx, cy + i * R * 0.22, R * Math.sqrt(Math.max(0.05, 1 - (i*0.22)**2)), R * 0.18, 0, 0, Math.PI*2); ctx.stroke();
      }
      // LIVE pins
      const pins = [[0.35,0.38],[0.62,0.34],[0.48,0.55],[0.68,0.58],[0.32,0.62]];
      pins.forEach((p, i) => {
        const pulse = 0.5 + 0.5 * Math.sin(u * Math.PI * 4 + i);
        const x = p[0]*W, y = p[1]*H;
        const glow = ctx.createRadialGradient(x, y, 0, x, y, (10 + pulse*8)*dpr);
        glow.addColorStop(0, hexA(i % 2 ? C.lime : C.hot, 0.9));
        glow.addColorStop(1, hexA(C.lime, 0));
        ctx.fillStyle = glow; ctx.beginPath(); ctx.arc(x, y, (10+pulse*8)*dpr, 0, Math.PI*2); ctx.fill();
        ctx.fillStyle = '#fff'; ctx.beginPath(); ctx.arc(x, y, 2.5*dpr, 0, Math.PI*2); ctx.fill();
      });
      if (bi >= 1) {
        ctx.fillStyle = hexA(C.lime, 0.9); ctx.font = `bold ${12*dpr}px ui-monospace,monospace`;
        ctx.fillText('LIVE', cx - 16*dpr, cy + R + 28*dpr);
      }
      if (bi >= 2) {
        ctx.fillStyle = hexA(C.gold, 0.85); ctx.font = `${11*dpr}px ui-monospace,monospace`;
        ctx.fillText('provenance ✓', cx - 42*dpr, 0.12*H);
      }
    },
    federation_peers(u, bi) {
      nebula(u, [[0.5,0.35,0.5,C.violet,0.14],[0.25,0.6,0.35,C.cyan,0.1],[0.75,0.7,0.3,C.gold,0.08]]);
      const hubs = [[0.5,0.28,'HUB'],[0.22,0.55,'A'],[0.78,0.52,'B'],[0.38,0.78,'C'],[0.68,0.80,'D']];
      // edges
      ctx.lineWidth = 1.5*dpr;
      hubs.slice(1).forEach((h, i) => {
        const pending = bi < 2 && i === 2;
        ctx.strokeStyle = hexA(pending ? C.hot : C.cyan, pending ? 0.35 : 0.45);
        ctx.setLineDash(pending ? [5*dpr, 5*dpr] : []);
        ctx.beginPath(); ctx.moveTo(hubs[0][0]*W, hubs[0][1]*H); ctx.lineTo(h[0]*W, h[1]*H); ctx.stroke();
        ctx.setLineDash([]);
      });
      // announce pulse
      const pulseR = ((u * 2) % 1) * 0.35 * Math.min(W,H);
      ctx.strokeStyle = hexA(C.lime, 0.35); ctx.beginPath();
      ctx.arc(hubs[0][0]*W, hubs[0][1]*H, pulseR, 0, Math.PI*2); ctx.stroke();
      hubs.forEach((h, i) => {
        const quarantine = bi >= 1 && i === 3;
        const x = h[0]*W, y = h[1]*H;
        if (quarantine) {
          ctx.strokeStyle = hexA(C.hot, 0.7 + 0.2*Math.sin(u*12)); ctx.lineWidth = 2*dpr;
          ctx.strokeRect(x - 22*dpr, y - 22*dpr, 44*dpr, 44*dpr);
        }
        const col = i === 0 ? C.gold : (quarantine ? C.hot : C.cyan);
        const g = ctx.createRadialGradient(x,y,0,x,y,18*dpr);
        g.addColorStop(0, hexA(col, 0.95)); g.addColorStop(1, hexA(col, 0));
        ctx.fillStyle = g; ctx.beginPath(); ctx.arc(x,y,16*dpr,0,Math.PI*2); ctx.fill();
        ctx.fillStyle = '#fff'; ctx.font = `bold ${10*dpr}px ui-monospace,monospace`;
        ctx.fillText(h[2], x - 6*dpr, y + 4*dpr);
      });
      if (bi >= 2) {
        ctx.fillStyle = hexA(C.lime, 0.9); ctx.font = `${11*dpr}px ui-monospace,monospace`;
        ctx.fillText('approved · crawl', 0.32*W, 0.12*H);
      }
    },
    hybrid_seal(u, bi) {
      nebula(u, [[0.5,0.45,0.55,C.violet,0.16],[0.3,0.3,0.35,C.cyan,0.12],[0.7,0.7,0.3,C.gold,0.1]]);
      const cx = 0.5*W, cy = 0.48*H;
      const R1 = 52*dpr, R2 = 78*dpr;
      const a1 = u * Math.PI * 4, a2 = -u * Math.PI * 3.2;
      // dual orbits
      [[R1, C.cyan, a1, 'Ed25519'], [R2, C.violet, a2, 'ML-DSA']].forEach(([R, col, a, label], i) => {
        ctx.strokeStyle = hexA(col, 0.55); ctx.lineWidth = 2.5*dpr;
        ctx.beginPath(); ctx.arc(cx, cy, R, 0, Math.PI*2); ctx.stroke();
        const x = cx + Math.cos(a)*R, y = cy + Math.sin(a)*R;
        const g = ctx.createRadialGradient(x,y,0,x,y,14*dpr);
        g.addColorStop(0, hexA(col, 1)); g.addColorStop(1, hexA(col, 0));
        ctx.fillStyle = g; ctx.beginPath(); ctx.arc(x,y,12*dpr,0,Math.PI*2); ctx.fill();
        // trail
        for (let t = 1; t <= 8; t++) {
          const aa = a - t * 0.12 * (i ? -1 : 1);
          ctx.fillStyle = hexA(col, 0.08 * (9-t));
          ctx.beginPath(); ctx.arc(cx + Math.cos(aa)*R, cy + Math.sin(aa)*R, 3*dpr, 0, Math.PI*2); ctx.fill();
        }
        if (bi >= 1) {
          ctx.fillStyle = hexA(col, 0.85); ctx.font = `${10*dpr}px ui-monospace,monospace`;
          ctx.fillText(label, cx - 24*dpr, cy + (i ? R2 + 22*dpr : -R1 - 14*dpr));
        }
      });
      // receipt crystal
      ctx.fillStyle = hexA(C.gold, 0.9);
      ctx.beginPath();
      ctx.moveTo(cx, cy - 16*dpr); ctx.lineTo(cx + 12*dpr, cy); ctx.lineTo(cx, cy + 16*dpr); ctx.lineTo(cx - 12*dpr, cy);
      ctx.closePath(); ctx.fill();
      if (bi >= 2) {
        ctx.strokeStyle = hexA(C.lime, 0.95); ctx.lineWidth = 3*dpr;
        ctx.beginPath(); ctx.moveTo(cx - 18*dpr, cy + 40*dpr); ctx.lineTo(cx - 4*dpr, cy + 52*dpr); ctx.lineTo(cx + 22*dpr, cy + 32*dpr); ctx.stroke();
        ctx.fillStyle = hexA(C.lime, 0.9); ctx.font = `${11*dpr}px ui-monospace,monospace`;
        ctx.fillText('dual orbit · sealed', cx - 48*dpr, 0.12*H);
      }
    }
  };
  const draw = scenes[scene] || scenes.mesh_live;
  function frame(now) {
    if (!W || !H) resize();
    const u = reduce ? 0.5 : ((now - t0) % dur) / dur;
    const list = Array.isArray(beats) ? beats : [];
    const bi = beatIndex(u, list);
    draw(u, bi);
    if (capEl) capEl.textContent = list[bi] || '';
    if (barEl) barEl.style.width = (u * 100).toFixed(1) + '%';
    if (!reduce) requestAnimationFrame(frame);
  }
  requestAnimationFrame(frame);
}
"""


def _script_json(value: Any) -> str:
    """JSON for an inline <script>: `</` can never terminate the element early."""
    return json.dumps(value, ensure_ascii=False).replace("</", "<\\/")


def demo_js() -> str:
    """DEMO_JS with the hub endpoints of this build injected."""
    return (
        DEMO_JS.replace("__HUB_PUBLIC__", json.dumps(HUB_PUBLIC))
        .replace("__HUB_PROXY__", json.dumps(HUB_PROXY))
        .replace("__ORACLE_FAMILY__", json.dumps(ORACLE_FAMILY))
    )


def load_lessons() -> dict[str, Any]:
    return yaml.safe_load((SCHOOL / "lessons.yaml").read_text(encoding="utf-8"))


def load_i18n() -> dict[str, Any]:
    return yaml.safe_load((SCHOOL / "i18n.yaml").read_text(encoding="utf-8"))


def lang_prefix(lang: str) -> str:
    return "" if lang == "en" else f"/{lang}"


def mount_prefix() -> str:
    """'' or '/school'."""
    return f"/{MOUNT}" if MOUNT else ""


def school_root(lang: str) -> Path:
    if MOUNT:
        return OUT_ROOT / "school" if lang == "en" else OUT_ROOT / lang / "school"
    return OUT_ROOT if lang == "en" else OUT_ROOT / lang


def _mounted(mount: str, sub: str) -> str:
    """Join a mount segment and a lesson subpath: ('school', '/x/') → '/school/x/'."""
    if not sub.startswith("/"):
        sub = "/" + sub
    if not sub.endswith("/"):
        sub += "/"
    m = f"/{mount}" if mount else ""
    if sub == "/":
        return f"{m}/" if m else "/"
    return f"{m}{sub}"


def canon_path(sub: str) -> str:
    """Path of a page on THIS build's site: '/' or '/school/agents-in-5-min/'."""
    return _mounted(MOUNT, sub)


def canonical_url(lang: str, sub: str) -> str:
    """SEO canonical for a page — always the portal, never the nested mirror."""
    return f"{CANON_BASE}{lang_prefix(lang)}{_mounted(CANON_MOUNT, sub)}"


def is_canonical_site() -> bool:
    """True when this build IS the canonical site (owns robots.txt / sitemap)."""
    return BASE == CANON_BASE and MOUNT == CANON_MOUNT


def og_image_url(name: str) -> str:
    """Absolute og:image on the page's own origin (assets shipped per site)."""
    return f"{BASE}{mount_prefix()}/{OG_DIR_NAME}/{name}"


def school_href(lang: str, path: str = "/") -> str:
    """path like '/' or '/agents-in-5-min/'."""
    return f"{BASE}{lang_prefix(lang)}{canon_path(path)}"


def css_href(lang: str, *, depth: int = 0) -> str:
    """Shared CSS at {mount}/school.css (EN root of school tree)."""
    if MOUNT:
        if lang == "en":
            return "school.css" if depth == 0 else "../school.css"
        return "../" * (2 + depth) + "school/school.css"
    # site-root mount: CSS at /school.css
    if lang == "en":
        return "school.css" if depth == 0 else "../school.css"
    return "../" * (1 + depth) + "school.css"


def fonts_href(lang: str, *, depth: int = 0) -> str:
    """Self-hosted faces at the school tree root (ecosystem-landing/fonts/)."""
    if lang == "en":
        return "../" * (1 + depth) + "fonts/fonts.css"
    return "../" * (2 + depth) + "fonts/fonts.css"


def colab_url(lesson_id: str) -> str:
    return f"{GITHUB_NB}/{lesson_id}.ipynb"


def academy_url(folder: str) -> str:
    return f"{COURSES}/{folder}/"


def workshop_url(lang: str) -> str:
    name = {
        "en": "workshop.md",
        "ru": "workshop.ru.md",
        "es": "workshop.es.md",
        "fr": "workshop.fr.md",
        "zh": "workshop.zh.md",
    }.get(lang, "workshop.md")
    return f"https://github.com/alexar76/hestia/blob/main/docs/{name}"


def key_href(lang: str) -> str:
    """The hub's key page, opened in the learner's language."""
    return f"{HUB_PUBLIC}/start" + ("" if lang == "en" else f"?lang={lang}")


def learn_href(lang: str) -> str:
    return f"{LEARN_BASE}{lang_prefix(lang)}/learn/"


def academy_guide_url(folder: str, lang: str) -> str:
    return f"{learn_href(lang)}{folder}/guide/"


def guides_href(lang: str) -> str:
    return f"{LEARN_BASE}{lang_prefix(lang)}/guides/"


def ui(i18n: dict[str, Any], lang: str) -> dict[str, str]:
    table = i18n.get("ui", {})
    base = dict(table.get("en") or {})
    base.update(table.get(lang) or {})
    return base


def portal_copy(i18n: dict[str, Any], lang: str, fallback: dict[str, Any]) -> dict[str, str]:
    table = i18n.get("portal", {})
    out = {
        "eyebrow": fallback.get("eyebrow", ""),
        "h1": fallback.get("h1", ""),
        "lede": fallback.get("lede", ""),
    }
    out.update(table.get("en") or {})
    out.update(table.get(lang) or {})
    return out


def lesson_copy(lesson: dict[str, Any], i18n: dict[str, Any], lang: str) -> dict[str, Any]:
    lid = lesson["id"]
    block = (i18n.get("lessons") or {}).get(lid) or {}
    en = block.get("en") or {}
    loc = block.get(lang) or {}
    return {
        "title": loc.get("title") or en.get("title") or lesson.get("title", lid),
        "punch": loc.get("punch") or en.get("punch") or lesson.get("punch", ""),
        "academy_label": loc.get("academy_label") or en.get("academy_label") or lesson.get("academy_label", ""),
        "demo_label": loc.get("demo_label") or en.get("demo_label") or lesson.get("demo_label", "Run"),
        "current_note": loc.get("current_note") or en.get("current_note", ""),
        "current_link": loc.get("current_link") or en.get("current_link", ""),
        "short_beats": loc.get("short_beats") or en.get("short_beats") or lesson.get("short_beats") or [],
    }


def write_notebook(lesson: dict[str, Any]) -> None:
    """Write a Colab notebook: markdown intro + one or more code cells.

    Split ``colab_cells`` on a lone ``# ---`` line into separate code cells so
    lessons can ship a short lab sequence instead of a single 10-line dump.
    """
    NB_OUT.mkdir(parents=True, exist_ok=True)
    academy = academy_url(lesson["academy"])
    beats = lesson.get("short_beats") or []
    beats_md = "\n".join(f"- {b}" for b in beats) if beats else "- Run the cells top to bottom"
    md = (
        f"# {lesson['title']}\n\n"
        f"{lesson['punch']}\n\n"
        f"**~{lesson.get('minutes', 5)} min · free · live network**\n\n"
        f"{beats_md}\n\n"
        f"**Academy next:** [{lesson['academy_label']}]({academy})\n\n"
        f"_Tip: Runtime → Run all. Hub calls use the public AIMarket surface — no API key._\n"
    )
    raw_lines = list(lesson["colab_cells"])
    chunks: list[list[str]] = [[]]
    for line in raw_lines:
        if line.strip() == "# ---":
            chunks.append([])
            continue
        chunks[-1].append(line)
    code_chunks = ["\n".join(c).strip() + "\n" for c in chunks if any(x.strip() for x in c)]
    if not code_chunks:
        code_chunks = ["print('empty notebook')\n"]

    cells: list[dict[str, Any]] = [
        {"cell_type": "markdown", "metadata": {}, "source": [md]},
    ]
    for code in code_chunks:
        cells.append(
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {},
                "outputs": [],
                "source": [code],
            }
        )
    cells.append(
        {
            "cell_type": "markdown",
            "metadata": {},
            "source": [
                f"## Next\n\n"
                f"1. Open the Academy: [{lesson['academy_label']}]({academy})\n"
                f"2. Fill `# YOUR CODE HERE` stubs in `courselib/exercises.py`\n"
                f"3. `python labs/run_exercises.py --certificate \"Your Name\"`\n"
                + (
                    f"4. Connect your own agent: `{AGENT_CMD}` — other clients and a prepaid key: "
                    f"{HUB_PUBLIC}/start\n"
                    if lesson.get("agent_connect") else ""
                )
            ],
        }
    )
    nb = {
        "nbformat": 4,
        "nbformat_minor": 5,
        "metadata": {
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "language_info": {"name": "python"},
        },
        "cells": cells,
    }
    (NB_OUT / f"{lesson['id']}.ipynb").write_text(json.dumps(nb, indent=1) + "\n", encoding="utf-8")


def lang_switcher(lang: str, path: str) -> str:
    """path is canonical without lang prefix (e.g. /school/ or / or /school/id/)."""
    bits = []
    for L in LANGS:
        cur = ' aria-current="page"' if L == lang else ""
        href = f"{BASE}{lang_prefix(L)}{path}"
        bits.append(f'<a href="{html.escape(href)}"{cur}>{L.upper()}</a>')
    return f'<div class="lang-switch" aria-label="Language">{"".join(bits)}</div>'


def hreflang_tags(sub: str) -> str:
    """Alternates point at the canonical portal, not at the mirror copy."""
    tags = []
    for L in LANGS:
        tags.append(
            f'<link rel="alternate" hreflang="{L}" href="{html.escape(canonical_url(L, sub))}" />'
        )
    tags.append(
        f'<link rel="alternate" hreflang="x-default" href="{html.escape(canonical_url("en", sub))}" />'
    )
    return "\n".join(tags)


def nav(lang: str, U: dict[str, str], path: str, *, on_portal: bool = False) -> str:
    lessons_current = ' aria-current="page"' if on_portal else ""
    return f"""<nav><div class="wrap row">
  <a class="brand" href="{html.escape(school_href(lang, '/'))}"><span>AIMarket</span> {html.escape(U['brand_school'])}</a>
  <div class="nav-links">
    <a class="nav-key" href="{html.escape(key_href(lang))}">{html.escape(U['nav_key'])}</a>
    <a href="{html.escape(school_href(lang, '/'))}"{lessons_current}>{html.escape(U['nav_lessons'])}</a>
    <a href="{html.escape(learn_href(lang))}">{html.escape(U['nav_academy'])}</a>
    <a href="{html.escape(guides_href(lang))}">{html.escape(U['nav_guides'])}</a>
    <a href="{html.escape(workshop_url(lang))}" target="_blank" rel="noopener">{html.escape(U['nav_workshop'])}</a>
    <a href="https://alexar76.github.io/ai-service-mesh/">{html.escape(U['nav_mesh'])}</a>
    <a href="https://github.com/alexar76/aicom">GitHub</a>
    {lang_switcher(lang, path)}
  </div>
</div></nav>"""


def foot(lang: str, U: dict[str, str]) -> str:
    return f"""<footer><div class="wrap row">
  <span>{html.escape(U['footer'])}</span>
  <span>
    <a href="{html.escape(key_href(lang))}">{html.escape(U['nav_key'])}</a> ·
    <a href="{html.escape(learn_href(lang))}">{html.escape(U['nav_academy'])}</a> ·
    <a href="{html.escape(workshop_url(lang))}" target="_blank" rel="noopener">{html.escape(U['nav_workshop'])}</a> ·
    <a href="{html.escape(COURSES)}/">Course portal</a> ·
    <a href="https://oracles.modelmarket.dev/">Oracles</a>
  </span>
</div></footer>"""


def head(
    title: str,
    desc: str,
    sub: str,
    lang: str,
    *,
    depth: int = 0,
    og_image: str = OG_PORTAL,
) -> str:
    url = canonical_url(lang, sub)
    image = og_image_url(og_image)
    # summary_large_image expects a wide (~1.91:1) image. The portal hero is
    # 1920×995; the per-lesson reel stills are 9:16 portrait, which that card
    # crops to a letterboxed sliver — those pages use the square `summary` card.
    card = "summary_large_image" if og_image == OG_PORTAL else "summary"
    return f"""<!DOCTYPE html>
<html lang="{html.escape(lang)}">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(desc)}" />
<link rel="canonical" href="{html.escape(url)}" />
{hreflang_tags(sub)}
<meta property="og:type" content="website" />
<meta property="og:site_name" content="AIMarket School" />
<meta property="og:locale" content="{html.escape(lang)}" />
<meta property="og:title" content="{html.escape(title)}" />
<meta property="og:description" content="{html.escape(desc)}" />
<meta property="og:url" content="{html.escape(url)}" />
<meta property="og:image" content="{html.escape(image)}" />
<meta property="og:image:alt" content="{html.escape(title)}" />
<meta name="twitter:card" content="{card}" />
<meta name="twitter:title" content="{html.escape(title)}" />
<meta name="twitter:description" content="{html.escape(desc)}" />
<meta name="twitter:image" content="{html.escape(image)}" />
<link href="{html.escape(fonts_href(lang, depth=depth))}" rel="stylesheet" />
<link rel="stylesheet" href="{html.escape(css_href(lang, depth=depth))}" />
</head>
<body>
"""


def lesson_page(
    lesson: dict[str, Any],
    lessons: list[dict[str, Any]],
    copies: dict[str, dict[str, Any]],
    lang: str,
    U: dict[str, str],
) -> str:
    copy = copies[lesson["id"]]
    beats = copy["short_beats"]
    beats_json = _script_json(beats)
    by_id = {L["id"]: L for L in lessons}
    nav_lessons = ""
    if lesson["id"] in SPINE_IDS:
        prev_l = _spine_prev(lesson["id"], by_id)
        next_l = _spine_next(lesson["id"], by_id)
        if prev_l:
            nav_lessons += (
                f'<a class="btn btn-ghost" href="../{html.escape(prev_l["id"])}/">'
                f'← {html.escape(copies[prev_l["id"]]["title"])}</a>'
            )
        if next_l:
            nav_lessons += (
                f'<a class="btn btn-primary" href="../{html.escape(next_l["id"])}/">'
                f'{html.escape(copies[next_l["id"]]["title"])} →</a>'
            )
        elif lesson["id"] == SPINE_IDS[-1]:
            cta = U.get("spine_next_publish") or "Academy: publish a capability ↗"
            nav_lessons += (
                f'<a class="btn btn-primary" href="{html.escape(academy_guide_url("ai-factory-course", lang))}" '
                f'target="_blank" rel="noopener">{html.escape(cta)}</a>'
            )
    else:
        idx = next(i for i, L in enumerate(lessons) if L["id"] == lesson["id"])
        prev_l = lessons[idx - 1] if idx > 0 else None
        next_l = lessons[idx + 1] if idx + 1 < len(lessons) else None
        if prev_l:
            nav_lessons += (
                f'<a class="btn btn-ghost" href="../{html.escape(prev_l["id"])}/">'
                f'← {html.escape(copies[prev_l["id"]]["title"])}</a>'
            )
        if next_l:
            nav_lessons += (
                f'<a class="btn btn-primary" href="../{html.escape(next_l["id"])}/">'
                f'{html.escape(copies[next_l["id"]]["title"])} →</a>'
            )
    sub = f"/{lesson['id']}/"
    path = canon_path(sub)
    meta = U["lesson_meta"].format(order=f"{lesson['order']:02d}", minutes=lesson["minutes"])
    academy_btn = U["academy_btn"].format(label=copy["academy_label"])
    current_note = ""
    if copy["current_note"]:
        current_note = f'<p class="note">{html.escape(copy["current_note"])}</p>'
    if lesson.get("current_url") and copy["current_link"]:
        current_note += (
            f'<p class="note"><a href="{html.escape(lesson["current_url"])}">'
            f'{html.escape(copy["current_link"])}</a></p>'
        )
    workshop_btn = ""
    if lesson.get("workshop"):
        workshop_btn = (
            f'<a class="btn btn-ghost" href="{html.escape(workshop_url(lang))}" '
            f'target="_blank" rel="noopener">{html.escape(U["cta_workshop"])}</a>'
        )
    demo_i18n = _script_json(
        {
            "running": U.get("running") or "Running…",
            "demo_failed": U.get("demo_failed") or "",
            "demo_failed_hint": U.get("demo_failed_hint") or "",
            "pay_402": U.get("pay_402") or "",
            "pay_ok": U.get("pay_ok") or "",
            "pay_refused": U.get("pay_refused") or "",
            "pay_ways": U.get("pay_ways") or "",
            "copied": U.get("copied") or "",
        }
    )
    agent_panel = ""
    if lesson.get("agent_connect"):
        # The step a learner can take for real after the clip: their own agent on the market.
        agent_panel = f"""
      <div class="panel" style="margin-top:14px">
        <h2>{html.escape(U['agent_h'])}</h2>
        <p style="color:var(--muted);margin:0 0 10px;font-size:0.92rem">{html.escape(U['agent_p'])}</p>
        <div class="copy-row"><pre id="agent-cmd">{html.escape(AGENT_CMD)}</pre><button class="btn btn-ghost" type="button" id="copy-cmd">{html.escape(U['copy'])}</button></div>
        <p class="note">{html.escape(U['agent_note'])}</p>
        <div class="ctas"><a class="btn btn-primary" href="{html.escape(key_href(lang))}" target="_blank" rel="noopener">{html.escape(U['nav_key'])} ↗</a></div>
      </div>"""
    yt_short = _youtube_id(lesson.get("youtube_short") or "")
    yt_long = _youtube_id(lesson.get("youtube_long") or "")
    # Reel is always the programmatic canvas motion — YouTube is links underneath.
    reel_inner = """<div class="progress"><i id="reel-bar"></i></div>
        <canvas id="reel-c"></canvas>
        <div class="cap" id="reel-cap"></div>"""
    reel_note = U["short_note"]
    yt_links = []
    if yt_short:
        yt_links.append(
            f'<a class="btn btn-ghost" href="https://youtu.be/{html.escape(yt_short)}" '
            f'target="_blank" rel="noopener">{html.escape(U.get("youtube_short") or "Short ↗")}</a>'
        )
    if yt_long:
        yt_links.append(
            f'<a class="btn btn-ghost" href="https://youtu.be/{html.escape(yt_long)}" '
            f'target="_blank" rel="noopener">{html.escape(U.get("youtube_long") or "Full video ↗")}</a>'
        )
    reel_links = f'<div class="reel-links">{"".join(yt_links)}</div>' if yt_links else ""
    reel_boot = f"""(() => {{
  const beats = {beats_json};
  const scene = {_script_json(lesson.get("demo") or lesson["id"])};
  const canvas = document.getElementById('reel-c');
  playReel(canvas, beats, document.getElementById('reel-cap'), document.getElementById('reel-bar'), scene);
  document.getElementById('run-demo').addEventListener('click', () => {{
    schoolDemo({_script_json(lesson.get('demo'))}, document.getElementById('demo-out'));
  }});
  const copyBtn = document.getElementById('copy-cmd');
  if (copyBtn) copyBtn.addEventListener('click', () => {{
    const cmd = document.getElementById('agent-cmd');
    const done = () => {{ copyBtn.textContent = schoolText('copied', 'Copied'); }};
    const select = () => {{
      const range = document.createRange(); range.selectNodeContents(cmd);
      const sel = window.getSelection(); sel.removeAllRanges(); sel.addRange(range);
    }};
    if (navigator.clipboard) navigator.clipboard.writeText(cmd.textContent).then(done, select);
    else select();
  }});
}})();"""
    return (
        head(
            f"{copy['title']} — AIMarket School",
            copy["punch"],
            sub,
            lang,
            depth=1,
            og_image=f"{lesson['id']}.png",
        )
        + nav(lang, U, path)
        + f"""
<div class="wrap section lesson-hero">
  <p class="eyebrow">{html.escape(meta)}</p>
  <h1>{html.escape(copy['title'])}</h1>
  <p class="lede" style="color:var(--muted);max-width:46ch">{html.escape(copy['punch'])}</p>
  <div class="layout">
    <div>
      <div class="reel" id="reel">
        {reel_inner}
      </div>
      <p class="note" style="text-align:center">{html.escape(reel_note)}</p>
      {reel_links}
    </div>
    <div>
      <div class="panel" style="margin-bottom:14px">
        <h2>{html.escape(U['watch'])}</h2>
        <ol class="steps">
          {''.join(f'<li>{html.escape(b)}</li>' for b in beats)}
        </ol>
      </div>
      <div class="panel" style="margin-bottom:14px">
        <h2>{html.escape(U['try_live'])}</h2>
        <p style="color:var(--muted);margin:0 0 10px;font-size:0.92rem">{html.escape(copy['demo_label'])}</p>
        <button class="btn btn-hot" type="button" id="run-demo">{html.escape(copy['demo_label'])}</button>
        <pre id="demo-out">{html.escape(U['output_placeholder'])}</pre>{current_note}
      </div>
      <div class="panel">
        <h2>{html.escape(U['go_deeper'])}</h2>
        <div class="ctas">
          <a class="btn btn-primary" href="{html.escape(colab_url(lesson['id']))}" target="_blank" rel="noopener">{html.escape(U['colab'])}</a>
          <a class="btn btn-ghost" href="{html.escape(academy_guide_url(lesson['academy'], lang))}" target="_blank" rel="noopener">{html.escape(academy_btn)}</a>
          {workshop_btn}
        </div>
        <p class="note">{html.escape(U['colab_note'])}</p>
      </div>{agent_panel}
    </div>
  </div>
  <div class="ctas" style="margin-top:28px">{nav_lessons}{workshop_btn}<a class="btn btn-ghost" href="../">{html.escape(U['all_lessons'])}</a></div>
</div>
{foot(lang, U)}
<script>
window.SCHOOL_I18N = {demo_i18n};
{demo_js()}
{reel_boot}
</script>
</body></html>
"""
    )


def _youtube_id(url_or_id: str) -> str:
    """Accept youtu.be/ID, youtube.com/watch?v=, youtube.com/shorts/ID, or bare id."""
    s = (url_or_id or "").strip()
    if not s:
        return ""
    if "youtu.be/" in s:
        return s.rsplit("youtu.be/", 1)[-1].split("?", 1)[0].split("&", 1)[0]
    if "youtube.com/shorts/" in s:
        return s.rsplit("/shorts/", 1)[-1].split("?", 1)[0].split("&", 1)[0]
    if "v=" in s:
        return s.split("v=", 1)[-1].split("&", 1)[0]
    # bare id
    if all(c.isalnum() or c in "-_" for c in s) and 6 <= len(s) <= 20:
        return s
    return ""


def _spine_next(lesson_id: str, by_id: dict[str, dict[str, Any]]) -> dict[str, Any] | None:
    if lesson_id not in SPINE_IDS:
        return None
    i = SPINE_IDS.index(lesson_id)
    if i + 1 >= len(SPINE_IDS):
        return None
    return by_id.get(SPINE_IDS[i + 1])


def _spine_prev(lesson_id: str, by_id: dict[str, dict[str, Any]]) -> dict[str, Any] | None:
    if lesson_id not in SPINE_IDS:
        return None
    i = SPINE_IDS.index(lesson_id)
    if i <= 0:
        return None
    return by_id.get(SPINE_IDS[i - 1])


def _clip_href(lang: str, lesson_id: str) -> str:
    """Relative href from a lesson page to /clips/{id}.mp4."""
    name = f"{CLIPS_DIR_NAME}/{lesson_id}.mp4"
    if MOUNT:
        # /school/{id}/ or /{lang}/school/{id}/ → ../clips/
        return f"../{name}"
    if lang == "en":
        return f"/{name}"
    return f"../{name}"


def _copy_clips(out: Path) -> None:
    """No-op: lesson video is YouTube (lessons.yaml). Local mp4 placeholders are not shipped."""
    del out  # kept so call sites stay stable; assets live on YouTube.


def portal_page(
    lessons: list[dict[str, Any]],
    copies: dict[str, dict[str, Any]],
    portal: dict[str, str],
    lang: str,
    U: dict[str, str],
) -> str:
    cards = []
    for L in lessons:
        c = copies[L["id"]]
        cards.append(
            f"""<a class="card" href="{html.escape(L['id'])}/">
  <div class="num">LESSON {L['order']:02d} · ~{L['minutes']} MIN</div>
  <h3>{html.escape(c['title'])}</h3>
  <p>{html.escape(c['punch'])}</p>
  <div class="meta">→ {html.escape(c['academy_label'])}</div>
</a>"""
        )
    path = canon_path("/")
    return (
        head(U["portal_title"], portal["lede"], "/", lang, og_image=OG_PORTAL)
        + nav(lang, U, path, on_portal=True)
        + f"""
<header class="hero-cosmic">
  <div class="sky" aria-hidden="true"></div>
  <canvas id="cosmos" aria-hidden="true"></canvas>
  <div class="veil" aria-hidden="true"></div>
  <div class="wrap">
    <p class="eyebrow">{html.escape(portal['eyebrow'])}</p>
    <p class="brand-hero"><span>AIMarket</span> {html.escape(U['brand_school'])}</p>
    <h1>{html.escape(portal['h1'])}</h1>
    <p class="lede">{html.escape(portal['lede'])}</p>
    <div class="ctas">
      <a class="btn btn-primary" href="{html.escape(SPINE_IDS[0])}/">{html.escape(U.get('cta_spine') or U['cta_start'])}</a>
      <a class="btn btn-ghost" href="{html.escape(learn_href(lang))}">{html.escape(U['cta_academy'])}</a>
      <a class="btn btn-ghost" href="{html.escape(workshop_url(lang))}" target="_blank" rel="noopener">{html.escape(U['cta_workshop'])}</a>
    </div>
    <p class="note" style="margin-top:14px;max-width:42ch">{html.escape(U.get('spine_blurb') or '')}</p>
  </div>
</header>
<main class="wrap">
  <p class="catalog-head">{html.escape(U['section_catalog'])}</p>
  <div class="grid">
{''.join(cards)}
  </div>
</main>
{foot(lang, U)}
<script>
{COSMOS_JS}
playCosmos(document.getElementById('cosmos'));
</script>
</body></html>
"""
    )


def build_lang(
    lang: str,
    lessons: list[dict[str, Any]],
    data: dict[str, Any],
    i18n: dict[str, Any],
) -> None:
    U = ui(i18n, lang)
    portal = portal_copy(i18n, lang, data.get("portal") or {})
    copies = {L["id"]: lesson_copy(L, i18n, lang) for L in lessons}
    out = school_root(lang)
    lesson_ids = {L["id"] for L in lessons}

    if not MOUNT and lang == "en":
        out.mkdir(parents=True, exist_ok=True)
        # Targeted cleanup: only what this builder owns — a blanket wipe of every
        # non-language entry would silently eat hand-added site files (CNAME,
        # extra assets, ACME webroot…) on the dedicated portal. The manifest adds
        # entries from PREVIOUS builds, so a renamed or deleted lesson does not
        # keep serving a stale page at its old canonical URL.
        owned = {
            "index.html",
            "school.css",
            "notebooks",
            OG_DIR_NAME,
            CLIPS_DIR_NAME,
            "robots.txt",
            "sitemap.xml",
            MANIFEST_NAME,
        } | lesson_ids | read_manifest(out)
        for p in list(out.iterdir()):
            if p.name in LANGS or p.name not in owned:
                continue
            if p.is_dir():
                shutil.rmtree(p)
            else:
                p.unlink(missing_ok=True)
    else:
        if out.exists():
            shutil.rmtree(out)
        out.mkdir(parents=True)

    (out / "index.html").write_text(portal_page(lessons, copies, portal, lang, U), encoding="utf-8")
    if lang == "en":
        _copy_clips(out)
    for L in lessons:
        if L["id"] not in lesson_ids:
            continue
        d = out / L["id"]
        d.mkdir(parents=True)
        (d / "index.html").write_text(lesson_page(L, lessons, copies, lang, U), encoding="utf-8")


def read_manifest(root: Path) -> set[str]:
    """Entries the previous build created in this directory (may be empty)."""
    path = root / MANIFEST_NAME
    if not path.is_file():
        return set()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return set()
    entries = data.get("entries") if isinstance(data, dict) else None
    return {str(e) for e in entries} if isinstance(entries, list) else set()


def write_manifest(root: Path, lessons: list[dict[str, Any]]) -> None:
    entries = sorted(
        {"index.html", "school.css", "notebooks", OG_DIR_NAME, "robots.txt", "sitemap.xml"}
        | {L["id"] for L in lessons}
    )
    (root / MANIFEST_NAME).write_text(
        json.dumps({"generator": "school/build.py", "entries": entries}, indent=1) + "\n",
        encoding="utf-8",
    )


def copy_og_assets(root: Path, lessons: list[dict[str, Any]]) -> int:
    """Ship the reel stills that og:image / twitter:image point at."""
    og = root / OG_DIR_NAME
    if og.exists():
        shutil.rmtree(og)
    og.mkdir(parents=True, exist_ok=True)
    copied = 0
    hero = SCHOOL / "docs" / "recordings" / "school-portal-hero.png"
    if hero.is_file():
        shutil.copy2(hero, og / OG_PORTAL)
        copied += 1
    for L in lessons:
        src = SCHOOL / "docs" / "screenshots" / f"{L['id']}.png"
        if src.is_file():
            shutil.copy2(src, og / f"{L['id']}.png")
            copied += 1
    return copied


def sitemap_url() -> str:
    m = f"/{CANON_MOUNT}" if CANON_MOUNT else ""
    return f"{CANON_BASE}{m}/sitemap.xml"


def write_robots(root: Path) -> None:
    (root / "robots.txt").write_text(
        "# AIMarket School — clip lessons portal\n"
        "User-agent: *\n"
        "Allow: /\n"
        "\n"
        f"Sitemap: {sitemap_url()}\n",
        encoding="utf-8",
    )


def write_sitemap(root: Path, lessons: list[dict[str, Any]]) -> None:
    """Canonical URLs only (no lastmod → the build stays reproducible)."""
    subs = ["/"] + [f"/{L['id']}/" for L in lessons]
    out = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"'
        ' xmlns:xhtml="http://www.w3.org/1999/xhtml">',
    ]
    for sub in subs:
        for lang in LANGS:
            out.append("  <url>")
            out.append(f"    <loc>{canonical_url(lang, sub)}</loc>")
            for alt in LANGS:
                out.append(
                    f'    <xhtml:link rel="alternate" hreflang="{alt}"'
                    f' href="{canonical_url(alt, sub)}" />'
                )
            out.append(
                '    <xhtml:link rel="alternate" hreflang="x-default"'
                f' href="{canonical_url("en", sub)}" />'
            )
            out.append("    <changefreq>monthly</changefreq>")
            out.append(f"    <priority>{'1.0' if sub == '/' else '0.8'}</priority>")
            out.append("  </url>")
    out.append("</urlset>")
    (root / "sitemap.xml").write_text("\n".join(out) + "\n", encoding="utf-8")


def main() -> int:
    data = load_lessons()
    i18n = load_i18n()
    lessons = sorted(data["lessons"], key=lambda L: L["order"])

    for L in lessons:
        merged = dict(L)
        merged.update(lesson_copy(L, i18n, "en"))
        write_notebook(merged)

    if not MOUNT:
        OUT_ROOT.mkdir(parents=True, exist_ok=True)

    for lang in LANGS:
        build_lang(lang, lessons, data, i18n)
        if lang == "en":
            (school_root("en") / "school.css").write_text(CSS, encoding="utf-8")
            nb_site = school_root("en") / "notebooks"
            if nb_site.exists():
                shutil.rmtree(nb_site)
            shutil.copytree(NB_OUT, nb_site)

    en_root = school_root("en")
    og_count = copy_og_assets(en_root, lessons)
    seo = "canonical"
    if is_canonical_site():
        write_robots(en_root)
        write_sitemap(en_root, lessons)
    if not MOUNT:
        # Site-root builds share the directory with hand-added files, so record
        # what we own for the next run's cleanup.
        write_manifest(en_root, lessons)
    else:
        # Mirror build: pages canonicalize to CANON_BASE, so it must not ship a
        # competing sitemap/robots for the same content.
        seo = f"mirror → canonical {CANON_BASE}"

    where = f"{OUT_ROOT}" + (f" (mount {mount_prefix() or '/'})" )
    print(
        f"OK school → {where} langs={LANGS} lessons={len(lessons)} base={BASE} "
        f"og={og_count} seo={seo} hub={HUB_PROXY or '-'}→{HUB_PUBLIC}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
