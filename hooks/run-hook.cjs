#!/usr/bin/env node
/**
 * Tyrion Cross-Platform Hook & MCP Launcher (Windows / macOS / Linux)
 * Resolves ${CLAUDE_PLUGIN_ROOT} automatically and finds a Python >= 3.10:
 * TYRION_PYTHON, then `py -3` -> python -> python3 on Windows (python/python3 there are often
 * Microsoft Store stubs), python3 -> python elsewhere. The choice is cached for 24 h in the temp
 * folder (keyed by PATH), because probing costs ~0.4 s on Windows and hooks run on every prompt.
 * Runs maintainer hooks (ingest, dod) only when TYRION_DEV=1, and fails open (exit 0)
 * on environment errors unless TYRION_HOOK_PROFILE=strict.
 */
"use strict";

const { spawnSync, spawn } = require("child_process");
const crypto = require("crypto");
const fs = require("fs");
const os = require("os");
const path = require("path");

const PLUGIN_ROOT = process.env.CLAUDE_PLUGIN_ROOT
  ? path.resolve(process.env.CLAUDE_PLUGIN_ROOT)
  : path.resolve(__dirname, "..");

// Plugin settings (userConfig) arrive as CLAUDE_PLUGIN_OPTION_*; an explicit TYRION_* variable wins.
// The resolved profile is passed on, so the Python hooks and the spend gate see the same value.
const PROFILE = (process.env.TYRION_HOOK_PROFILE || process.env.CLAUDE_PLUGIN_OPTION_HOOK_PROFILE || "standard").trim().toLowerCase();
process.env.TYRION_HOOK_PROFILE = PROFILE;
const HOOKS_ENABLED = !["false", "0", "no", "off"].includes(
  (process.env.CLAUDE_PLUGIN_OPTION_HOOKS_ENABLED || "true").trim().toLowerCase()
);
const IS_STRICT = PROFILE === "strict";
const IS_DEV = process.env.TYRION_DEV === "1" || process.env.TYRION_DEV === "true";

const PY_CHECK = "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 3)";
const PY_CACHE_TTL_MS = 24 * 3600 * 1000;

function pythonCandidates() {
  const list = [];
  const override = (process.env.TYRION_PYTHON || "").trim();
  if (override) list.push({ cmd: override, prefixArgs: [] });
  if (process.platform === "win32") {
    list.push({ cmd: "py", prefixArgs: ["-3"] }, { cmd: "python", prefixArgs: [] }, { cmd: "python3", prefixArgs: [] });
  } else {
    list.push({ cmd: "python3", prefixArgs: [] }, { cmd: "python", prefixArgs: [] });
  }
  return list;
}

function pythonCachePath() {
  const key = crypto.createHash("sha1")
    .update([process.platform, process.env.PATH || "", process.env.TYRION_PYTHON || ""].join("|"))
    .digest("hex").slice(0, 12);
  return path.join(os.tmpdir(), `tyrion-python-${key}.json`);
}

function probePython(cand) {
  try {
    const res = spawnSync(cand.cmd, [...cand.prefixArgs, "-c", PY_CHECK], { stdio: "ignore", timeout: 5000, windowsHide: true });
    return Boolean(res) && res.status === 0;
  } catch (_) {
    return false;
  }
}

function findPython(opts = {}) {
  const cacheFile = pythonCachePath();
  if (!opts.fresh) {
    try {
      const c = JSON.parse(fs.readFileSync(cacheFile, "utf-8"));
      if (c && typeof c.cmd === "string" && Array.isArray(c.prefixArgs) && Date.now() - Number(c.ts || 0) < PY_CACHE_TTL_MS) {
        return { cmd: c.cmd, prefixArgs: c.prefixArgs, cached: true };
      }
    } catch (_) {
      // no usable cache: probe below
    }
  }
  for (const cand of pythonCandidates()) {
    if (probePython(cand)) {
      try {
        fs.writeFileSync(cacheFile, JSON.stringify({ cmd: cand.cmd, prefixArgs: cand.prefixArgs, ts: Date.now() }));
      } catch (_) {
        // read-only temp: fine, just slower next time
      }
      return cand;
    }
  }
  try {
    fs.unlinkSync(cacheFile);
  } catch (_) {
    // nothing cached
  }
  return null;
}

