#!/usr/bin/env python3
"""Tyrion hook'lari — deterministik nazorat va ECC hook profillari (LLM hukmisiz).

Qo'llab-quvvatlanadigan muhit o'zgaruvchilari (ECC 2.2 mos):
  TYRION_HOOK_PROFILE   : minimal | standard | strict (default: standard)
  TYRION_DISABLED_HOOKS : vergul bilan ajratilgan hook ID ro'yxati (session:brief,prompt:route,pre:guard,pre:spend,post:spend,post:ingest,stop:dod,stop:evidence)

Buyruqlar:
  python3 hooks/tyrion-hook.py brief     # sessiya boshi: holat + instinktlar (SessionStart, ID: session:brief)
  python3 hooks/tyrion-hook.py guard     # muhim konfiguratsiya himoyasi (PreToolUse, ID: pre:guard)
  python3 hooks/tyrion-hook.py ingest    # ingest protokoli: INDEX/LOG/graf (PostToolUse, ID: post:ingest)
  python3 hooks/tyrion-hook.py dod       # topshirish darvozasi: doctor + ingest + gate (Stop, ID: stop:dod)

Chiqish kodi: 0 — joyida, 1 — qoida buzilgan (hook bloklaydi), 2 — xato.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

HOOKS = Path(__file__).resolve().parent
VAULT = HOOKS.parent
TOOLS = VAULT / "tools"

sys.path.insert(0, str(TOOLS))

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # pragma: no cover
            pass



def is_maintainer_mode() -> bool:
    if os.environ.get("TYRION_DEV", "").strip().lower() in ("1", "true", "yes"):
        return True
    try:
        return Path.cwd().resolve() == VAULT.resolve()
    except Exception:
        return False


def get_profile() -> str:
    raw = os.environ.get("TYRION_HOOK_PROFILE", "standard").strip().lower()
    return raw if raw in ("minimal", "standard", "strict") else "standard"


def is_disabled(hook_id: str) -> bool:
    disabled = {
        x.strip().lower()
        for x in os.environ.get("TYRION_DISABLED_HOOKS", "").split(",")
        if x.strip()
    }
    if hook_id.lower() in disabled:
        return True
    profile = get_profile()
    if profile == "minimal" and hook_id in ("post:ingest", "pre:guard"):
        return True
    return False


def run(cmd: list[str], timeout: int = 120) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=str(VAULT), capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout)


# --------------------------------------------------------------------------- #
# brief — sessiya boshi (ID: session:brief)
# --------------------------------------------------------------------------- #

def cmd_brief(_args: argparse.Namespace) -> int:
    if is_disabled("session:brief"):
        return 0
    import catalog as cat  # lazy: only brief/ingest need the catalog scan
    data = cat.scan()
    notes = [VAULT / i["path"] for i in data["items"]["wiki"]]
    total_skills = data["counts"].get("skills", 0) + data["counts"].get("skills.marketing", 0)
    instincts_path = VAULT / "manifests" / "instincts.json"
    instincts_count = 0
    if instincts_path.is_file():
        try:
            instincts_count = len(json.loads(instincts_path.read_text(encoding="utf-8")).get("instincts", []))
        except Exception:
            pass

    bits: list[str] = [
        f"Tyrion: wiki {data['counts']['wiki']} · agent {data['counts']['agents']} · "
        f"skill {total_skills} · instinkt {instincts_count} · profil {get_profile()}"
    ]

    graph = VAULT / "graphify-out" / "graph.json"
    if graph.is_file() and is_maintainer_mode():  # operators cannot (and need not) rebuild the plugin's graph
        newest = max((p.stat().st_mtime for p in notes if p.is_file()), default=0)
        if newest > graph.stat().st_mtime:
            days = (newest - graph.stat().st_mtime) / 86400
            bits.append(f"graf {days:.0f} kun eski → `python3 tools/brain-graph.py build`")

    drift = [m for m in data["mirrors"] if m["status"] != "identical"]
    if drift:
        bits.append(f"⚠ {len(drift)} nusxada drift → `catalog.py sync-mirrors`")

    try:
        proj = Path(os.environ.get("CLAUDE_PROJECT_DIR", "") or Path.cwd()).resolve()
        if proj != VAULT.resolve() and (proj / ".tyrion" / "MEMORY.md").is_file():
            bits.append("loyiha xotirasi: `.tyrion/MEMORY.md` (/learn saboqlari — avval o'qing)")
    except Exception:
        pass

    bits.append(f"plagin ildizi: {VAULT.as_posix()} (nisbiy `rules/…`, `skills/…`, `tools/…` yo'llar shu ildizga nisbatan)")
    bits.append("Marketing vazifa -> `tyrion` skili (route -> o'qi -> bajar -> tekshir); agent/skill tanlash shart emas")
    print(" | ".join(bits))
    return 0


# --------------------------------------------------------------------------- #
# route — har foydalanuvchi xabarida deterministik marshrut maslahati (ID: prompt:route)
# --------------------------------------------------------------------------- #

# Harness-injected blocks that are not the user's words. Claude Code (desktop and CLI) prepends
# <system-reminder> blocks (CLAUDE.md contents, directory changes, memory notices) to the prompt;
# routing on them sends every message to whatever the reminder text mentions.
HARNESS_BLOCK_RE = re.compile(
    r"<(system-reminder|local-command-stdout|local-command-stderr|local-command-caveat|"
    r"user-prompt-submit-hook|ide_selection|ide_opened_file|ide_diagnostics)\b[^>]*>.*?</\1>",
    re.S | re.I,
)
UNCLOSED_HARNESS_RE = re.compile(r"<(system-reminder|local-command-[a-z]+)\b[^>]*>.*\Z", re.S | re.I)
SLASH_COMMAND_RE = re.compile(r"<command-(name|message)\b[^>]*>", re.I)
ROUTE_INPUT_MAX = 2000


def extract_user_prompt(raw: str) -> str:
    """Return only the user's own words from a UserPromptSubmit prompt.

    Strips harness blocks (closed ones anywhere, an unclosed one up to the end), returns "" for
    slash-command invocations (they carry their own instructions) and caps the result length.
    """
    if not raw:
        return ""
    if SLASH_COMMAND_RE.search(raw):
        return ""
    text = HARNESS_BLOCK_RE.sub(" ", raw)
    text = UNCLOSED_HARNESS_RE.sub(" ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:ROUTE_INPUT_MAX]


def _read_hook_prompt() -> str:
    if sys.stdin.isatty():
        return ""
    raw = sys.stdin.read().strip()
    if raw.startswith("{"):
        data = json.loads(raw)
        return str(data.get("prompt", "") or "") if isinstance(data, dict) else ""
    return raw


# Paid-media words that rarely show up by accident in a coding conversation. Generic words the
# router also accepts (google, client, content, video, launch, business ...) do not count here.
# The look-behind skips names such as `ai-ads`, `tools/pulse` or `meta.ads`.
STRONG_MARKETING_RE = re.compile(
    r"(?<![\w\-/.])(?:reklam\w*|реклам\w*|таргет\w*|targetolog\w*|targeting|kampaniya\w*|кампани\w*|campaigns?|"
    r"cpl|cpa|cpm|cpc|ctr|roas|lidlar\w*|lid|лид\w*|leads?|kreativ\w*|креатив\w*|auditoriya\w*|аудитори\w*|audiences?|"
    r"pixel|пиксел\w*|capi|utm|byudjet\w*|бюджет\w*|voronka\w*|воронк\w*|funnels?|ads|advert\w*|smm|"
    r"konversiya\w*|конверси\w*|conversions?|retarget\w*|lookalike|ad ?sets?|adset\w*|"
    r"marketing\w*|маркетинг\w*|targetga|targetda|sotuv\w*|продаж\w*)(?![\w\-/.])",
    re.I,
)
# Signs that the user is talking about code or the plugin itself, not about an ad account.
DEV_CONTEXT_RE = re.compile(
    r"```|(?<![\w/])[\w\-/]+\.(?:py|js|cjs|mjs|ts|tsx|json|md|ya?ml|toml|sh|ps1)\b|"
    r"\b(?:commit\w*|push|merge\w*|branch\w*|pull request|refactor\w*|traceback|stack ?trace|unittest|pytest|"
    r"test(?:lar\w*|s)?|funksiya\w*|function|class|repo\w*|plugin\w*|pulgin\w*|plagin\w*|hook\w*|router\w*|mcp|"
    r"kod\w*|code|deploy\w*|build|compile\w*|versiya\w*|version)\b",
    re.I,
)


def is_tyrion_workspace() -> bool:
    """A folder where the operator runs client work: the repo itself, a `.tyrion/` marker or a `clients/` folder."""
    if os.environ.get("TYRION_WORKSPACE", "").strip():
        return True
    try:
        cwd = Path(os.environ.get("CLAUDE_PROJECT_DIR", "") or Path.cwd()).resolve()
    except Exception:
        return False
    return cwd == VAULT.resolve() or (cwd / ".tyrion").is_dir() or (cwd / "clients").is_dir()


# --------------------------------------------------------------------------- evidence labels (stop:evidence)
KPI_NUMBER_RE = re.compile(
    r"\b(?:CPA|CPL|CPC|CPM|CTR|ROAS|ROMI|ROI|CVR|CAC|LTV|MER|AOV|CPI|CPV)\b[^\n|]{0,24}?\d", re.I)
EVIDENCE_LABEL_RE = re.compile(
    r"\b(?:MEASURED_ACCOUNT_DATA|PLATFORM_BENCHMARK|HEURISTIC_PRIOR_MODEL|USER_PROVIDED|SOURCED|ASSUMPTION|UNVERIFIED)\b|"
    r"(?:^|\n)\s*[*_>-]*\s*(?:Manba|Источник|Source)\s*[:：]", re.I)
CODE_BLOCK_RE = re.compile(r"```.*?(?:```|\Z)", re.S)
EVIDENCE_MIN_KPIS = 2


def last_assistant_text(payload: dict) -> str:
    """Text of the final assistant turn: `last_assistant_message` if the harness sends it, else the transcript tail."""
    direct = payload.get("last_assistant_message")
    if isinstance(direct, str) and direct.strip():
        return direct
    path = payload.get("transcript_path")
    if not path:
        return ""
    try:
        with open(path, "rb") as fh:
            fh.seek(0, 2)
            fh.seek(max(0, fh.tell() - 512_000))
            lines = fh.read().decode("utf-8", "replace").splitlines()
    except OSError:
        return ""
    texts: list[str] = []
    for line in reversed(lines):
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        msg = entry.get("message") if isinstance(entry, dict) else None
        if not isinstance(msg, dict):
            continue
        content = msg.get("content")
        role = msg.get("role") or entry.get("type")
        if role == "user":
            if isinstance(content, list) and content and all(isinstance(c, dict) and c.get("type") == "tool_result" for c in content):
                continue  # tool output inside the same turn
            break  # a real user message: the turn starts after it
        if role == "assistant":
            if isinstance(content, str):
                texts.append(content)
            elif isinstance(content, list):
                texts.extend(str(c.get("text") or "") for c in reversed(content) if isinstance(c, dict) and c.get("type") == "text")
    return "\n".join(reversed(texts))


def unlabeled_kpis(text: str) -> int:
    """Number of KPI figures in a reply that carries no evidence label at all (0 = fine)."""
    prose = CODE_BLOCK_RE.sub(" ", text or "")
    if EVIDENCE_LABEL_RE.search(prose) or DEV_CONTEXT_RE.search(prose):
        return 0
    n = len(KPI_NUMBER_RE.findall(prose))
    return n if n >= EVIDENCE_MIN_KPIS else 0


def cmd_evidence(args: argparse.Namespace) -> int:
    """Stop: in a Tyrion workspace, a reply with KPI figures must carry evidence labels (ID: stop:evidence).

    Asks the model once to add them (`decision: block` + reason); never twice in a row (`stop_hook_active`)."""
    if is_disabled("stop:evidence") or get_profile() == "minimal" or not is_tyrion_workspace():
        return 0
    payload: dict = {}
    if not sys.stdin.isatty():
        try:
            raw = sys.stdin.read().strip()
            payload = json.loads(raw) if raw.startswith("{") else {}
        except Exception:
            payload = {}
    if payload.get("stop_hook_active"):
        return 0
    n = unlabeled_kpis(last_assistant_text(payload))
    if n:
        print(json.dumps({"decision": "block", "reason": (
            f"Tyrion evidence check: the reply states {n} KPI figures without any evidence label. Rewrite it once, "
            "same numbers, in the user's language: put a label on each figure (MEASURED_ACCOUNT_DATA, USER_PROVIDED, "
            "PLATFORM_BENCHMARK, HEURISTIC_PRIOR_MODEL, ASSUMPTION or UNVERIFIED) and end with a line "
            "'Manba: <file/export/MCP tool> · <date>' (rules/00-manba.md). If a figure has no source, say so instead "
            "of keeping it.")}, ensure_ascii=False))
    return 0


def should_route(prompt: str, workspace: bool) -> bool:
    """Cheap pre-filter before the router.

    Two or more distinct paid-media words always route. Inside a Tyrion workspace the router's own
    scope gate decides everything else, except prompts that read as a code/plugin conversation
    with no paid-media word. Elsewhere (Tyrion installed as a plugin, user coding in another
    project) one paid-media word is needed and the prompt must not read as a code conversation.
    """
    hits = {m.group(0).lower() for m in STRONG_MARKETING_RE.finditer(prompt)}
    if len(hits) >= 2:
        return True
    dev = DEV_CONTEXT_RE.search(prompt) is not None
    if workspace:
        return bool(hits) or not dev
    return bool(hits) and not dev


def cmd_route(_args: argparse.Namespace) -> int:
    """UserPromptSubmit: stdin JSON {"prompt": ...}. Marketing so'rovlari uchun 1 qatorli marshrut maslahati chiqaradi
    (0 token tahlil; fayl yuklamaydi). Marketingga aloqasiz xabarda JIM turadi. Hech qachon bloklamaydi.
    Faqat foydalanuvchi so'zlari tahlil qilinadi: harness bloklari (`<system-reminder>` va h.k.) olib tashlanadi."""
    if is_disabled("prompt:route") or get_profile() == "minimal":
        return 0
    try:
        prompt = extract_user_prompt(_read_hook_prompt())
    except Exception:
        return 0
    if len(prompt) < 8 or prompt.startswith("/"):
        return 0
    workspace = is_tyrion_workspace()
    if not should_route(prompt, workspace):
        return 0
    # Boshqa loyihada bitta so'z ("sotuv", "lid") tasodifan chiqishi mumkin: u holda bu buyruq emas, taklif.
    sure = workspace or len({m.group(0).lower() for m in STRONG_MARKETING_RE.finditer(prompt)}) >= 2
    first = ("BIRINCHI QADAM (majburiy): Skill tool bilan `tyrion` skilini chaqiring" if sure
             else "Agar so'rov haqiqatan reklama yoki marketing haqida bo'lsa: Skill tool bilan `tyrion` skilini chaqiring")
    order, other = ("; uni chaqirmasdan javob yozmang", "") if sure else ("", " Boshqa mavzu bo'lsa, bu qatorni e'tiborsiz qoldiring.")
    try:
        sys.path.insert(0, str(TOOLS))
        import importlib
        ss = importlib.import_module("skill-search")
        plan = ss.route_task(prompt, load=False, context_mode="manifest")
    except Exception:
        return 0
    if plan.get("status") not in ("ready", "fallback_ready", "blocked_mutation_approval"):
        return 0
    ep = plan.get("execution_plan")
    if ep:
        spec = [s["agent"] for s in ep["stages"] if s["agent"] != "conductor"]
        flow = " > ".join("||".join(lvl) for lvl in ep["parallel_levels"])
        print(f"[tyrion-route] workflow={ep['workflow_id']} primary={plan['primary_agent']} mutaxassislar={len(set(spec))} bosqichlar: {flow}. {first} va javobni shu skill protokoli bo'yicha tuzing{order}. Mutaxassislar uni qayta chaqirmaydi.{other}")
    else:
        sup = ",".join(plan.get("supporting_agents", [])) or "-"
        guess = plan.get("agent_choice", {}).get("trust") == "low"
        note = "TAXMIN (faqat so'z o'xshashligi; so'rov ma'nosiga qarab mos mutaxassisni o'zingiz tanlang) " if guess else ""
        print(f"[tyrion-route] {note}primary={plan['primary_agent']} yordamchi={sup} skill={','.join(plan.get('required_skills', []))} . {first} va shu protokol bo'yicha javob bering.{other}")
    return 0


