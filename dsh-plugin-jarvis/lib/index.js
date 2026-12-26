/**
 * @dsh-external/jarvis-hud-companion
 * DeepSeek Harness (Cordis) plugin mirroring the J.A.R.V.I.S. desktop HUD & Small Orb.
 *
 * Exports:
 *   - name: plugin id in the DSH composition tree
 *   - inject: ['tools'] (uses DSH tool registry when mounted)
 *   - apply(ctx, config): registers tools + starts the lightweight glass HUD web server
 */

import http from 'node:http';
import os from 'node:os';
import fs from 'node:fs';
import path from 'node:path';
import { execFile } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const UI_FILE = path.resolve(__dirname, '..', 'ui', 'index.html');
const REPO_ROOT = path.resolve(__dirname, '..', '..');

export const name = 'jarvis-hud-companion';
export const inject = ['tools'];

const DEFAULT_CONFIG = {
  hudPort: 3099,
  autoLaunchDesktopHud: false,
  weatherCity: 'Yuen Long',
  weatherLat: 22.4445,
  weatherLon: 114.0222,
  preferredBrowser: 'default',
};

let activeAbortController = null;
let desktopProcess = null;

function getSystemSpec() {
  const cpus = os.cpus() || [];
  const totalMem = os.totalmem();
  const freeMem = os.freemem();
  const usedMem = totalMem - freeMem;
  const load = os.loadavg ? os.loadavg()[0] : 0;
  return {
    hostname: os.hostname(),
    platform: `${os.platform()} ${os.release()}`,
    arch: os.arch(),
    cpuModel: cpus[0]?.model?.trim() || 'Unknown CPU',
    cpuCores: cpus.length,
    loadAvg1m: Number(load.toFixed(2)),
    ramTotalGB: Number((totalMem / 1024 ** 3).toFixed(1)),
    ramUsedGB: Number((usedMem / 1024 ** 3).toFixed(1)),
    ramPercent: totalMem > 0 ? Math.round((usedMem / totalMem) * 100) : 0,
    uptimeMin: Math.round(os.uptime() / 60),
  };
}

async function fetchWeather5Day(cfg) {
  const lat = Number(cfg.weatherLat ?? DEFAULT_CONFIG.weatherLat);
  const lon = Number(cfg.weatherLon ?? DEFAULT_CONFIG.weatherLon);
  const url =
    `https://api.open-meteo.com/v1/forecast?latitude=${lat}&longitude=${lon}` +
    `&daily=weathercode,temperature_2m_max,temperature_2m_min,precipitation_probability_max` +
    `&current_weather=true&timezone=Asia%2FHong_Kong&forecast_days=5`;

  const resp = await fetch(url, { signal: AbortSignal.timeout(6000) });
  if (!resp.ok) {
    throw new Error(`Weather API HTTP ${resp.status}`);
  }
  const data = await resp.json();
  const daily = data.daily || {};
  const dates = daily.time || [];
  const days = dates.map((date, i) => ({
    date,
    maxC: daily.temperature_2m_max?.[i] ?? null,
    minC: daily.temperature_2m_min?.[i] ?? null,
    rainPct: daily.precipitation_probability_max?.[i] ?? null,
    code: daily.weathercode?.[i] ?? null,
  }));
  return {
    city: cfg.weatherCity || DEFAULT_CONFIG.weatherCity,
    currentTempC: data.current_weather?.temperature ?? null,
    windKmh: data.current_weather?.windspeed ?? null,
    days,
  };
}

function buildYouTubeUrl(query, mode = 'music') {
  const q = encodeURIComponent(String(query || '').trim());
  if (!q) {
    return mode === 'music' ? 'https://music.youtube.com/' : 'https://www.youtube.com/';
  }
  if (mode === 'music') {
    return `https://music.youtube.com/search?q=${q}`;
  }
  return `https://www.youtube.com/results?search_query=${q}`;
}

function openSingleWindowUrl(url) {
  const safeUrl = String(url || '').trim();
  if (!/^https?:\/\//i.test(safeUrl)) {
    throw new Error('Only http/https URLs are allowed.');
  }
  const platform = os.platform();
  if (platform === 'win32') {
    execFile('cmd.exe', ['/c', 'start', '', safeUrl], { windowsHide: true });
  } else if (platform === 'darwin') {
    execFile('open', [safeUrl]);
  } else {
    execFile('xdg-open', [safeUrl]);
  }
  return safeUrl;
}

function launchDesktopJarvis(mode = 'orb') {
  if (desktopProcess && !desktopProcess.killed) {
    return { started: false, message: 'JARVIS desktop instance is already running (single-instance lock).' };
  }
  const mainPy = path.join(REPO_ROOT, 'main.py');
  if (!fs.existsSync(mainPy)) {
    return { started: false, message: `Desktop main.py not found at ${mainPy}` };
  }
  const args = mode === 'orb' ? [mainPy, '--orb'] : [mainPy];
  const pythonBin = os.platform() === 'win32' ? 'python' : 'python3';
  desktopProcess = execFile(pythonBin, args, { cwd: REPO_ROOT }, () => {
    desktopProcess = null;
  });
  return { started: true, mode, pid: desktopProcess.pid };
}

function cancelActiveOperation() {
  if (activeAbortController) {
    activeAbortController.abort();
    activeAbortController = null;
  }
  return { cancelled: true, timestamp: new Date().toISOString() };
}

function sendJson(res, status, data) {
  res.writeHead(status, {
    'Content-Type': 'application/json; charset=utf-8',
    'Cache-Control': 'no-store',
  });
  res.end(JSON.stringify(data));
}