// SessionStart stdout is shown to the model: say plainly that the Python-backed tools are gone
// (the MCP server cannot start and every other hook is a no-op without Python 3.10+).
const PYTHON_MISSING_NOTICE =
  "⚠ TYRION: Python 3.10+ topilmadi / not found — tyrion_* MCP asboblari va hooklar ishlamaydi (tools and hooks are disabled). " +
  "O'rnating / Install: Windows: `winget install Python.Python.3.12` · macOS: `brew install python` · Linux: `apt install python3` " +
  "(yoki TYRION_PYTHON=<yo'l/path>). Keyin Claude Code'ni qayta ishga tushiring / then restart Claude Code. " +
  "MODEL: foydalanuvchiga shuni ayting va asboblarsiz davom etmang / tell the user this and do not continue as if the tools worked.";

function failOpenOrStrict(reason) {
  process.stderr.write(`⚠ tyrion-hook: ${reason} (non-blocking)\n`);
  process.exit(IS_STRICT ? 2 : 0);
}

const args = process.argv.slice(2);

// Mode 1: STDIO MCP Server launcher (--mcp)
if (args[0] === "--mcp") {
  const mcpScript = path.join(PLUGIN_ROOT, "tools", "tyrion-mcp-server.py");
  if (!fs.existsSync(mcpScript)) {
    process.stderr.write(`✗ tyrion-mcp-server.py not found at ${mcpScript}\n`);
    process.exit(1);
  }
  // Operator data (clients/, outputs/) belongs to the project Claude Code was opened in.
  const workspace = process.env.TYRION_WORKSPACE || process.env.CLAUDE_PROJECT_DIR || process.cwd();
  const startServer = (py, retried) => {
    if (!py) {
      process.stderr.write("✗ Python 3.10+ interpreter not found (tried TYRION_PYTHON, py -3, python, python3). Install: Windows `winget install Python.Python.3.12`, macOS `brew install python`.\n");
      process.exit(1);
    }
    const child = spawn(py.cmd, [...py.prefixArgs, mcpScript, ...args.slice(1)], {
      stdio: "inherit",
      env: { ...process.env, CLAUDE_PLUGIN_ROOT: PLUGIN_ROOT, TYRION_WORKSPACE: workspace, PYTHONIOENCODING: "utf-8" },
      windowsHide: true,
    });
    child.on("error", (err) => {
      if (!retried && py.cached) {
        startServer(findPython({ fresh: true }), true); // cached interpreter vanished: probe again once
        return;
      }
      process.stderr.write(`✗ Failed to start tyrion-mcp-server: ${err.message}\n`);
      process.exit(1);
    });
    child.on("exit", (code) => {
      process.exit(code === null ? 0 : code);
    });
  };
  startServer(findPython(), false);
  return;
}

// Mode 2: Lifecycle Hook launcher (brief | route | guard | spend | spend-post | ingest | dod | evidence)
const hookMode = args[0] || "";

// Fast exit for maintainer-only hooks (ingest, dod) when not in TYRION_DEV=1 mode
if ((hookMode === "ingest" || hookMode === "dod") && !IS_DEV) {
  process.exit(0);
}

// Live-execution journal only matters in live_execution=approve; skip the Python start otherwise.
// Same order as spend_gate.live_mode(): env > plugin option > <workspace>/.tyrion/config.json > off.
function liveModeQuick() {
  for (const k of ["TYRION_LIVE_EXECUTION", "CLAUDE_PLUGIN_OPTION_LIVE_EXECUTION"]) {
    const v = (process.env[k] || "").trim().toLowerCase();
    if (v) return v;
  }
  const ws = process.env.TYRION_WORKSPACE || process.env.CLAUDE_PROJECT_DIR || process.cwd();
  try {
    const cfg = JSON.parse(fs.readFileSync(path.join(ws, ".tyrion", "config.json"), "utf-8"));
    return String((cfg && cfg.live_execution) || "off").trim().toLowerCase();
  } catch (_) {
    return "off";
  }
}
// hooks_enabled=false turns every hook off, except the spend gate while live execution is on:
// that mode lets approved changes reach a paid account, so its gate is not optional.
if (!HOOKS_ENABLED && !(hookMode.startsWith("spend") && liveModeQuick() === "approve")) {
  process.exit(0);
}
if (hookMode === "spend-post" && liveModeQuick() !== "approve") {
  process.exit(0);
}