# --------------------------------------------------------------------------- #
# guard — konfiguratsiya va generatsiya reestrini himoya qilish (ID: pre:guard)
# --------------------------------------------------------------------------- #

PROTECTED_GENERATED = {"manifests/catalog.json", "graphify-out/graph.json"}

# Sir (secret) fayllar: ularga yozish `strict` profilida bloklanadi (exit 2), `standard` da ogohlantiriladi.
SECRET_BASENAME_RE = re.compile(
    r"^(\.env(\..+)?|\.envrc|\.netrc|\.pgpass|\.npmrc|\.pypirc|id_(rsa|dsa|ecdsa|ed25519)|credentials(\.json)?|"
    r"secrets?\.(json|ya?ml|toml)|service[-_]account.*\.json|token\.json|.*\.(pem|key|p12|pfx|jks|keystore))$",
    re.IGNORECASE,
)
SECRET_SAFE_BASENAME_RE = re.compile(r"^\.env\.(example|sample|template|dist|defaults)$", re.IGNORECASE)


def is_secret_path(target: str) -> bool:
    """Fayl nomi bo'yicha (kontentni o'qimasdan) sir saqlashi ehtimoli yuqori fayllarni aniqlaydi."""
    base = target.replace("\\", "/").rstrip("/").rsplit("/", 1)[-1]
    if not base or SECRET_SAFE_BASENAME_RE.match(base):
        return False
    return bool(SECRET_BASENAME_RE.match(base))