function startHudServer(cfg) {
  const port = Number(cfg.hudPort || DEFAULT_CONFIG.hudPort);
  const server = http.createServer(async (req, res) => {
    try {
      const reqUrl = new URL(req.url || '/', `http://127.0.0.1:${port}`);
      const p = reqUrl.pathname;

      if (p === '/' || p === '/index.html') {
        const html = fs.readFileSync(UI_FILE, 'utf-8');
        res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store' });
        res.end(html);
        return;
      }

      if (p === '/api/spec') {
        sendJson(res, 200, getSystemSpec());
        return;
      }

      if (p === '/api/weather') {
        const weather = await fetchWeather5Day(cfg);
        sendJson(res, 200, weather);
        return;
      }

      if (p === '/api/youtube') {
        const query = reqUrl.searchParams.get('q') || '';
        const mode = reqUrl.searchParams.get('mode') === 'video' ? 'video' : 'music';
        const openNow = reqUrl.searchParams.get('open') === '1';
        const url = buildYouTubeUrl(query, mode);
        if (openNow) {
          openSingleWindowUrl(url);
        }
        sendJson(res, 200, { query, mode, url, opened: openNow });
        return;
      }

      if (p === '/api/cancel' && req.method === 'POST') {
        sendJson(res, 200, cancelActiveOperation());
        return;
      }

      if (p === '/api/launch-desktop' && req.method === 'POST') {
        const mode = reqUrl.searchParams.get('mode') === 'hud' ? 'hud' : 'orb';
        sendJson(res, 200, launchDesktopJarvis(mode));
        return;
      }

      sendJson(res, 404, { error: 'Not found' });
    } catch (err) {
      sendJson(res, 500, { error: String(err?.message || err) });
    }
  });

  server.listen(port, '127.0.0.1', () => {
    console.log(`[jarvis-hud-companion] HUD UI live at http://127.0.0.1:${port}`);
  });
  server.on('error', (err) => {
    console.warn(`[jarvis-hud-companion] HUD server warning: ${err.message}`);
  });
  return server;
}

function registerTools(ctx, cfg) {
  if (!ctx?.tools || typeof ctx.tools.register !== 'function') {
    return;
  }

  const makeTextResult = (value) => {
    const text = typeof value === 'string' ? value : JSON.stringify(value, null, 2);
    return [{ type: 'text', text }];
  };

  const defs = [
    {
      name: 'jarvis_get_pc_spec',
      description: 'Read live CPU, RAM, OS, and uptime telemetry from the host machine.',
      parameters: {},
      output: { schema: { type: 'string' }, render: (_a, v) => makeTextResult(v) },
      async execute() {
        return JSON.stringify(getSystemSpec());
      },
    },
    {
      name: 'jarvis_get_weather',
      description: 'Fetch the 5-day weather forecast for Yuen Long (or configured city).',
      parameters: {},
      output: { schema: { type: 'string' }, render: (_a, v) => makeTextResult(v) },
      async execute() {
        const w = await fetchWeather5Day(cfg);
        return JSON.stringify(w);
      },
    },
    {
      name: 'jarvis_play_youtube',
      description: 'Find a YouTube video or play a song on YouTube Music in a single browser window.',
      parameters: {
        query: { type: 'string', description: 'Song title, artist, or video search query' },
        mode: { type: 'string', description: '"music" for YouTube Music or "video" for YouTube search' },
        open: { type: 'boolean', description: 'Open the URL in the default browser immediately' },
      },
      output: { schema: { type: 'string' }, render: (_a, v) => makeTextResult(v) },
      async execute({ query = '', mode = 'music', open = true } = {}) {
        const url = buildYouTubeUrl(query, mode === 'video' ? 'video' : 'music');
        if (open) {
          openSingleWindowUrl(url);
        }
        return JSON.stringify({ query, mode, url, opened: Boolean(open) });
      },
    },
    {
      name: 'jarvis_launch_desktop_hud',
      description: 'Launch the J.A.R.V.I.S. desktop HUD or Small Orb window (enforces single instance).',
      parameters: {
        mode: { type: 'string', description: '"orb" for Small Orb or "hud" for full HUD' },
      },
      output: { schema: { type: 'string' }, render: (_a, v) => makeTextResult(v) },
      async execute({ mode = 'orb' } = {}) {
        return JSON.stringify(launchDesktopJarvis(mode === 'hud' ? 'hud' : 'orb'));
      },
    },
    {
      name: 'jarvis_cancel',
      description: 'One-click cancel: abort the active J.A.R.V.I.S. plugin operation immediately.',
      parameters: {},
      output: { schema: { type: 'string' }, render: (_a, v) => makeTextResult(v) },
      async execute() {
        return JSON.stringify(cancelActiveOperation());
      },
    },
  ];

  for (const tool of defs) {
    ctx.tools.register(tool);
  }
}

export function apply(ctx, userConfig = {}) {
  const cfg = { ...DEFAULT_CONFIG, ...(userConfig || {}) };
  registerTools(ctx, cfg);

  const server = startHudServer(cfg);
  if (cfg.autoLaunchDesktopHud) {
    launchDesktopJarvis('orb');
  }

  if (typeof ctx?.effect === 'function') {
    ctx.effect(() => {
      return () => {
        cancelActiveOperation();
        server.close();
        if (desktopProcess && !desktopProcess.killed) {
          desktopProcess.kill();
          desktopProcess = null;
        }
      };
    });
  }
}

export default {
  name,
  inject,
  apply,
};
