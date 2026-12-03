#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""瑞典皇家科学院（南武分会）官网生成器

产出一个自包含的 index.html：照片、期刊合订版、捐献图、账号快照全部内嵌，
单独发布这一个文件即可完整运行（适配 WorkBuddy 轻量发布）。
按目录部署时，运行时还会优先读取线上 owner/、leader/、账号名录、donate.jpg。

用法（仅本地预览 / 改文案时才需要）：
    python3 build_site.py
"""

from pathlib import Path
from html import escape
from urllib.parse import quote
import base64
import hashlib
import json
import re

BASE = Path(__file__).resolve().parent
OWNER = BASE / "owner"
LEADER = BASE / "leader"
OUT = BASE / "index.html"

DOWNLOAD_STEM = "《R&J Lastest》"
ACCOUNT_FILE = BASE / "account.txt"
DONATE_FILE = BASE / "donate.jpg"

NORMAL_PASSWORD = "20thsjqwm"
ADMIN_NAME = "admin"
ADMIN_PASSWORD = "207rdhjkxy"
GUEST_NAME = "guest"
GUEST_PASSWORD = "12345678"

IMAGE_EXTS = {
    ".jpg", ".jpeg", ".jfif", ".png", ".webp", ".gif",
    ".bmp", ".avif", ".heic", ".heif", ".tif", ".tiff", ".svg",
}
IMAGE_MIME = {
    ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".jfif": "image/jpeg",
    ".png": "image/png", ".webp": "image/webp", ".gif": "image/gif",
    ".bmp": "image/bmp", ".avif": "image/avif",
    ".heic": "image/heic", ".heif": "image/heif",
    ".tif": "image/tiff", ".tiff": "image/tiff", ".svg": "image/svg+xml",
}

# 领导名册：文件名（不含扩展名） -> (职务, 英文职务, 简介)
ROSTER = {
    "旭日": (
        "会长兼主席", "President & Chairman",
        "主持本会月度评议与奖项颁授，统筹院务、章程解释及档案归档。凡遇重大争议，由其召集当日尚未就寝之院士合议裁决；据传其床铺最靠近门口，故常第一个得知外卖送达。",
    ),
    "松柏常端正": (
        "副会长兼涉外事务部部长", "Vice President & Minister of Foreign Affairs",
        "主管本会对外联络、英文文书与国际交涉，负责将本院「伟大」成果以得体措辞译介至境外。凡外教来函、跨宿舍学术往来及涉外措辞审定，悉归其统筹。",
    ),
}
DEFAULT_ROSTER = (
    "本院院士", "Fellow of the Chapter",
    "本院院士，长期参与月度评议与档案归档，具体职务以院务处最新公告为准。",
)


def natural_key(name: str):
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", name.lower())]


def scan_images(folder: Path):
    if not folder.exists():
        folder.mkdir(parents=True, exist_ok=True)
    files = [p for p in folder.rglob("*")
             if p.is_file() and p.suffix.lower() in IMAGE_EXTS]
    return sorted(files, key=lambda p: natural_key(p.relative_to(folder).as_posix()))


def data_url(path: Path) -> str:
    mime = IMAGE_MIME.get(path.suffix.lower(), "application/octet-stream")
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def lookup_role(name: str):
    for roster_name, info in ROSTER.items():
        if roster_name.lower() == name.lower():
            return info
    return DEFAULT_ROSTER


def roster_order(path: Path):
    name = path.stem
    key = next((i for i, n in enumerate(ROSTER) if n.lower() == name.lower()), None)
    return (0, key) if key is not None else (1, natural_key(name))


def photo_card(path: Path, index: int) -> str:
    name = escape(path.stem)
    src = data_url(path)
    return f"""      <article class="card">
        <div class="frame"><img src="{src}" alt="得主照片：{name}" loading="lazy"></div>
        <div class="no">ARCHIVE NO.{index:02d}</div>
        <div class="name">{name}</div>
        <div class="award">第 {index} 届 · 诺贝尔奖</div>
      </article>"""


def leader_row(path, name: str, index: int) -> str:
    role, role_en, bio = lookup_role(name)
    if path is None:
        photo = f'<div class="leader-photo empty-frame"><span>{escape(name[:2])}</span></div>'
    else:
        photo = (f'<div class="leader-photo"><img src="{data_url(path)}" '
                 f'alt="领导照片：{escape(name)}" loading="lazy"></div>')
    return f"""      <article class="leader-row">
        {photo}
        <div class="leader-info">
          <div class="no">院务档案 NO.{index:02d}</div>
          <div class="leader-name">{escape(name)}</div>
          <div class="role">{escape(role)}</div>
          <div class="role-en">{escape(role_en)}</div>
          <p class="leader-bio">{escape(bio)}</p>
        </div>
      </article>"""


def guess_mime(path: Path, head: bytes) -> str:
    if head.startswith(b"%PDF"):
        return "application/pdf"
    return {
        ".pdf": "application/pdf", ".zip": "application/zip",
        ".doc": "application/msword",
        ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ".txt": "text/plain", ".epub": "application/epub+zip",
        ".rar": "application/vnd.rar", ".7z": "application/x-7z-compressed",
    }.get(path.suffix.lower(), "application/octet-stream")


def find_download_file():
    exact = BASE / DOWNLOAD_STEM
    if exact.is_file():
        return exact
    candidates = [p for p in BASE.iterdir() if p.is_file()
                  and (p.stem == DOWNLOAD_STEM or
                       "lastest" in p.name.lower() or "latest" in p.name.lower())
                  and p.name not in {"index.html", "build_site.py"}]
    return sorted(candidates, key=lambda p: natural_key(p.name))[0] if candidates else None


def read_accounts():
    if not ACCOUNT_FILE.is_file():
        return ["admin", "member01", "member02"]
    names = []
    for line in ACCOUNT_FILE.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if s and not s.startswith("#"):
            names.append(s)
    return names


TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">
<title>瑞典皇家科学院（南武分会）· 官方网站</title>
<style>
:root{
  --font:"Microsoft YaHei","微软雅黑","Microsoft YaHei UI","PingFang SC","WenQuanYi Micro Hei",sans-serif;
  --ink:#1b2b45; --muted:#687b95;
  --blue:#1f6feb; --cyan:#12a5a0; --gold:#e8a62c;
  --line:rgba(31,111,235,.16); --card:#ffffff;
}
*{box-sizing:border-box}
[hidden]{display:none!important}
html{scroll-snap-type:y mandatory;scroll-behavior:smooth;background:#f7faff}
body{margin:0;color:var(--ink);font-family:var(--font);-webkit-font-smoothing:antialiased}
body.locked{overflow:hidden}
a{color:inherit;text-decoration:none}
button,input{font-family:var(--font)}

/* ---------- 登录门禁 ---------- */
.login-gate{position:fixed;inset:0;z-index:1000;display:grid;place-items:center;
  padding:24px;overflow:auto;
  background:
    radial-gradient(circle at 15% 18%,rgba(31,111,235,.20),transparent 40%),
    radial-gradient(circle at 85% 80%,rgba(232,166,44,.22),transparent 42%),
    linear-gradient(155deg,#e8f3ff,#f8fbff 48%,#fff8e8)}
.login-card{width:min(420px,100%);background:#fff;border:1px solid var(--line);
  border-radius:18px;padding:34px 30px 30px;box-shadow:0 24px 60px rgba(27,43,69,.16);
  text-align:center}
.login-seal{width:58px;height:58px;border-radius:50%;margin:0 auto 18px;
  background:linear-gradient(145deg,var(--blue),var(--cyan));color:#fff;
  display:grid;place-items:center;font-size:17px;letter-spacing:1px;font-weight:700;
  box-shadow:0 8px 20px rgba(31,111,235,.3)}
.login-card h1{font-size:24px;letter-spacing:.12em;margin:0 0 6px}
.login-card .en{font-size:10px;letter-spacing:.22em;color:var(--cyan);
  text-transform:uppercase;margin-bottom:6px}
.login-card .hint{font-size:12px;color:var(--muted);letter-spacing:.05em;
  line-height:1.8;margin-bottom:24px}
.field{text-align:left;margin-bottom:14px}
.field label{display:block;font-size:11px;letter-spacing:.16em;color:var(--muted);
  margin-bottom:7px}
.field input{width:100%;height:46px;padding:0 14px;border:1px solid var(--line);
  border-radius:10px;background:#f7faff;color:var(--ink);font-size:15px;outline:none;
  transition:border-color .25s,box-shadow .25s}
.field input:focus{border-color:var(--blue);box-shadow:0 0 0 3px rgba(31,111,235,.12)}
.login-btn{width:100%;height:48px;margin-top:8px;border:0;border-radius:12px;
  color:#fff;font-size:15px;font-weight:600;letter-spacing:.16em;cursor:pointer;
  background:linear-gradient(100deg,var(--blue),var(--cyan));
  box-shadow:0 10px 22px rgba(31,111,235,.26);transition:filter .25s,transform .25s}
.login-btn:hover{filter:brightness(1.06);transform:translateY(-2px)}
.login-err{min-height:20px;margin-top:12px;font-size:12px;color:#d2483e;
  letter-spacing:.04em;line-height:1.7;text-align:left;padding:0 2px}
.login-btn:disabled{opacity:.65;cursor:wait;transform:none;filter:none}
.login-foot{margin-top:16px;font-size:10px;letter-spacing:.06em;color:#9aa9bd;line-height:1.8}

/* ---------- 顶栏 ---------- */
.topbar{position:fixed;top:0;left:0;right:0;height:72px;z-index:100;
  display:flex;align-items:center;justify-content:space-between;gap:18px;
  padding:0 clamp(20px,4vw,60px);
  background:rgba(255,255,255,.92);backdrop-filter:blur(12px);
  border-bottom:1px solid var(--line);box-shadow:0 4px 22px rgba(27,43,69,.06)}
.brand{display:flex;align-items:center;gap:12px;flex-shrink:0}
.seal{width:36px;height:36px;border-radius:50%;flex-shrink:0;
  background:linear-gradient(145deg,var(--blue),var(--cyan));color:#fff;
  display:grid;place-items:center;font-size:12px;letter-spacing:1px;
  box-shadow:0 4px 12px rgba(31,111,235,.28)}
.brand-text{display:flex;flex-direction:column;line-height:1.35}
.brand-cn{font-size:14px;letter-spacing:1.6px;font-weight:600;color:var(--ink)}
.brand-en{font-size:8px;letter-spacing:1.1px;color:var(--muted);text-transform:uppercase}
.nav{display:flex;gap:clamp(10px,1.8vw,28px);flex:1;justify-content:center}
.nav a{font-size:12px;letter-spacing:1.4px;padding:8px 2px;color:#5b6c85;
  position:relative;white-space:nowrap;transition:color .3s}
.nav a::after{content:"";position:absolute;left:0;right:100%;bottom:0;height:2px;
  border-radius:2px;background:linear-gradient(90deg,var(--blue),var(--gold));transition:right .3s}
.nav a:hover,.nav a.active{color:var(--blue);font-weight:600}
.nav a:hover::after,.nav a.active::after{right:0}
.user-box{display:flex;align-items:center;gap:10px;flex-shrink:0}
.user-chip{font-size:11px;letter-spacing:.06em;color:var(--blue);
  background:rgba(31,111,235,.08);border:1px solid var(--line);
  padding:6px 12px;border-radius:20px;white-space:nowrap;max-width:150px;
  overflow:hidden;text-overflow:ellipsis}
.user-chip.admin{color:#a5680a;background:rgba(232,166,44,.14);border-color:rgba(232,166,44,.35)}
.user-chip.guest{color:var(--muted);background:rgba(104,123,149,.10);border-color:rgba(104,123,149,.30)}
.logout-btn{border:1px solid var(--line);background:#fff;color:var(--muted);
  font-size:11px;letter-spacing:.06em;padding:6px 12px;border-radius:20px;
  cursor:pointer;white-space:nowrap;transition:all .25s}
.logout-btn:hover{color:var(--blue);border-color:var(--blue)}
/* 与顶栏身份徽标同款：朴素淡蓝胶囊，无渐变/阴影/加粗 */
#viewAccountsBtn{display:none;cursor:pointer;transition:border-color .25s,color .25s}
body.show-acct #viewAccountsBtn{display:inline-block}
#viewAccountsBtn:hover{border-color:var(--blue);color:var(--blue)}

/* ---------- 管理员：在案账户弹窗 ---------- */
.acct-modal{position:fixed;inset:0;z-index:1200;display:grid;place-items:center;
  padding:20px;background:rgba(16,28,48,.55);backdrop-filter:blur(4px)}
.acct-card{width:min(460px,100%);max-height:86vh;overflow:auto;background:#fff;
  border:1px solid var(--line);border-radius:16px;padding:24px 26px 22px;
  box-shadow:0 24px 60px rgba(27,43,69,.24)}
.acct-head{display:flex;align-items:center;justify-content:space-between;
  border-bottom:1px solid var(--line);padding-bottom:12px;margin-bottom:16px}
.acct-head h3{margin:0;font-size:18px;letter-spacing:.1em;color:var(--ink)}
.acct-x{border:0;background:transparent;color:var(--muted);font-size:24px;
  line-height:1;cursor:pointer;padding:0 4px}
.acct-x:hover{color:var(--blue)}
.acct-summary{font-size:13px;letter-spacing:.06em;color:var(--blue);
  background:rgba(31,111,235,.07);border:1px solid var(--line);
  border-radius:10px;padding:10px 14px;margin-bottom:10px;font-weight:600}
.acct-source{font-size:11px;letter-spacing:.05em;color:var(--muted);margin-bottom:14px}
.acct-table{width:100%}
.acct-tr{display:grid;grid-template-columns:1fr 1.45fr .95fr;gap:10px;
  align-items:start;padding:9px 2px;border-bottom:1px dashed var(--line);
  font-size:13px;line-height:1.7}
.acct-tr:last-child{border-bottom:0}
.acct-th{padding-top:2px;padding-bottom:8px;border-bottom:1px solid var(--line);
  font-size:11px;letter-spacing:.14em;color:var(--muted);font-weight:600}
.acct-th span:nth-child(2),.acct-th span:nth-child(3){text-align:left}
.acct-name{font-weight:600;color:var(--ink);word-break:break-all}
.acct-pw{color:#4a5d78;word-break:break-all}
.acct-pw b{color:var(--gold);font-weight:600}
.acct-role{color:var(--blue);word-break:break-all}
.acct-role .r-admin{color:#a5680a;font-weight:600}
.acct-role .r-guest{color:var(--muted)}
.acct-legend{font-size:11px;line-height:1.8;color:var(--muted);
  margin-top:12px;letter-spacing:.03em}
.acct-build{font-size:10px;line-height:1.7;color:#9aa9bd;
  margin-top:8px;letter-spacing:.03em;word-break:break-all}
.acct-ok{display:block;width:100%;margin-top:18px;height:42px;border:0;border-radius:12px;
  background:linear-gradient(100deg,var(--blue),var(--cyan));color:#fff;
  font-family:var(--font);font-size:14px;letter-spacing:.12em;font-weight:600;cursor:pointer}
.acct-ok:hover{filter:brightness(1.06)}

/* ---------- 整屏栏目 ---------- */
.section{height:100vh;height:100dvh;scroll-snap-align:start;scroll-snap-stop:always;
  position:relative;overflow-x:hidden;overflow-y:auto;
  padding:104px clamp(24px,7vw,120px) 48px;
  display:flex;flex-direction:column;align-items:center}
.section > *{width:100%;max-width:1080px;flex-shrink:0;position:relative;z-index:1}
.section::before{content:"";position:absolute;inset:0;pointer-events:none;z-index:0;
  background-image:
    radial-gradient(circle at 12% 18%,rgba(31,111,235,.10),transparent 38%),
    radial-gradient(circle at 88% 78%,rgba(232,166,44,.12),transparent 40%),
    linear-gradient(rgba(31,111,235,.04) 1px,transparent 1px),
    linear-gradient(90deg,rgba(31,111,235,.04) 1px,transparent 1px);
  background-size:auto,auto,48px 48px,48px 48px}
.s1{--g:1;background:linear-gradient(160deg,#e8f3ff 0%,#f8fbff 48%,#fff8e8 100%)}
.s2{background:linear-gradient(160deg,#e4f8f3 0%,#f7fdfb 48%,#fff8e8 100%)}
.s3{background:linear-gradient(160deg,#fff0da 0%,#fffaf2 48%,#eef5ff 100%)}
.s4{background:linear-gradient(160deg,#ecebff 0%,#f9f8ff 48%,#fff5e5 100%)}
.s5{background:linear-gradient(160deg,#e6f7ff 0%,#f7fcff 48%,#fff1e0 100%)}

/* ---------- 通用排版：大标题一律居中 ---------- */
.eyebrow{text-align:center;font-size:11px;letter-spacing:.4em;text-transform:uppercase;
  color:var(--blue);margin-bottom:20px;font-weight:600}
h1,h2{text-align:center;font-weight:700;color:var(--ink)}
h1{font-size:clamp(30px,4.6vw,62px);letter-spacing:.1em;margin:0 0 14px}
.sub-en{text-align:center;font-size:clamp(12px,1.35vw,17px);letter-spacing:.08em;
  color:var(--cyan);margin-bottom:28px}
.rule{width:96px;height:2px;border-radius:2px;margin:0 auto 30px;
  background:linear-gradient(90deg,transparent,var(--gold),transparent)}
.lead{max-width:780px;margin:0 auto;font-size:clamp(14px,1.3vw,17px);line-height:2.15;
  letter-spacing:.045em;color:#31445f;text-align:justify}
.meta{display:flex;flex-wrap:wrap;justify-content:center;max-width:960px;margin:38px auto 0;
  padding:16px 0;border-top:1px solid var(--line);border-bottom:1px solid var(--line)}
.meta div{padding:6px 26px;border-right:1px solid var(--line);text-align:center}
.meta div:last-child{border-right:0}
.meta span{display:block;font-size:10px;letter-spacing:.2em;color:var(--muted);
  text-transform:uppercase;margin-bottom:7px}
.meta strong{font-size:14px;letter-spacing:.08em;font-weight:600;color:var(--ink)}

/* 第一栏：内容整块垂直居中 */
.s1 .intro-inner{margin:auto 0}
.s1 .eyebrow{margin-bottom:calc(28px * var(--g))}
.s1 h1{margin-bottom:calc(20px * var(--g))}
.s1 .sub-en{margin-bottom:calc(34px * var(--g))}
.s1 .rule{margin:0 auto calc(40px * var(--g))}
.s1 .lead{letter-spacing:.055em}
.s1 .lead + .lead{margin-top:calc(20px * var(--g))}
.s1 .meta{margin-top:calc(56px * var(--g));padding:calc(20px * var(--g)) 0}

/* ---------- 第二栏：得主档案（居中排布 + 点击看大图） ---------- */
.sec-head{display:flex;align-items:baseline;justify-content:center;gap:18px;
  flex-wrap:wrap;text-align:center}
.sec-head h2{font-size:clamp(26px,3.2vw,44px);letter-spacing:.14em;margin:0}
.sec-head em{font-size:13px;color:var(--muted);letter-spacing:.1em;font-style:normal}
.archive-tools{margin-top:16px;display:flex;align-items:center;justify-content:center;gap:12px;
  flex-wrap:wrap;margin-bottom:22px}
.sync-btn{border:1px solid rgba(31,111,235,.35);background:#fff;color:var(--blue);
  font-family:var(--font);font-size:12px;letter-spacing:.08em;font-weight:600;
  padding:8px 16px;border-radius:20px;cursor:pointer;transition:all .25s;white-space:nowrap}
.sync-btn:hover{background:linear-gradient(100deg,var(--blue),var(--cyan));
  color:#fff;border-color:transparent;box-shadow:0 6px 16px rgba(31,111,235,.25)}
.sync-btn.admin-btn{border-color:rgba(232,166,44,.55);color:#a5680a}
.sync-btn.admin-btn:hover{background:linear-gradient(100deg,#e8a62c,#f0c46a);color:#fff}
.admin-only{display:none}
body.is-admin .admin-only{display:inline-block}
#uploadJournalBtn{display:block;margin:14px auto 0;vertical-align:middle}
.admin-tools{flex-wrap:wrap;justify-content:center;gap:10px;
  margin-top:14px;width:100%}
#adminTools{display:none}
body.is-admin #adminTools{display:flex}
.mini-btn{border:1px solid rgba(31,111,235,.45);background:#fff;color:var(--blue);
  font-family:var(--font);font-size:12px;font-weight:600;letter-spacing:.04em;
  padding:9px 16px;border-radius:20px;cursor:pointer;transition:all .25s;white-space:nowrap}
.mini-btn:hover{background:rgba(31,111,235,.09);transform:translateY(-2px)}
.mini-btn.gold{border-color:rgba(232,166,44,.65);color:#a5680a;
  background:linear-gradient(100deg,#fff8e8,#fff)}
.mini-btn.gold:hover{background:linear-gradient(100deg,#f7e2b0,#fff3d4)}
.dl-note b{color:var(--blue);font-weight:600}
.sync-note{font-size:11px;letter-spacing:.06em;color:var(--muted);text-align:center}
.gallery{display:flex;flex-wrap:wrap;justify-content:center;align-content:flex-start;
  gap:clamp(16px,2.2vw,30px);overflow-y:auto;padding:4px 4px 26px;
  flex:1 1 0;min-height:0}
.gallery::-webkit-scrollbar{width:6px}
.gallery::-webkit-scrollbar-thumb{background:rgba(31,111,235,.28);border-radius:6px}
.card{width:clamp(170px,15vw,210px);background:var(--card);border:1px solid var(--line);
  border-radius:10px;padding:12px 12px 16px;box-shadow:0 8px 22px rgba(27,43,69,.07);
  transition:transform .35s,border-color .35s,box-shadow .35s}
.card:hover{transform:translateY(-6px);border-color:rgba(31,111,235,.55);
  box-shadow:0 16px 34px rgba(27,43,69,.14)}
.frame{aspect-ratio:4/5;overflow:hidden;border-radius:6px;position:relative;
  border:1px solid rgba(31,111,235,.2);cursor:zoom-in;
  background:linear-gradient(145deg,#e7f2ff,#f4fbff)}
.frame::after{content:"";position:absolute;inset:6px;border-radius:3px;
  border:1px solid rgba(232,166,44,.4);pointer-events:none}
.frame img{width:100%;height:100%;object-fit:cover;display:block;transition:transform .4s}
.card:hover .frame img{transform:scale(1.04)}
.card .no{font-size:10px;letter-spacing:.18em;color:var(--blue);margin:13px 0 6px;font-weight:600}
.card .name{font-size:16px;letter-spacing:.06em;line-height:1.5;word-break:break-all;font-weight:600}
.card .award{font-size:11px;color:var(--muted);letter-spacing:.12em;margin-top:6px}
.empty{border:1px dashed rgba(31,111,235,.35);border-radius:10px;padding:60px 30px;
  text-align:center;color:var(--muted);letter-spacing:.1em;font-size:14px;line-height:2;
  width:100%}
.empty code{color:var(--blue);font-family:var(--font)}

/* 照片大图 */
.lightbox{position:fixed;inset:0;z-index:900;display:grid;place-items:center;
  padding:5vh 5vw;background:rgba(16,28,48,.88);backdrop-filter:blur(6px);cursor:zoom-out}
.lightbox img{max-width:90vw;max-height:86vh;object-fit:contain;border-radius:10px;
  box-shadow:0 24px 70px rgba(0,0,0,.45);background:#fff}
.lightbox .lb-cap{position:absolute;bottom:3vh;left:0;right:0;text-align:center;
  color:#fff;font-size:13px;letter-spacing:.1em;text-shadow:0 2px 8px rgba(0,0,0,.6)}
.lightbox .lb-close{position:absolute;top:20px;right:26px;width:40px;height:40px;
  border-radius:50%;border:1px solid rgba(255,255,255,.5);background:rgba(255,255,255,.12);
  color:#fff;font-size:22px;line-height:1;cursor:pointer}

/* ---------- 第三栏：学会领导（左照片 / 右名字与简介，一栏一栏） ---------- */
.board-lead{text-align:center;font-size:14px;letter-spacing:.08em;color:#4a5d78;
  line-height:2;margin:18px auto 0;max-width:760px}
.leaders{display:flex;flex-direction:column;gap:18px;margin-top:28px;
  max-height:100%;overflow-y:auto;padding:2px 4px 20px}
.leaders::-webkit-scrollbar{width:6px}
.leaders::-webkit-scrollbar-thumb{background:rgba(232,166,44,.4);border-radius:6px}
.leader-row{display:flex;align-items:stretch;gap:clamp(18px,2.6vw,34px);
  background:var(--card);border:1px solid var(--line);border-radius:14px;
  padding:14px;box-shadow:0 8px 24px rgba(27,43,69,.07)}
.leader-photo{width:clamp(150px,22vw,230px);flex-shrink:0;aspect-ratio:4/3;
  overflow:hidden;border-radius:10px;position:relative;border:1px solid rgba(31,111,235,.2);
  background:linear-gradient(145deg,#e7f2ff,#fff4dd)}
.leader-photo::after{content:"";position:absolute;inset:6px;border-radius:6px;
  border:1px solid rgba(232,166,44,.4);pointer-events:none}
.leader-photo img{width:100%;height:100%;object-fit:cover;display:block}
.empty-frame{display:grid;place-items:center}
.empty-frame span{font-size:42px;font-weight:700;color:rgba(31,111,235,.35)}
.leader-info{flex:1;min-width:0;display:flex;flex-direction:column;
  justify-content:center;text-align:left;padding:6px 8px 6px 0}
.leader-info .no{font-size:10px;letter-spacing:.18em;color:var(--gold);font-weight:600}
.leader-name{font-size:clamp(20px,2.2vw,28px);font-weight:700;letter-spacing:.1em;
  margin:8px 0;color:var(--ink)}
.role{align-self:flex-start;font-size:12px;letter-spacing:.08em;color:#fff;
  padding:6px 14px;border-radius:20px;background:linear-gradient(90deg,var(--blue),var(--cyan))}
.role-en{font-size:10px;letter-spacing:.1em;color:var(--muted);margin-top:8px}
.leader-bio{font-size:13px;line-height:1.9;color:#4a5d78;letter-spacing:.03em;
  margin:12px 0 0;text-align:justify}

/* ---------- 第四栏：我们的期刊 ---------- */
.journal-title{text-align:center;font-size:clamp(22px,2.6vw,34px);font-weight:700;
  letter-spacing:.06em;color:var(--blue);margin:18px 0 4px}
.journal-abbr{text-align:center;font-size:12px;letter-spacing:.3em;color:var(--gold);
  font-weight:600;margin-bottom:16px}
.s4 .lead{max-width:820px;font-size:clamp(13px,1.15vw,16px);line-height:1.9}
.journal-meta{margin-top:20px;padding:12px 0}
.download-wrap{text-align:center;margin-top:24px}
.download-btn{display:inline-flex;align-items:center;justify-content:center;gap:12px;
  padding:14px 32px;border:0;border-radius:32px;font-family:var(--font);
  color:#fff;font-size:15px;font-weight:600;letter-spacing:.12em;cursor:pointer;
  background:linear-gradient(100deg,var(--blue),var(--cyan));
  box-shadow:0 10px 24px rgba(31,111,235,.28);
  transition:transform .25s,box-shadow .25s,filter .25s}
.download-btn:hover{transform:translateY(-3px);filter:brightness(1.06);
  box-shadow:0 16px 32px rgba(31,111,235,.36)}
.download-btn:disabled{opacity:.55;cursor:not-allowed;box-shadow:none;filter:none}
.view-btn{margin-left:12px;vertical-align:middle}
.dl-icon{display:grid;place-items:center;width:24px;height:24px;border-radius:50%;
  background:rgba(255,255,255,.22);font-size:14px;flex-shrink:0}
.dl-note{font-size:11px;letter-spacing:.1em;color:var(--muted);margin-top:10px;
  word-break:break-all}

/* ---------- 第五栏：Donate ---------- */
.donate-intro{text-align:center;max-width:680px;margin:0 auto;
  font-size:clamp(13px,1.2vw,16px);line-height:2;color:#4a5d78;letter-spacing:.05em}
.donate-frame{margin:26px auto 0;width:min(380px,74vw);background:#fff;
  border:1px solid var(--line);border-radius:16px;padding:12px;
  box-shadow:0 16px 40px rgba(27,43,69,.12)}
.donate-frame img{display:block;width:100%;height:auto;border-radius:10px}
.donate-meta{display:flex;flex-wrap:wrap;justify-content:center;gap:10px 26px;
  margin-top:22px;font-size:12px;letter-spacing:.1em;color:var(--muted)}
.donate-meta b{color:var(--blue);font-weight:600}

/* ---------- 横屏短高 ---------- */
@media (orientation:landscape) and (max-height:760px){
  .s1{--g:.42}
  .section{padding-top:84px;padding-bottom:26px}
  .eyebrow{margin-bottom:10px}
  h1{font-size:clamp(26px,3.6vw,44px);margin-bottom:8px}
  .sub-en{margin-bottom:14px}
  .rule{margin-bottom:16px}
  .lead{font-size:14px;line-height:1.8}
  .meta{margin-top:16px;padding:8px 0}
  .meta div{padding:4px 18px}
  .sec-head h2{font-size:clamp(22px,2.8vw,34px)}
  .archive-tools{margin-bottom:12px}
  .gallery{gap:14px;padding-bottom:12px}
  .board-lead{margin-top:10px;line-height:1.7}
  .leaders{margin-top:14px;gap:12px}
  .leader-row{padding:10px}
  .leader-photo{width:clamp(120px,17vw,170px)}
  .leader-bio{font-size:12px;line-height:1.65;margin-top:8px}
  .journal-title{margin-top:10px}
  .journal-abbr{margin-bottom:10px}
  .s4 .lead{line-height:1.7}
  .journal-meta{margin-top:12px}
  .download-wrap{margin-top:16px}
  .download-btn{padding:11px 26px;font-size:14px}
  .donate-frame{width:min(250px,40vw);margin-top:14px}
  .donate-intro{font-size:12px;line-height:1.7}
}

/* ---------- 窄横屏：顶栏收紧，保证右侧账户按钮始终留在视口内 ---------- */
@media (orientation:landscape) and (min-width:821px) and (max-width:1100px){
  .topbar{gap:8px;padding:0 14px}
  .brand-en{display:none}
  .brand-cn{font-size:12px;letter-spacing:.6px}
  .seal{width:30px;height:30px;font-size:10px}
  .nav{gap:8px}
  .nav a{font-size:11px;letter-spacing:.2px}
  .user-box{gap:6px}
  .user-chip{font-size:10px;padding:5px 8px;max-width:88px}
  .logout-btn{font-size:10px;padding:5px 8px}
  #viewAccountsBtn{font-size:10px;padding:5px 9px;
    max-width:124px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
}

/* ---------- 竖屏 / 窄屏 ---------- */
@media (orientation:portrait), (max-width:820px){
  .s1{--g:.68}
  html{scroll-snap-type:y proximity}
  .section{height:auto;min-height:100vh;min-height:100dvh;overflow:visible;
    scroll-snap-stop:normal;padding:96px 20px 44px}
  .topbar{height:auto;flex-wrap:wrap;gap:6px 10px;padding:10px 14px}
  .seal{width:30px;height:30px;font-size:10px}
  .brand-cn{font-size:12px;letter-spacing:.6px}
  .brand-en{font-size:7px;letter-spacing:.6px}
  .nav{order:3;width:100%;flex:none;justify-content:space-between;gap:4px;overflow-x:auto}
  .nav a{font-size:11px;letter-spacing:.2px;padding:6px 2px}
  .user-box{order:2;margin-left:auto;gap:6px;flex-wrap:wrap;justify-content:flex-end}
  .user-chip{font-size:10px;padding:5px 9px;max-width:110px}
  .logout-btn{font-size:10px;padding:5px 9px}
  #viewAccountsBtn{font-size:10px;padding:5px 9px;max-width:150px;
    overflow:hidden;text-overflow:ellipsis}
  .acct-card{padding:18px 16px 16px}
  .acct-head h3{font-size:16px}
  .acct-tr{grid-template-columns:.9fr 1.35fr .85fr;gap:6px;font-size:12px}
  .acct-th{font-size:10px;letter-spacing:.06em}
  .eyebrow{margin-bottom:12px;font-size:10px;letter-spacing:.3em}
  h1{font-size:clamp(24px,7vw,40px);letter-spacing:.05em;margin-bottom:10px}
  .sub-en{font-size:12px;margin-bottom:16px;line-height:1.6}
  .rule{margin-bottom:20px}
  .lead{font-size:14px;line-height:1.9;text-align:left}
  .meta{margin-top:22px;padding:8px 0}
  .meta div{padding:8px 10px;border-right:0;flex:1 1 44%}
  .meta strong{font-size:12px}
  .sec-head h2{font-size:clamp(22px,6vw,32px);letter-spacing:.08em}
  .sec-head em{font-size:11px}
  .archive-tools{margin-bottom:14px;gap:8px}
  .sync-note{font-size:10px;line-height:1.6}
  .gallery{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));
    justify-items:center;gap:12px;overflow:visible;padding:2px 2px 10px;flex:none}
  .card{width:100%;padding:9px 9px 12px}
  .card .no{font-size:9px;margin:10px 0 4px}
  .card .name{font-size:14px}
  .card .award{font-size:10px}
  .board-lead{font-size:13px;line-height:1.8;margin-top:14px}
  .leaders{margin-top:20px;gap:14px;overflow:visible;max-height:none}
  .leader-row{gap:12px;padding:10px}
  .leader-photo{width:34%;aspect-ratio:1/1}
  .leader-info{padding:2px 0}
  .leader-name{font-size:18px;margin:5px 0}
  .role{font-size:10px;padding:5px 10px}
  .role-en{font-size:9px;margin-top:6px}
  .leader-bio{font-size:11px;line-height:1.6;margin-top:8px}
  .journal-title{font-size:clamp(20px,6vw,30px);margin-top:12px}
  .journal-abbr{font-size:10px;margin-bottom:10px}
  .s4 .lead{font-size:13px;line-height:1.7;text-align:left}
  .journal-meta{margin-top:10px;padding:6px 0}
  .journal-meta div{padding:4px 8px}
  .download-wrap{margin-top:12px}
  .download-btn,.view-btn{width:100%;padding:13px 12px;font-size:14px;white-space:nowrap}
  .view-btn{margin:8px 0 0}
  .donate-intro{font-size:13px;line-height:1.85;text-align:left}
  .donate-frame{width:min(320px,80vw)}
}
@media (max-width:380px){
  .gallery{grid-template-columns:1fr}
  .nav a{font-size:10px}
  .leader-photo{width:30%;aspect-ratio:1/1}
  .leader-info{padding:0}
  .leader-name{font-size:16px}
  .leader-bio{font-size:10px;line-height:1.55}
}
</style>
</head>
<body class="locked">

<!-- ============ 登录门禁 ============ -->
<div class="login-gate" id="loginGate">
  <div class="login-card">
    <div class="login-seal">NW</div>
    <div class="en">Royal Swedish Academy · Nanwu Chapter</div>
    <h1>院士身份验证</h1>
    <div class="hint">本院官网仅对在册人员开放<br>请输入院务处下发的账户名与密码</div>
    <form id="loginForm" autocomplete="off">
      <div class="field">
        <label for="loginUser">账户名 / ACCOUNT</label>
        <input id="loginUser" type="text" placeholder="请输入在册账户名" required>
      </div>
      <div class="field">
        <label for="loginPass">密码 / PASSWORD</label>
        <input id="loginPass" type="password" placeholder="请输入密码" required>
      </div>
      <button class="login-btn" type="submit">进入本院</button>
    </form>
    <div class="login-err" id="loginErr"></div>
    <div class="login-foot">账户名由院务处核定 · 密码由院务处统一发放<br>登录状态仅保留在当前标签页</div>
  </div>
</div>

<!-- ============ 主站 ============ -->
<div id="app" hidden>
<header class="topbar">
  <div class="brand">
    <div class="seal">NW</div>
    <div class="brand-text">
      <div class="brand-cn">瑞典皇家科学院 · 南武分会</div>
      <div class="brand-en">Royal Swedish Academy of Sciences · Nanwu Chapter</div>
    </div>
  </div>
  <nav class="nav">
    <a href="#intro" class="active">学会简介</a>
    <a href="#laureates">历届获奖得主</a>
    <a href="#leadership">学会领导简介</a>
    <a href="#journal">我们的期刊</a>
    <a href="#donate">Donate</a>
  </nav>
  <div class="user-box">
    <span class="user-chip" id="userChip">院士</span>
    <button class="user-chip" id="viewAccountsBtn" type="button" hidden>查看在案账户数及密码</button>
    <button class="logout-btn" id="logoutBtn" type="button">退出登录</button>
  </div>
</header>

<!-- 管理员：在案账户弹窗 -->
<div class="acct-modal" id="acctModal" hidden>
  <div class="acct-card">
    <div class="acct-head">
      <h3>在案账户</h3>
      <button class="acct-x" id="acctClose" type="button" aria-label="关闭">×</button>
    </div>
    <div class="acct-body" id="acctBody"></div>
    <button class="acct-ok" id="acctOk" type="button">知道了</button>
  </div>
</div>

<!-- 01 学会简介 -->
<section class="section s1" id="intro" data-num="01">
  <div class="intro-inner">
  <div class="eyebrow">Official Website · Nanwu Chapter</div>
  <h1>瑞典皇家科学院（南武分会）</h1>
  <div class="sub-en">Kungliga Vetenskapsakademien, Nanwu Avdelning · 本院唯一官方发布渠道</div>
  <div class="rule"></div>
  <p class="lead">瑞典皇家科学院（南武分会）系本宿舍依循学术自治之传统设立的非正式学术机构，承袭求真、求异、求趣之精神，致力于发掘日常生活中为主流学界所长期忽略的非常规研究。本会以宿舍为常设院址，以月度例会为最高评议形式，每月遴选一项兼具猎奇性、独创性与不可复现性的「伟大」成果，经全体在舍院士合议后，颁授本会「诺贝尔奖」，以资表彰。</p>
  <p class="lead">凡住舍成员，不分专业、年级与床铺方位，均得提名并参评；评审不设门槛、不查重、不要求可重复性，唯重其是否足以令同舍诸君拍案。本会之决议、名录与刊物悉以本网站为唯一官方发布渠道，章程解释权归当日在场且尚未就寝者所有。</p>
  <div class="meta">
    <div><span>Publication Cycle</span><strong>每月度一次</strong></div>
    <div><span>Seat</span><strong>南武宿舍</strong></div>
    <div><span>Prize</span><strong>「诺贝尔奖」（本会颁授）</strong></div>
    <div><span>Authority</span><strong>全体在舍院士</strong></div>
  </div>
  </div>
</section>

<!-- 02 历届获奖得主 -->
<section class="section s2" id="laureates" data-num="02">
  <div class="eyebrow">Roll of Honour</div>
  <div class="sec-head">
    <h2>历届获奖得主</h2>
    <em>Laureates of the Nanwu Prize</em>
  </div>
  <div class="archive-tools">
    <button type="button" class="sync-btn admin-only" id="refreshBtn" hidden>⟳ 刷新线上档案</button>
    <button type="button" class="sync-btn admin-btn admin-only" id="genBtn" hidden>＋ 自动生成图片清单</button>
    <input type="file" id="manifestPicker" webkitdirectory directory multiple accept="image/*" hidden>
    <span class="sync-note" id="archiveNote">点击照片可看大图 · 档案自动同步</span>
  </div>
  <div class="gallery" id="gallery">
__PHOTO_CARDS__
  </div>
</section>

<!-- 03 学会领导简介 -->
<section class="section s3" id="leadership" data-num="03">
  <div class="eyebrow">The Board</div>
  <div class="sec-head">
    <h2>学会领导简介</h2>
    <em>The Board of the Chapter</em>
  </div>
  <p class="board-lead">本院院务由下列院士主持。凡月度评选、奖项颁授、档案归档及涉外交涉诸事宜，悉归其统筹；遇重大争议，以当日尚未就寝者之合议为准。</p>
  <div class="leaders" id="leaders">
__LEADER_ROWS__
  </div>
</section>

<!-- 04 我们的期刊 -->
<section class="section s4" id="journal" data-num="04">
  <div class="eyebrow">Periodicals · Official Journal</div>
  <div class="sec-head">
    <h2>我们的期刊</h2>
    <em>本院唯一指定连续出版物</em>
  </div>
  <div class="journal-title">《Rubbish and Junk》</div>
  <div class="journal-abbr">R&amp;J</div>
  <p class="lead">《Rubbish and Junk》（简称 R&amp;J）系瑞典皇家科学院（南武分会）主办之官方连续出版物，与月度「诺贝尔奖」评选同步发行。本刊完整收录每一期得主之获奖论文、获奖感言，以及每一次颁奖例会之主持稿；凡经全体在舍院士合议通过之成果与发言，一律原文照录，不作删节、不予同行评议、不要求可复现。本刊以存真为第一要义，兼收猎奇之思、即兴之论与深夜之语，来稿不设格式、不限篇幅、不查重，唯须出自本舍当夜在场之口。各期按月编为卷次，合订版由本院档案处统一汇编发布，供院士及后世同舍诸君查阅、引述与反驳。</p>
  <div class="meta journal-meta">
    <div><span>Journal</span><strong>Rubbish and Junk (R&amp;J)</strong></div>
    <div><span>Frequency</span><strong>随月度评选同期发行</strong></div>
    <div><span>Contents</span><strong>论文 · 感言 · 主持稿</strong></div>
    <div><span>Editorial Policy</span><strong>原文照录 · 不予评议</strong></div>
  </div>
  <div class="download-wrap">
    <button class="download-btn" id="dlBtn" type="button"__DOWNLOAD_DISABLED__>
      <span class="dl-icon">↓</span><span>下载最新合订版期刊</span>
    </button>
    <button type="button" class="download-btn view-btn" id="viewBtn"><span class="dl-icon">↗</span><span>在线查看最新期刊</span></button>
    <button type="button" class="sync-btn admin-btn admin-only" id="uploadJournalBtn" hidden>↑ 上传最新期刊</button>
    <input type="file" id="journalPicker" accept=".pdf,.zip,.doc,.docx,.txt,.epub,.rar,.7z,*" hidden>
    <div class="admin-tools admin-only" id="adminTools" hidden>
      <button type="button" class="mini-btn gold" id="exportBtn" hidden>⤓ 导出内嵌新刊的官网文件</button>
      <button type="button" class="mini-btn" id="copyBtn" hidden>⤓ 只下载同名副本</button>
    </div>
    <div class="dl-note" id="dlNote">正在确认期刊归档来源…</div>
  </div>
</section>

<!-- 05 Donate -->
<section class="section s5" id="donate" data-num="05">
  <div class="eyebrow">Support the Chapter</div>
  <div class="sec-head">
    <h2>Donate</h2>
    <em>支持本院院务 · 赞助每月一度的「伟大」成果</em>
  </div>
  <p class="donate-intro">本院不收会费、不设基金、不申请经费，唯凭诸君随喜捐助，以维持月度评选、奖品采买、档案归档及合订版印行诸事。凡所捐款项，一律用于「诺贝尔奖」相关支出，并逐笔登记于当期刊物末页；结余不结转、不投资、不分红，尽数化作下月之奖项与泡面。</p>
  <div class="donate-frame">
    <img id="donateImg" src="__DONATE_SRC__" alt="本院捐献码">
  </div>
  <div class="donate-meta">
    <span><b>用途</b> 奖品 · 印行 · 档案</span>
    <span><b>公示</b> 逐期刊载于 R&amp;J</span>
    <span><b>解释权</b> 当日在场且尚未就寝者</span>
  </div>
</section>
</div>

<!-- 照片大图 -->
<div class="lightbox" id="lightbox" hidden>
  <button class="lb-close" id="lbClose" type="button" aria-label="关闭">×</button>
  <img id="lbImg" src="" alt="得主照片大图">
  <div class="lb-cap" id="lbCap"></div>
</div>

<script>
/* ================= 登录与权限 =================
   名录来源：优先读取线上名录文件（按目录部署时改之即生效），
   否则用页面内嵌快照（单文件发布也能登录）。
   三种角色：admin 全站 + 管理入口；member 全站浏览；guest 仅得主栏。 */
const NORMAL_PW = "__NORMAL_PW__";
const ADMIN_NAME = "__ADMIN_NAME__";
const ADMIN_PW = "__ADMIN_PW__";
const GUEST_NAME = "__GUEST_NAME__";
const GUEST_PW = "__GUEST_PW__";
const ROSTER_SRC = 'acc' + 'ount' + '.' + 'txt';
const EMBEDDED_ROSTER = __ACCOUNT_JSON__;
let ACCOUNTS = EMBEDDED_ROSTER.slice();
let ROSTER_FROM = 'embedded';   // 'online' = 读到线上名录；'embedded' = 用页面内嵌快照
let ROSTER_ERROR = '';
let rosterPromise = null;

const gate = document.getElementById('loginGate');
const app = document.getElementById('app');
const errBox = document.getElementById('loginErr');

/* 每次登录都实时拉取一次在册名录：
   - 改完名录文件后，页面不刷新也能立刻登新账号
   - 时间戳 + no-store 绕过浏览器 / CDN 缓存
   - SPA 回退成 HTML、404、本地 file:// 一律明确标注，不再静默用旧快照 */
function parseRoster(text) {
  return text.replace(/^\uFEFF/, '')
    .split(/\r?\n/)
    .map(s => s.replace(/\u3000/g, ' ').trim())
    .filter(s => s && !s.startsWith('#'));
}

async function fetchRoster() {
  if (rosterPromise) return rosterPromise;   // 并发调用共享同一次请求并一起等待结果
  rosterPromise = (async () => {
  const stamp = Date.now() + '_' + Math.random().toString(36).slice(2, 8);
  let ok = false;
  for (const u of [ROSTER_SRC, './' + ROSTER_SRC]) {
    try {
      const r = await fetch(u + '?t=' + stamp, {
        cache: 'no-store',
        headers: {'Cache-Control': 'no-cache', 'Pragma': 'no-cache'}
      });
      if (!r.ok) continue;
      const ct = (r.headers.get('content-type') || '').toLowerCase();
      const t = await r.text();
      // 托管把未知路径回退成首页 HTML 时，不能把 HTML 当名录
      if (ct.includes('text/html') || /^\s*<!doctype|<html[\s>]/i.test(t)) continue;
      const list = parseRoster(t);
      ACCOUNTS = list;
      ROSTER_FROM = 'online';
      ROSTER_ERROR = '';
      ok = true;
      break;
    } catch (e) { /* 继续尝试下一个路径 */ }
  }
  if (!ok) {
    ACCOUNTS = EMBEDDED_ROSTER.slice();
    ROSTER_FROM = 'embedded';
    ROSTER_ERROR = location.protocol === 'file:'
      ? '浏览器禁止本地页面读取名录'
      : '线上名录未随站点发布，或被服务器改写为非文本内容';
  }
  try {
    console.info('[南武分会] 名录来源：' + (ok ? '线上实时' : '页面内嵌') +
                 (ok ? '' : '（' + ROSTER_ERROR + '）'));
  } catch (e) {}
  return ok;
  })();
  try { return await rosterPromise; } finally { rosterPromise = null; }
}
fetchRoster();

let currentUser = '';

function applyRole(role) {
  const isAdmin = role === 'admin';
  const isGuest = role === 'guest';
  document.body.classList.toggle('is-admin', isAdmin);
  document.body.classList.toggle('role-guest', isGuest);
  document.querySelectorAll('.admin-only').forEach(el => { el.hidden = !isAdmin; });
  /* 弹窗入口是只读查看，不放开任何上传/刷新权限：
     账户名 admin 用任一密码登录都能看到；其余账户一律看不到。 */
  const showAcct = isAdmin || !!(currentUser &&
    currentUser.toLowerCase() === ADMIN_NAME.toLowerCase());
  document.body.classList.toggle('show-acct', showAcct);
  const acctBtn = document.getElementById('viewAccountsBtn');
  if (acctBtn) acctBtn.hidden = !showAcct;
  document.querySelectorAll('.section').forEach(s => {
    s.hidden = isGuest && s.id !== 'laureates';
  });
  document.querySelectorAll('.nav a').forEach(a => {
    a.hidden = isGuest && a.getAttribute('href') !== '#laureates';
  });
  const chip = document.getElementById('userChip');
  chip.classList.toggle('admin', isAdmin);
  chip.classList.toggle('guest', isGuest);
}

function enterSite(user, role) {
  currentUser = user;
  sessionStorage.setItem('nw_session', JSON.stringify({user, role}));
  gate.hidden = true;
  app.hidden = false;
  document.body.classList.remove('locked');
  const prefix = role === 'admin' ? '管理员 · '
               : role === 'guest' ? '访客 · ' : '院士 · ';
  const chip = document.getElementById('userChip');
  chip.textContent = prefix + user;
  chip.title = '在册名录：' + (ROSTER_FROM === 'online' ? '线上实时' : '页面内嵌');
  applyRole(role);
  refreshArchive(true);
  updateJournalNote();
  if (location.protocol.startsWith('http')) loadDonateOnline();
  if (role === 'guest') {
    requestAnimationFrame(() => document.getElementById('laureates')
      .scrollIntoView({behavior:'instant'}));
  }
}

document.getElementById('loginForm').addEventListener('submit', async e => {
  e.preventDefault();
  const u = document.getElementById('loginUser').value.trim();
  const p = document.getElementById('loginPass').value;
  const btn = e.target.querySelector('.login-btn');
  errBox.textContent = '正在核验在册名录…';
  btn.disabled = true;
  await fetchRoster();                 // 关键：每次登录都重新读一次，改完名录无需刷新
  btn.disabled = false;
  errBox.textContent = '';
  if (!ACCOUNTS.some(n => n === u)) {
    errBox.textContent = ROSTER_FROM === 'online'
      ? '账户名不在在册名录中 · 请核对名录内容，或重新上传后再试'
      : '当前未能读取线上在册名录，使用的是页面内嵌名录。原因：' + ROSTER_ERROR +
        '；新增账号需把名录文件随站点一起发布，或重新生成页面。';
    return;
  }
  let role = null;
  if (u === GUEST_NAME) {
    if (p === GUEST_PW) role = 'guest';
  } else if (u === ADMIN_NAME && p === ADMIN_PW) role = 'admin';
  else if (p === NORMAL_PW) role = 'member';
  if (!role) {
    errBox.textContent = '密码不正确，请向院务处核对';
    return;
  }
  enterSite(u, role);
});

/* 页面构建标记：每次生成器重建都会变，用于分辨「打开的是不是缓存里的旧页面」 */
const BUILD_TAG = "__BUILD_TAG__";

/* ================= 管理员：查看在案账户数及密码 ================= */
const acctModal = document.getElementById('acctModal');
const acctBody = document.getElementById('acctBody');

function closeAcct() { acctModal.hidden = true; }

/* 每行返回 [密码, 权限]，admin 有两种口令对应两种权限，逐行并列 */
function accountEntries(u) {
  if (u === GUEST_NAME) return [[GUEST_PW, '访客', 'r-guest']];
  if (u === ADMIN_NAME) return [
    [ADMIN_PW, '管理员', 'r-admin'],
    [NORMAL_PW, '普通院士', '']
  ];
  return [[NORMAL_PW, '普通院士', '']];
}

document.getElementById('viewAccountsBtn').addEventListener('click', async () => {
  await fetchRoster();
  const rows = ACCOUNTS.map(n => {
    const ent = accountEntries(n);
    const pws = ent.map(x => '<b>' + esc(x[0]) + '</b>').join('<br>');
    const roles = ent.map(x =>
      '<span class="' + x[2] + '">' + esc(x[1]) + '</span>').join('<br>');
    return '<div class="acct-tr"><span class="acct-name">' + esc(n) +
           '</span><span class="acct-pw">' + pws +
           '</span><span class="acct-role">' + roles + '</span></div>';
  }).join('');
  const session = (() => {
    try { return JSON.parse(sessionStorage.getItem('nw_session') || 'null'); }
    catch (e) { return null; }
  })();
  const sessionRole = session ? ({admin:'管理员', guest:'访客'}[session.role] || '普通院士') : '';
  acctBody.innerHTML =
    '<div class="acct-summary">在案账户数：' + ACCOUNTS.length + '</div>' +
    '<div class="acct-source">名录来源：' +
      (ROSTER_FROM === 'online' ? '线上实时' : '页面内嵌') +
      ' · 当前登录：' + esc(currentUser || '—') +
      (sessionRole ? '（' + sessionRole + '）' : '') +
      ' · 下列口令由院务处统一设定</div>' +
    '<div class="acct-table">' +
      '<div class="acct-tr acct-th"><span>账户名</span><span>密码</span><span>权限</span></div>' +
      rows + '</div>' +
    '<div class="acct-legend">访客仅可浏览「历届获奖得主」栏目；' +
      'admin 使用不同密码登录时分别取得管理员或普通院士权限。</div>' +
    '<div class="acct-build">页面构建标记：NW-' + esc(BUILD_TAG) +
      ' · 换到新文件夹后若此串不变，说明打开的仍是缓存里的旧页面</div>';
  acctModal.hidden = false;
});
document.getElementById('acctClose').addEventListener('click', closeAcct);
document.getElementById('acctOk').addEventListener('click', closeAcct);
acctModal.addEventListener('click', e => { if (e.target === acctModal) closeAcct(); });
document.addEventListener('keydown', e => {
  if (e.key === 'Escape' && !acctModal.hidden) closeAcct();
});

document.getElementById('logoutBtn').addEventListener('click', () => {
  closeAcct();
  currentUser = '';
  sessionStorage.removeItem('nw_session');
  document.body.classList.add('locked');
  app.hidden = true;
  gate.hidden = false;
  applyRole(null);
  document.getElementById('loginPass').value = '';
  errBox.textContent = '';
  window.scrollTo({top:0, behavior:'instant'});
});

/* 已有会话则直接放行（先等名录读完，保证徽标来源准确） */
(async () => {
  await fetchRoster();
  try {
    const s = JSON.parse(sessionStorage.getItem('nw_session') || 'null');
    if (s && s.user) enterSite(s.user, s.role || (s.admin ? 'admin' : 'member'));
  } catch (e) {}
})();

/* ================= 顶栏导航 ================= */
const links = [...document.querySelectorAll('.nav a')];
links.forEach(a => a.addEventListener('click', e => {
  e.preventDefault();
  document.querySelector(a.getAttribute('href')).scrollIntoView({behavior:'smooth'});
}));
const observer = new IntersectionObserver(entries => {
  entries.forEach(en => {
    if (en.isIntersecting) {
      links.forEach(l => l.classList.toggle('active', l.getAttribute('href') === '#' + en.target.id));
    }
  });
}, {threshold: .55});
document.querySelectorAll('.section').forEach(s => observer.observe(s));

/* ================= 照片大图 ================= */
const lb = document.getElementById('lightbox');
function openLightbox(img) {
  document.getElementById('lbImg').src = img.getAttribute('src');
  document.getElementById('lbCap').textContent =
    img.getAttribute('alt') || '本院档案照片';
  lb.hidden = false;
  document.body.classList.add('locked');
}
function closeLightbox() {
  lb.hidden = true;
  document.body.classList.remove('locked');
}
document.getElementById('gallery').addEventListener('click', e => {
  const img = e.target.closest('.frame img');
  if (img) openLightbox(img);
});
document.getElementById('lbClose').addEventListener('click', closeLightbox);
lb.addEventListener('click', e => { if (e.target === lb || e.target.id === 'lbImg') closeLightbox(); });
document.addEventListener('keydown', e => { if (e.key === 'Escape' && !lb.hidden) closeLightbox(); });

/* ================= Donate 图片线上实时版 ================= */
async function loadDonateOnline() {
  try {
    const r = await fetch('donate.jpg?t=' + Date.now(), {cache:'no-store'});
    const ct = (r.headers.get('content-type') || '').toLowerCase();
    if (!r.ok || !ct.startsWith('image/')) return;
    const b = await r.blob();
    document.getElementById('donateImg').src = URL.createObjectURL(b);
  } catch (e) {}
}

/* ================= 合订版期刊：来源探测 =================
   和账号名录同理：静态页面只能读「和 index.html 一起发布的那份」，
   读不到就回退到生成页面时烤进去的内嵌副本。
   以前是静默回退，页面还照样写「当前归档」，看不出下的是哪份；
   现在每次点击都重读一次（带随机时间戳绕 CDN），并明确标出来源。 */
const DL_SAVE = __DOWNLOAD_SAVE__;
const DL_HREF = "__DOWNLOAD_HREF__";
const DL_DATA = "__DOWNLOAD_DATA__";
const DL_MIME = "__DOWNLOAD_MIME__";
const DL_LABEL = "__DOWNLOAD_NAME__";
const DL_META = null;
/* 导出的自包含版会改成 true：锁死用页面内嵌的期刊，
   不再尝试任何外部路径，彻底绕开托管把资源改名成随机 ID 的情况。 */
const JOURNAL_LOCKED = false;
let adminJournalUrl = null, adminJournalSave = null, adminJournalName = '';
let adminJournalBytes = null, journalDirectUrl = null;
const dlNote = document.getElementById('dlNote');

function embeddedJournalBlob() {
  if (!DL_DATA) return null;
  const bin = atob(DL_DATA);
  const arr = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) arr[i] = bin.charCodeAt(i);
  return new Blob([arr], {type: DL_MIME});
}

/* 可选：站点里放一个 journal.json（内容 {"url":"WorkBuddy 给的真实直链"}），
   页面会自动读它。用于托管把文件改名成随机 ID、但确实给了可访问直链的情况。 */
async function loadJournalConfig() {
  if (JOURNAL_LOCKED) return;
  try {
    const r = await fetch('journal.json?t=' + Date.now(), {cache:'no-store'});
    if (!r.ok) return;
    const ct = (r.headers.get('content-type') || '').toLowerCase();
    const t = await r.text();
    if (ct.includes('text/html') || /^\s*<!doctype|<html[\s>]/i.test(t)) return;
    const j = JSON.parse(t);
    if (j && typeof j.url === 'string' && /^https?:\/\//i.test(j.url))
      journalDirectUrl = j.url;
  } catch (e) {}
}

async function resolveJournal() {
  // 1) 管理员本次会话上传的新刊
  if (adminJournalUrl) {
    try {
      const r = await fetch(adminJournalUrl);
      if (r.ok) return {blob: await r.blob(), source:'admin',
                        save: adminJournalSave || DL_SAVE, name: adminJournalName};
    } catch (e) {}
  }
  const eb = embeddedJournalBlob();
  const meta = DL_META || {};
  // 2) 自包含锁定版：只用页面内嵌的那份，不碰任何外部路径
  if (JOURNAL_LOCKED) {
    return eb
      ? {blob:eb, source:'locked', save:DL_SAVE,
         name:meta.name || DL_LABEL, meta:meta}
      : {blob:null, source:'none', reason:'页面内未内嵌期刊'};
  }
  await loadJournalConfig();
  let onlineErr = '';
  // 3) 管理员配置的真实直链（带随机 ID 也没关系，直接用它）
  if (journalDirectUrl) {
    try {
      const r = await fetch(journalDirectUrl, {cache:'no-store'});
      if (r.ok) {
        const b = await r.blob();
        const head = await b.slice(0, 256).text().catch(() => '');
        if (!/^\s*<!doctype|<html[\s>]/i.test(head) && b.size > 0)
          return {blob:b, source:'direct', url:journalDirectUrl,
                  save:DL_SAVE, name:DL_LABEL};
      }
      onlineErr = '设置的直链取不到文件（跨域或已失效）';
    } catch (e) {
      // 跨域直链仍可用于「在线查看」，下载回退到其它来源
      onlineErr = '直链不允许被页面读取（跨域），但可直接在新标签页打开';
    }
  }
  // 4) 线上同名相对路径（按目录部署且托管保留文件名时可用）
  if (DL_HREF) {
    try {
      const stamp = Date.now() + '_' + Math.random().toString(36).slice(2, 8);
      const r = await fetch(DL_HREF + '?t=' + stamp, {
        cache:'no-store',
        headers:{'Cache-Control':'no-cache', 'Pragma':'no-cache'}
      });
      if (r.ok) {
        const ct = (r.headers.get('content-type') || '').toLowerCase();
        const b = await r.blob();
        const head = await b.slice(0, 256).text().catch(() => '');
        if (!ct.includes('text/html') && !/^\s*<!doctype|<html[\s>]/i.test(head)
            && b.size > 0) {
          return {blob:b, source:'online', save:DL_SAVE, name:DL_LABEL,
                  url:new URL(DL_HREF + '?t=' + stamp, location.href).href,
                  ct:ct, directPending:!!journalDirectUrl};
        }
        onlineErr = '服务器把该路径回退成了网页，不是期刊文件';
      } else {
        onlineErr = '线上期刊文件不存在';
      }
    } catch (e) {
      onlineErr = location.protocol === 'file:'
        ? '浏览器禁止本地页面读取文件'
        : '无法读取线上期刊文件';
    }
  } else {
    onlineErr = onlineErr || '生成页面时未归档期刊文件';
  }
  // 5) 生成页面时烤进去的内嵌副本
  if (eb) return {blob:eb, source:'embedded', save:DL_SAVE,
                  name:DL_LABEL, reason:onlineErr, meta:meta};
  return {blob:null, source:'none', reason:onlineErr};
}

function journalNote(res) {
  const m = res.meta || {};
  if (res.source === 'admin')
    return '当前为本次会话上传的「' + res.name + '」；' +
           '要让全站访客看到，请点「导出内嵌新刊的官网文件」并用 WorkBuddy 覆盖发布';
  if (res.source === 'locked')
    return '当前归档：' + res.name + ' · 已内嵌在官网页面里' +
           (m.at ? '（打包于 ' + m.at + '）' : '') + ' · 不依赖任何外部文件路径';
  if (res.source === 'direct')
    return '当前归档：' + res.name + ' · 用的是你设置的真实直链 · 无需按文件名找文件';
  if (res.source === 'online')
    return '当前归档：' + res.name + ' · 已读取线上实时文件 · 若不是你本地最新的期刊，' +
           '请把新文件覆盖到线上同名文件' +
           (res.directPending ? '；已设置的直链因跨域不能用于下载，但在线查看会直接打开它' : '');
  if (res.source === 'embedded')
    return '当前归档：' + res.name + ' · 用的是页面内嵌副本' +
           (m.at ? '（打包于 ' + m.at + '）' : '（生成页面时归档）') + ' · 原因：' +
           res.reason + '；请用管理员的「导出内嵌新刊的官网文件」重新发布';
  return '期刊尚未归档 · 原因：' + (res.reason || '未知');
}

/* 进入主站就先亮明来源，不用等点了下载才知道 */
async function updateJournalNote() {
  const res = await resolveJournal();
  dlNote.textContent = journalNote(res);
  try {
    console.info('[南武分会] 期刊来源：' +
      ({admin:'管理员本次上传', locked:'页面内嵌（锁定）', direct:'设置的真实直链',
        online:'线上实时文件', embedded:'页面内嵌副本', none:'未归档'}[res.source]) +
      (res.reason ? '（' + res.reason + '）' : ''));
  } catch (e) {}
}

document.getElementById('dlBtn').addEventListener('click', async () => {
  const btn = document.getElementById('dlBtn');
  btn.disabled = true;
  const res = await resolveJournal();
  btn.disabled = false;
  dlNote.textContent = journalNote(res);
  if (!res.blob) return;
  const u = URL.createObjectURL(new Blob([res.blob], {type: DL_MIME}));
  const a = document.createElement('a');
  a.href = u; a.download = res.save;
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(u), 3000);
});

/* 在线查看最新期刊：在同步手势里先开好新标签页，再异步填入内容，
   避免浏览器拦截弹窗。能用真实直链就直接用，地址栏显示的是真网址；
   只有内容来自页面内嵌/本次上传时才用 blob: 临时地址，并明确提示。 */
document.getElementById('viewBtn').addEventListener('click', async () => {
  const win = window.open('', '_blank');
  if (!win) { dlNote.textContent = '浏览器拦截了新标签页，请允许弹出窗口后重试'; return; }
  const res = await resolveJournal();
  if (!res.blob && !journalDirectUrl) {
    win.close(); dlNote.textContent = journalNote(res); return;
  }
  // 只有管理员明确设置的真实直链才用原地址打开（地址栏显示真网址）；
  // 线上同名文件经托管转发时类型常是二进制流，直接开容易变成下载，故仍用 blob 稳定渲染。
  if (res.source === 'direct' && res.url) {
    win.location.href = res.url;
    dlNote.textContent = journalNote(res);
    return;
  }
  // 直链存在但被跨域拦住、仍能直接打开
  if (!res.blob && journalDirectUrl) {
    win.location.href = journalDirectUrl;
    dlNote.textContent = '已在新标签页打开你设置的真实直链；' +
      '若显示旧内容，请确认 WorkBuddy 上覆盖的是该直链对应的文件';
    return;
  }
  const url = URL.createObjectURL(new Blob([res.blob], {type: DL_MIME}));
  win.location.href = url;
  dlNote.textContent = journalNote(res) +
    '；新标签页地址是浏览器临时地址（blob:… 后接随机字符串），不是文件网址，无需也不能手动改成文件名';
  setTimeout(() => URL.revokeObjectURL(url), 120000);
});

/* ================= 管理员：换期刊 =================
   纯静态页面没有写服务器的权限，而 WorkBuddy 这类托管又常把
   文件夹里的资源发成带随机 ID 的地址，页面按文件名根本找不到。
   所以提供三条路：
   A【推荐】把新刊内嵌进一份新的 index.html 并下载，用 WorkBuddy 覆盖
     发布这一个 HTML —— 全站访客立刻拿到新刊，不依赖任何外部文件路径。
   B 只下载同名副本，适合托管确实保留原文件名路径的情况。
   C 设置 WorkBuddy 给的真实直链，页面生成 journal.json 供一起上传。 */
const jp = document.getElementById('journalPicker');
const exportBtn = document.getElementById('exportBtn');
const copyBtn = document.getElementById('copyBtn');

function saveBlob(blob, filename) {
  const u = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = u; a.download = filename;
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(u), 5000);
}

function bytesToB64(bytes) {
  const u8 = new Uint8Array(bytes);
  let s = '';
  for (let i = 0; i < u8.length; i += 0x8000)
    s += String.fromCharCode.apply(null, u8.subarray(i, i + 0x8000));
  return btoa(s);
}

document.getElementById('uploadJournalBtn').addEventListener('click', () => jp.click());
jp.addEventListener('change', async () => {
  const f = jp.files[0];
  if (!f) return;
  const buf = await f.arrayBuffer();
  if (adminJournalUrl) URL.revokeObjectURL(adminJournalUrl);
  adminJournalUrl = URL.createObjectURL(new Blob([buf], {type:DL_MIME}));
  adminJournalBytes = buf;
  const ext = (f.name.match(/\.[^.]+$/) || [''])[0] || '.pdf';
  adminJournalSave = '__DOWNLOAD_STEM__' + ext;
  adminJournalName = f.name;
  exportBtn.hidden = false;
  copyBtn.hidden = false;
  dlNote.textContent = '已读取「' + f.name + '」，本次会话立即生效。' +
    '要让全站访客看到，请点「⤓ 导出内嵌新刊的官网文件」，' +
    '再用 WorkBuddy 覆盖发布这个 index.html；不必再按文件名找文件。' +
    (f.size > 20 * 1024 * 1024 ? '（文件较大，内嵌后页面会变大，建议改用直链）' : '');
  jp.value = '';
});

/* A：把期刊烤进一份新的自包含 index.html */
exportBtn.addEventListener('click', async () => {
  if (!adminJournalBytes) { dlNote.textContent = '请先点「↑ 上传最新期刊」选择文件'; return; }
  exportBtn.disabled = true;
  exportBtn.textContent = '正在打包…';
  let src = null;
  try {
    const self = location.href.split('#')[0] +
      (location.href.includes('?') ? '&' : '?') + '_src=' + Date.now();
    const r = await fetch(self, {cache:'no-store'});
    if (r.ok) {
      const t = await r.text();
      if (/const DL_DATA = /.test(t)) src = t;
    }
  } catch (e) {}
  exportBtn.disabled = false;
  exportBtn.textContent = '⤓ 导出内嵌新刊的官网文件';
  if (!src) {
    dlNote.textContent = '读不到本站页面源码，导出需在 WorkBuddy 的在线链接上操作' +
      '（本地双击打开不支持）。可改用「只下载同名副本」，或本地跑一次生成器重新发布。';
    return;
  }
  const meta = {
    name: adminJournalName,
    size: adminJournalBytes.byteLength,
    at: new Date().toISOString().slice(0, 10)
  };
  const label = adminJournalSave;
  let out = src
    .replace(/(const DL_DATA = )"[^"]*"(;)/, '$1"' + bytesToB64(adminJournalBytes) + '"$2')
    .replace(/(const DL_SAVE = )"[^\n]*"(;)/, '$1' + JSON.stringify(label) + '$2')
    .replace(/(const DL_MIME = )"[^\n]*"(;)/, '$1"application/pdf"$2')
    .replace(/(const DL_LABEL = )"[^\n]*"(;)/, '$1' + JSON.stringify(label) + '$2')
    .replace(/(const DL_META = )[^\n]*(;)/, '$1' + JSON.stringify(meta) + '$2')
    .replace(/(const BUILD_TAG = )"[^"]*"(;)/,
             '$1"E' + Date.now().toString(36).slice(-7).toUpperCase() + '"$2')
    .replace('const JOURNAL_LOCKED = false;', 'const JOURNAL_LOCKED = true;');
  saveBlob(new Blob([out], {type:'text/html;charset=utf-8'}), 'index.html');
  dlNote.textContent = '已导出 index.html（内嵌「' + adminJournalName + '」）：' +
    '用 WorkBuddy 覆盖发布这个 HTML，全站访客即看到新刊，' +
    '不再依赖任何外部文件路径或随机 ID 地址。';
});

/* B：只下载同名副本 */
copyBtn.addEventListener('click', () => {
  if (!adminJournalBytes) return;
  saveBlob(new Blob([adminJournalBytes], {type:DL_MIME}), adminJournalSave);
  dlNote.textContent = '已下载「' + adminJournalSave + '」；' +
    '仅当托管保留原文件名路径时，覆盖线上同名文件才会生效。' +
    '若覆盖后仍是旧内容，请改用「导出内嵌新刊的官网文件」。';
});

/* ================= 线上档案自动同步 ================= */
const IMG_RE = /\.(jpe?g|jfif|png|webp|gif|bmp|avif|heic|heif|tiff?|svg)$/i;
const ROSTER = __ROSTER_JSON__;
const esc = s => String(s).replace(/[&<>"']/g, c =>
  ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const natural = (a, b) => a.localeCompare(b, 'zh-CN', {numeric:true});
const encodePath = p => p.split('/').map(encodeURIComponent).join('/');
const baseName = p => p.split('/').pop();
const snapshot = sel => [...document.querySelectorAll(sel)].map(c => ({
  name: c.querySelector('.name, .leader-name').textContent,
  src: c.querySelector('img') ? c.querySelector('img').getAttribute('src') : ''
}));
const OWNER_SNAP = snapshot('#gallery .card');
const LEADER_SNAP = snapshot('#leaders .leader-row');

function bindFallback(root) {
  root.querySelectorAll('img[data-fallback]').forEach(img => {
    img.addEventListener('error', () => {
      const fb = img.getAttribute('data-fallback');
      img.removeAttribute('data-fallback');
      if (fb) img.src = fb;
    });
  });
}

function renderGallery(names, online) {
  const map = new Map(OWNER_SNAP.map(x => [x.name, x.src]));
  const g = document.getElementById('gallery');
  if (!names.length) {
    g.innerHTML = '<div class="empty">档案柜暂空 —— 请把得主照片放进 owner/ 文件夹。</div>';
    return;
  }
  g.innerHTML = names.map((n, i) => {
    const nm = baseName(n).replace(/\.[^.]+$/, '');
    const fb = map.get(n) || map.get(nm) || '';
    const src = online ? 'owner/' + encodePath(n) : fb;
    return `<article class="card">
        <div class="frame"><img src="${esc(src)}" alt="得主照片：${esc(nm)}" data-fallback="${esc(fb)}"></div>
        <div class="no">ARCHIVE NO.${String(i + 1).padStart(2, '0')}</div>
        <div class="name">${esc(nm)}</div>
        <div class="award">第 ${i + 1} 届 · 诺贝尔奖</div>
      </article>`;
  }).join('');
  bindFallback(g);
}

function renderLeaders(names, online) {
  const map = new Map(LEADER_SNAP.map(x => [x.name, x.src]));
  const box = document.getElementById('leaders');
  if (!names.length) return;
  const rank = Object.keys(ROSTER).map(k => k.toLowerCase());
  const idx = p => rank.indexOf(baseName(p).replace(/\.[^.]+$/, '').toLowerCase());
  names.sort((a, b) => {
    const ia = idx(a), ib = idx(b);
    if (ia >= 0 && ib >= 0) return ia - ib;
    if (ia >= 0) return -1;
    if (ib >= 0) return 1;
    return natural(a, b);
  });
  box.innerHTML = names.map((n, i) => {
    const nm = baseName(n).replace(/\.[^.]+$/, '');
    const info = ROSTER[nm] || ROSTER[nm.toLowerCase()] ||
      ['本院院士', 'Fellow of the Chapter', '本院院士，长期参与月度评议与档案归档。'];
    const src = online ? 'leader/' + encodePath(n) : (map.get(nm) || '');
    const fb = map.get(nm) || '';
    const photo = src
      ? `<div class="leader-photo"><img src="${esc(src)}" alt="领导照片：${esc(nm)}" data-fallback="${esc(fb)}"></div>`
      : `<div class="leader-photo empty-frame"><span>${esc(nm.slice(0, 2))}</span></div>`;
    return `<article class="leader-row">
        ${photo}
        <div class="leader-info">
          <div class="no">院务档案 NO.${String(i + 1).padStart(2, '0')}</div>
          <div class="leader-name">${esc(nm)}</div>
          <div class="role">${esc(info[0])}</div>
          <div class="role-en">${esc(info[1])}</div>
          <p class="leader-bio">${esc(info[2])}</p>
        </div>
      </article>`;
  }).join('');
  bindFallback(box);
}

async function fetchText(url) {
  try {
    const r = await fetch(url, {cache:'no-store'});
    return r.ok ? await r.text() : null;
  } catch (e) { return null; }
}

function parseIndex(text) {
  const t = text.trim();
  let out = [];
  if (t.startsWith('[') || t.startsWith('{')) {
    try {
      const j = JSON.parse(t);
      const arr = Array.isArray(j) ? j : (j.files || j.items || j.photos || []);
      out = arr.map(x => typeof x === 'string' ? x : ((x && (x.name || x.file || x.path)) || ''));
    } catch (e) {}
  }
  if (!out.length) {
    const hrefs = [...text.matchAll(/href\s*=\s*["']([^"']+)["']/gi)].map(m => m[1]);
    out = hrefs.length ? hrefs : t.split(/\r?\n/).map(s => s.trim());
  }
  return out.filter(Boolean);
}

const cleanEntry = s => {
  let x = String(s).trim().split('#')[0].split('?')[0];
  if (/^https?:\/\//i.test(x)) { try { x = new URL(x).pathname; } catch (e) { return ''; } }
  x = x.replace(/^\.?\//, '');
  if (!x || x === '..' || x.startsWith('../') || x.startsWith('/')) return '';
  try { x = decodeURIComponent(x); } catch (e) {}
  return x;
};
const stripDir = (x, dir) => {
  const segs = x.split('/').filter(Boolean);
  if (segs[0] === dir) segs.shift();
  if (!segs.length) return '';
  return segs.join('/') + (x.endsWith('/') ? '/' : '');
};
const looksLikeIndex = t => /<html[\s>]/i.test(t) &&
  /index of|directory listing|parent directory|<title[^>]*>directory/i.test(t);

async function discover(dir) {
  const stamp = Date.now();
  const urls = [dir + '/', dir + '/index.html', dir + '/?format=json',
                dir + '/photos.json', dir + '/manifest.json', dir + '/list.txt'];
  let names = [], subdirs = [], source = '';
  for (const u of urls) {
    const sep = u.includes('?') ? '&' : '?';
    const txt = await fetchText(u + sep + '_=' + stamp);
    if (!txt) continue;
    const isHtml = /<html[\s>]/i.test(txt);
    if (isHtml && !looksLikeIndex(txt)) continue;
    for (const raw of parseIndex(txt)) {
      const rel = stripDir(cleanEntry(raw), dir);
      if (!rel) continue;
      if (IMG_RE.test(rel)) names.push(rel);
      else if (rel.endsWith('/') && !rel.includes('..') && rel.split('/').length <= 3) subdirs.push(rel);
    }
    if (names.length) { source = isHtml ? 'dir' : 'manifest'; break; }
  }
  for (const sd of [...new Set(subdirs)].slice(0, 6)) {
    const txt = await fetchText(dir + '/' + sd + '?_=' + stamp);
    if (!txt || (/<html[\s>]/i.test(txt) && !looksLikeIndex(txt))) continue;
    for (const raw of parseIndex(txt)) {
      const f = cleanEntry(raw);
      if (f && IMG_RE.test(f)) names.push(sd + baseName(f));
    }
  }
  const uniq = [...new Set(names)]
    .filter(n => !/(^|\/)(photos\.json|manifest\.json|list\.txt|index\.html)$/i.test(n))
    .sort(natural);
  return uniq.length ? {names: uniq, source} : null;
}

async function refreshArchive(quiet) {
  const note = document.getElementById('archiveNote');
  if (!quiet) note.textContent = '正在检查线上档案…';
  const owner = await discover('owner');
  if (owner) renderGallery(owner.names, true);
  note.textContent = '点击照片可看大图 · 档案自动同步';
  const leader = await discover('leader');
  if (leader) renderLeaders(leader.names, true);
}

/* 管理员：选中 owner 文件夹自动生成 photos.json 并即时预览 */
const mp = document.getElementById('manifestPicker');
document.getElementById('genBtn').addEventListener('click', () => mp.click());
mp.addEventListener('change', () => {
  const files = [...mp.files].filter(f => IMG_RE.test(f.name));
  const note = document.getElementById('archiveNote');
  if (!files.length) { note.textContent = '没找到图片，请选中 owner 文件夹'; return; }
  const pairs = files.map(f => ({
    name: (f.webkitRelativePath || f.name).replace(/^[^/]+\//, ''),
    url: URL.createObjectURL(f)
  })).sort((a, b) => natural(a.name, b.name));
  const g = document.getElementById('gallery');
  g.innerHTML = pairs.map((p, i) => {
    const nm = baseName(p.name).replace(/\.[^.]+$/, '');
    return `<article class="card">
        <div class="frame"><img src="${p.url}" alt="得主照片：${esc(nm)}"></div>
        <div class="no">ARCHIVE NO.${String(i + 1).padStart(2, '0')}</div>
        <div class="name">${esc(nm)}</div>
        <div class="award">第 ${i + 1} 届 · 诺贝尔奖</div>
      </article>`;
  }).join('');
  const blob = new Blob([JSON.stringify(pairs.map(p => p.name), null, 2) + '\n'],
                        {type:'application/json'});
  const u = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = u; a.download = 'photos.json';
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(u), 3000);
  note.textContent = '已生成 photos.json：放进 owner/ 一起上传，全站访客即自动同步';
});

document.getElementById('refreshBtn').addEventListener('click', () => refreshArchive(false));
/* 切回标签页时顺手刷新一次名录，改完名录文件回来即生效 */
document.addEventListener('visibilitychange', () => {
  if (document.visibilityState === 'visible') fetchRoster();
});

/* 页面可见时每分钟自动复查 */
if (location.protocol.startsWith('http')) {
  let last = 0;
  const auto = () => {
    if (document.visibilityState !== 'visible' || app.hidden) return;
    const now = Date.now();
    if (now - last < 15000) return;
    last = now;
    refreshArchive(true);
  };
  document.addEventListener('visibilitychange', auto);
  setInterval(auto, 60000);
}
</script>
</body>
</html>
"""