def _emit(msg: str, also_stdout: bool = False) -> None:
    # Claude Code exit 2 da stderr'ni modelga qaytaradi; ogohlantirishlar ham shu kanalda.
    print(msg, file=sys.stderr)
    if also_stdout:
        print(msg)  # eski iste'molchilar (testlar, qo'lda ishga tushirish) stdout'ni o'qiydi


def cmd_guard(args: argparse.Namespace) -> int:
    if is_disabled("pre:guard"):
        return 0
    raw_target = (args.target or "").strip()
    if not raw_target and not sys.stdin.isatty():
        try:
            stdin_data = sys.stdin.read().strip()
            if stdin_data.startswith("{"):
                payload = json.loads(stdin_data)
                t_in = payload.get("tool_input") or payload.get("input") or {}
                raw_target = str(t_in.get("file_path") or t_in.get("path") or t_in.get("target_file") or "")
        except Exception:
            raw_target = ""
    target = raw_target.replace("\\", "/").strip()

    # 1) Sir fayllar — loyiha ildizidan qat'i nazar (sir hamma joyda sir)
    if target and is_secret_path(target):
        if get_profile() == "strict":
            _emit(f"✗ HIMOYA (pre:guard, strict): '{target}' sir (secret) fayli — unga yozish bloklandi. "
                  "Kalitlarni muhit o'zgaruvchisi yoki sir menejeri orqali bering; `.env.example` ga faqat placeholder yozing.")
            return 2
        _emit(f"⚠ HIMOYA (pre:guard): '{target}' sir (secret) fayliga o'xshaydi — haqiqiy kalit/token yozmang "
              "(`strict` profilida bu yozuv bloklanadi).")
        return 0

    # 2) Generatsiya fayllari — faqat ombor ichida
    # If target is an absolute path outside VAULT, never block user files in another project
    if target and Path(raw_target).is_absolute():
        try:
            resolved_target = Path(raw_target).resolve()
            if VAULT.resolve() not in resolved_target.parents and resolved_target != VAULT.resolve():
                return 0
        except Exception:
            return 0
    if any(target.endswith(p) for p in PROTECTED_GENERATED):
        _emit(f"⚠ HIMOYA (pre:guard): '{target}' generatsiya fayli — qo'lda tahrirlamang (`catalog.py build` / `brain-graph.py build` ishlating).", also_stdout=True)
        if get_profile() == "strict":
            return 2
        return 0 if args.warn_only else 2
    if not args.quiet:
        print("✓ pre:guard: ruxsat berildi")
    return 0