// Evidence-label check runs only where client work happens (same test as tyrion-hook.py is_tyrion_workspace).
function isTyrionWorkspaceQuick() {
  if ((process.env.TYRION_WORKSPACE || "").trim()) return true;
  const proj = path.resolve(process.env.CLAUDE_PROJECT_DIR || process.cwd());
  if (proj === path.resolve(PLUGIN_ROOT)) return true;
  return fs.existsSync(path.join(proj, ".tyrion")) || fs.existsSync(path.join(proj, "clients"));
}
if (hookMode === "evidence" && (PROFILE === "minimal" || !isTyrionWorkspaceQuick())) {
  process.exit(0);
}

const hookScript = path.join(PLUGIN_ROOT, "hooks", "tyrion-hook.py");
if (!fs.existsSync(hookScript)) {
  failOpenOrStrict(`hook script not found at ${hookScript}`);
}

let py = findPython();
if (!py) {
  if (hookMode === "brief") {
    process.stdout.write(PYTHON_MISSING_NOTICE + "\n");
    process.exit(0);
  }
  failOpenOrStrict("Python 3.10+ interpreter not found");
}

// Extract target file path from Claude Code PreToolUse/PostToolUse stdin payload if available
let extraArgs = [...args];
if (hookMode === "guard" && !extraArgs.includes("--target")) {
  try {
    if (!process.stdin.isTTY) {
      const rawStdin = fs.readFileSync(0, "utf-8").trim();
      if (rawStdin.startsWith("{")) {
        const payload = JSON.parse(rawStdin);
        const toolInput = payload.tool_input || payload.input || {};
        const filePath = toolInput.file_path || toolInput.path || toolInput.target_file || "";
        if (filePath) {
          extraArgs.push("--target", String(filePath));
        }
      }
    }
  } catch (_) {
    // Ignore stdin parse errors and continue
  }
}

// UserPromptSubmit payload ({"prompt": ...}) must reach the Python hook via stdin.
let stdinPayload;
if (hookMode === "route" || hookMode === "spend" || hookMode === "spend-post" || hookMode === "evidence") {
  try {
    if (!process.stdin.isTTY) stdinPayload = fs.readFileSync(0, "utf-8");
  } catch (_) {
    stdinPayload = undefined;
  }
}

try {
  const timeoutMs = hookMode === "dod" || hookMode === "evidence" ? 4500 : 15000;
  const runHook = (interp) => spawnSync(interp.cmd, [...interp.prefixArgs, hookScript, ...extraArgs], {
    encoding: "utf-8",
    ...(stdinPayload !== undefined ? { input: stdinPayload } : {}),
    timeout: timeoutMs,
    env: { ...process.env, CLAUDE_PLUGIN_ROOT: PLUGIN_ROOT, PYTHONIOENCODING: "utf-8" },
    windowsHide: true,
  });
  let res = runHook(py);
  if (res.error && res.error.code === "ENOENT" && py.cached) {
    py = findPython({ fresh: true }); // cached interpreter vanished: probe again once
    if (!py) {
      if (hookMode === "brief") {
        process.stdout.write(PYTHON_MISSING_NOTICE + "\n");
        process.exit(0);
      }
      failOpenOrStrict("Python 3.10+ interpreter not found");
    }
    res = runHook(py);
  }

  if (res.stdout) process.stdout.write(res.stdout);
  if (res.stderr) process.stderr.write(res.stderr);

  if (res.error) {
    failOpenOrStrict(`execution error: ${res.error.message}`);
  }
  if (typeof res.status === "number" && res.status !== 0) {
    process.exit(IS_STRICT ? res.status : 0);
  }
  process.exit(0);
} catch (err) {
  failOpenOrStrict(`unexpected error: ${err.message}`);
}