def write_manifest(folder: Path, files):
    (folder / "photos.json").write_text(
        json.dumps([p.relative_to(folder).as_posix() for p in files],
                   ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8")


def main():
    photos = scan_images(OWNER)
    cards = "\n".join(photo_card(p, i) for i, p in enumerate(photos, 1))
    if not photos:
        cards = ('    <div class="empty">档案柜暂空 —— 请将得主照片放入 '
                 '<code>owner/</code> 文件夹。</div>')

    leader_files = sorted(scan_images(LEADER), key=roster_order)
    seen = set()
    leader_rows = []
    idx = 1
    for p in leader_files:
        if p.stem.lower() in seen:
            continue
        seen.add(p.stem.lower())
        leader_rows.append(leader_row(p, p.stem, idx))
        idx += 1
    for name in ROSTER:
        if name.lower() not in seen:
            leader_rows.append(leader_row(None, name, idx))
            idx += 1
    if not leader_rows:
        leader_rows.append('<div class="empty">院务档案暂空 —— 请将领导照片放入 '
                           '<code>leader/</code> 文件夹（文件名即姓名）。</div>')

    write_manifest(OWNER, photos)
    write_manifest(LEADER, leader_files)

    target = find_download_file()
    if target:
        href = quote(target.name)
        save = target.name if target.suffix else target.name + ".pdf"
        label = target.name
        raw = target.read_bytes()
        mime = guess_mime(target, raw[:8])
        data = (base64.b64encode(raw).decode("ascii")
                if len(raw) <= 12 * 1024 * 1024 else "")
        disabled = ""
    else:
        href, label, data, mime = "", "待归档", "", "application/octet-stream"
        save, disabled = DOWNLOAD_STEM + ".pdf", " disabled"
        print(f"警告：未找到合订版期刊文件{DOWNLOAD_STEM}，下载按钮暂不可用。")

    accounts = read_accounts()
    donate_src = data_url(DONATE_FILE) if DONATE_FILE.is_file() else ""
    if not donate_src:
        print("警告：未找到 donate.jpg，Donate 栏图片位为空。")

    roster_json = json.dumps(
        {k: list(v) for k, v in ROSTER.items()}, ensure_ascii=False)
    account_json = json.dumps(accounts, ensure_ascii=False)

    html = (TEMPLATE
            .replace("__PHOTO_CARDS__", cards)
            .replace("__LEADER_ROWS__", "\n".join(leader_rows))
            .replace("__DOWNLOAD_HREF__", href)
            .replace("__DOWNLOAD_SAVE__", json.dumps(save, ensure_ascii=False))
            .replace("__DOWNLOAD_DATA__", data)
            .replace("__DOWNLOAD_MIME__", mime)
            .replace("__DOWNLOAD_NAME__", json.dumps(label, ensure_ascii=False)[1:-1])
            .replace("__DOWNLOAD_DISABLED__", disabled)
            .replace("__DOWNLOAD_STEM__", DOWNLOAD_STEM)
            .replace("__NORMAL_PW__", NORMAL_PASSWORD)
            .replace("__ADMIN_NAME__", ADMIN_NAME)
            .replace("__ADMIN_PW__", ADMIN_PASSWORD)
            .replace("__GUEST_NAME__", GUEST_NAME)
            .replace("__GUEST_PW__", GUEST_PASSWORD)
            .replace("__ACCOUNT_JSON__", account_json)
            .replace("__DONATE_SRC__", donate_src)
            .replace("__ROSTER_JSON__", roster_json))
    # 标记取「除标记本身外的整份 HTML」的短哈希：内容一变标记就变，内容相同则稳定
    build_tag = hashlib.sha1(html.encode("utf-8")).hexdigest()[:8].upper()
    html = html.replace("__BUILD_TAG__", build_tag)
    OUT.write_text(html, encoding="utf-8")

    print(f"已生成自包含单文件：{OUT}  ({len(html.encode()) / 1024:.0f} KB)")
    print(f"内嵌得主照片 {len(photos)} 张、领导照片 {len(leader_files)} 张、捐献图 {'1' if donate_src else '0'} 张")
    print(f"在册账户 {len(accounts)} 个：{', '.join(accounts)}")
    print("合订版期刊：", target.name if target else "缺失")
    print("已写出 owner/photos.json、leader/photos.json 供线上目录同步使用")


if __name__ == "__main__":
    main()