# --------------------------------------------------------------------------- #
# ingest — CLAUDE.md ingest protokoli nazorati (ID: post:ingest)
# --------------------------------------------------------------------------- #

def cmd_spend(args: argparse.Namespace) -> int:
    """PreToolUse: MCP yozish asboblari uchun Spend-Guard darvozasi (ID: pre:spend). Mantiq: tools/spend_gate.py."""
    if is_disabled("pre:spend"):
        return 0
    import spend_gate  # noqa: PLC0415 — sys.path'ga TOOLS yuqorida qo'shilgan
    payload: dict = {}
    if not sys.stdin.isatty():
        try:
            raw = sys.stdin.read().strip()
            payload = json.loads(raw) if raw.startswith("{") else {}
        except Exception:
            payload = {}
    out = spend_gate.hook_output(spend_gate.consume_packet(spend_gate.evaluate(payload, get_profile()), payload))
    if out:
        print(json.dumps(out, ensure_ascii=False))
    return 0


def cmd_spend_post(args: argparse.Namespace) -> int:
    """PostToolUse: live_execution=approve bo'lsa bajarilgan MCP yozuvini packet + changes/log.jsonl ga yozadi (ID: post:spend)."""
    if is_disabled("post:spend"):
        return 0
    import spend_gate  # noqa: PLC0415
    payload: dict = {}
    if not sys.stdin.isatty():
        try:
            raw = sys.stdin.read().strip()
            payload = json.loads(raw) if raw.startswith("{") else {}
        except Exception:
            payload = {}
    out = spend_gate.post_hook_output(spend_gate.record_execution(payload))
    if out:
        print(json.dumps(out, ensure_ascii=False))
    return 0


def _today() -> str:
    return date.today().isoformat()


def cmd_ingest(args: argparse.Namespace) -> int:
    if is_disabled("post:ingest") or not is_maintainer_mode():
        return 0
    problems: list[str] = []
    import catalog as cat  # lazy: only brief/ingest need the catalog scan
    data = cat.scan()
    notes = data["items"]["wiki"]

    index_path = VAULT / "INDEX.md"
    index_text = index_path.read_text(encoding="utf-8") if index_path.is_file() else ""
    not_indexed = [n["name"] for n in notes if n["name"] not in index_text]

    log_path = VAULT / "LOG.md"
    log_text = log_path.read_text(encoding="utf-8") if log_path.is_file() else ""
    today = _today()

    today_notes = []
    for n in notes:
        n_path = VAULT / n["path"]
        if n_path.is_file():
            raw_txt = n_path.read_text(encoding="utf-8", errors="replace")
            m_upd = re.search(r"^updated:\s*['\"]?(\d{4}-\d{2}-\d{2})['\"]?\s*$", raw_txt, re.M)
            if m_upd and m_upd.group(1) == today:
                today_notes.append(n)
    if today_notes and today not in log_text:
        problems.append(f"bugun {len(today_notes)} qayd yozilgan, LOG.md da '{today}' qatori yo'q")

    for name in not_indexed:
        problems.append(f"INDEX.md da yo'q: {name}")

    if not problems:
        script = TOOLS / "brain-graph.py"
        if script.is_file():
            try:
                run([sys.executable, str(script), "build"], timeout=60)
            except Exception:
                pass
        if not args.quiet:
            print(f"✓ ingest protokoli joyida ({len(notes)} qayd, INDEX qamrovi to'liq; graf yangilandi)")
        return 0

    print("⚠ INGEST PROTOKOLI BUZILGAN (CLAUDE.md: raw → wiki → INDEX → LOG):")
    for line in problems[:8]:
        print(f"  - {line}")
    if len(problems) > 8:
        print(f"  ... yana {len(problems) - 8} ta")
    print("  Tuzatish: `python3 tools/vault-audit.py --write` va LOG.md tepasiga sana muhrlang.")
    strict = (get_profile() == "strict") and not args.warn_only
    return 1 if (not args.warn_only or strict) else 0


# --------------------------------------------------------------------------- #
# dod — topshirish darvozasi (doctor + ingest + vault-audit --gate, ID: stop:dod)
# --------------------------------------------------------------------------- #

def cmd_dod(args: argparse.Namespace) -> int:
    if is_disabled("stop:dod") or not is_maintainer_mode():
        return 0
    failures: list[str] = []

    try:
        proc = run([sys.executable, str(TOOLS / "doctor.py"), "--quick", "--json"], timeout=180)
        payload = json.loads(proc.stdout or "{}")
        checks = payload.get("checks", [])
        if not checks and proc.returncode != 0:
            failures.append(f"doctor xato kodi bilan tugadi (rc={proc.returncode})")
        for check in checks:
            if check["status"] == "fail":
                failures.append(f"{check['check']}: {check['detail']}")
    except Exception as exc:
        failures.append(f"doctor ishga tushmadi: {exc}")

    try:
        shield_proc = run([sys.executable, str(TOOLS / "tyrion-shield.py"), "scan", "--json"], timeout=60)
        sh_payload = json.loads(shield_proc.stdout or "{}")
        if sh_payload.get("summary", {}).get("errors", 0) > 0 or shield_proc.returncode != 0:
            failures.append("TyrionShield xavfsizlik tekshiruvida xato topildi")
    except Exception as exc:
        failures.append(f"TyrionShield ishga tushmadi: {exc}")

    ingest = cmd_ingest(argparse.Namespace(warn_only=True, quiet=True))
    if ingest != 0:
        failures.append("ingest protokoli buzilgan (batafsil: hooks/tyrion-hook.py ingest)")

    gate_proc = run([sys.executable, str(TOOLS / "vault-audit.py"), str(VAULT), "--gate"], timeout=120)
    if gate_proc.returncode != 0:
        failures.append("vault-audit --gate: bilim qatlami yoki LOG.md delivery gate yopiq")

    if not failures:
        print("✓ topshirish darvozasi: to'siq yo'q")
        return 0

    print("✗ TOPSHIRISH DARVOZASI YOPIQ:")
    for line in failures:
        print(f"  - {line}")
    if get_profile() == "strict" and not args.warn_only:
        return 1
    return 0 if args.warn_only else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tyrion-hook.py", description="Tyrion deterministik hook'lari")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("brief", help="sessiya boshi holati (session:brief)").set_defaults(func=cmd_brief)

    sub.add_parser("route", help="har xabarda marshrut maslahati (prompt:route)").set_defaults(func=cmd_route)

    guard = sub.add_parser("guard", help="generatsiya va config himoyasi (pre:guard)")
    guard.add_argument("--target", default="", help="tekshirilayotgan fayl yo'li")
    guard.add_argument("--warn-only", action="store_true")
    guard.add_argument("--quiet", action="store_true")
    guard.set_defaults(func=cmd_guard)

    sub.add_parser("spend", help="MCP yozish asboblari Spend-Guard darvozasi (pre:spend)").set_defaults(func=cmd_spend)
    sub.add_parser("spend-post", help="jonli ijro jurnali: bajarilgan MCP yozuvi (post:spend)").set_defaults(func=cmd_spend_post)
    sub.add_parser("evidence", help="javobdagi KPI raqamlari dalil yorlig'isiz bo'lmasin (stop:evidence)").set_defaults(func=cmd_evidence)

    ingest = sub.add_parser("ingest", help="ingest protokoli nazorati (post:ingest)")
    ingest.add_argument("--warn-only", action="store_true", help="xato kodisiz, faqat ogohlantirish")
    ingest.add_argument("--quiet", action="store_true", help="muammo bo'lmasa jim turadi")
    ingest.set_defaults(func=cmd_ingest)

    dod = sub.add_parser("dod", help="topshirish darvozasi (stop:dod)")
    dod.add_argument("--warn-only", action="store_true",
                     help="faqat ogohlantiradi (Stop hook uchun — ishni bloklamaydi)")
    dod.set_defaults(func=cmd_dod)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except Exception as exc:
        print(f"⚠ tyrion-hook warning: {exc} (non-blocking)", file=sys.stderr)
        return 2 if get_profile() == "strict" else 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception as _exc:
        print(f"⚠ tyrion-hook warning: {_exc} (non-blocking)", file=sys.stderr)
        raise SystemExit(2 if get_profile() == "strict" else 0)
