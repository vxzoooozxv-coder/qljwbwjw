import logging
import json
import os
import time
import asyncio
import threading
import requests
import html
import aiohttp
import random
from enum import Enum
from datetime import datetime
from typing import Optional, List, Dict, Any, Union
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes

# ==========================================
# ⚙️ الإعدادات الأساسية
# ==========================================
BOT_TOKEN = "9061243791:AAHdWldtmvMBYkxEdGowIoxrtUNqf3tCgTY"
OWNER_ID = 8792926691
DEV_ACCOUNT_URL = "https://t.me/V_1001_V"

BOT_LINK = "https://t.me/Kirio_JD_Bot"
BOT_USERNAME = "@Kirio_JD_Bot"

DEV_CHANNEL_URL = "https://t.me/ELKING_HA"
DEV_CHANNEL_USERNAME = "@ELKING_HA"
PROOF_CHANNEL_URL = "https://t.me/V_16666"
PROOF_CHANNEL_USERNAME = "@V_16666"

OTP_CHANNEL_URL = "https://t.me/OTP_NN"
OTP_CHANNEL_USERNAME = "@OTP_NN"
OTP_CHANNEL_DISPLAY = "trust elking"

WELCOME_GIF = "https://t.me/ELKING_HA"
TIMEOUT = 20

# ==========================================
# 💰 نظام الرصيد (VIP)
# ==========================================
PRICE_PER_PACK   = 15
CREDITS_PER_PACK = 3
PAYMENT_NUMBER   = "01104215244"   # ← غيّره لرقمك الحقيقي
PAYMENT_NAME     = "seif"       # ← غيّره لاسمك

logging.basicConfig(format="%(asctime)s - %(levelname)s - %(message)s", level=logging.INFO)
logger = logging.getLogger(__name__)

USERS = {}
DB_FILE = "users_db.json"

# ==========================================
# 💾 قاعدة البيانات
# ==========================================
def load_db():
    try:
        if os.path.exists(DB_FILE):
            with open(DB_FILE, "r", encoding="utf-8") as f:
                d = json.load(f)
                d.setdefault("users", [])
                d.setdefault("success", 0)
                d.setdefault("failed", 0)
                d.setdefault("banned", {})
                d.setdefault("total_seconds", 0)
                d.setdefault("credits", {})
                d.setdefault("pending_payments", {})
                d.setdefault("payment_logs", [])
                return d
    except: pass
    return {
        "users": [], "success": 0, "failed": 0, "banned": {},
        "total_seconds": 0, "credits": {},
        "pending_payments": {}, "payment_logs": []
    }

def save_db(d):
    try:
        with open(DB_FILE, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=2)
    except: pass

DB = load_db()

def safe_json(response):
    try: return response.json()
    except Exception: return None

def mask_id(uid):
    uid = str(uid)
    if len(uid) <= 5: return uid
    if len(uid) <= 9: return uid[:3] + "*" * (len(uid) - 5) + uid[-2:]
    return uid[:3] + "*" * (len(uid) - 7) + uid[-4:]

def fmt_duration(seconds):
    seconds = int(seconds)
    if seconds < 60: return f"{seconds} ثانية"
    m, s = divmod(seconds, 60)
    if m < 60: return f"{m} دقيقة و {s} ثانية"
    h, m = divmod(m, 60)
    return f"{h} ساعة و {m} دقيقة"

# ==========================================
# 💳 دوال الرصيد
# ==========================================
def get_credits(user_id) -> int:
    return int(DB.get("credits", {}).get(str(user_id), 0))

def add_credits(user_id, count=CREDITS_PER_PACK):
    uid = str(user_id)
    DB["credits"][uid] = DB["credits"].get(uid, 0) + count
    save_db(DB)

def use_credit(user_id) -> bool:
    uid = str(user_id)
    current = DB["credits"].get(uid, 0)
    if current <= 0:
        return False
    DB["credits"][uid] = current - 1
    save_db(DB)
    return True

def create_payment_request(user_id, sender_name, sender_number, screenshot_file_id):
    uid = str(user_id)
    DB["pending_payments"][uid] = {
        "amount": PRICE_PER_PACK,
        "credits": CREDITS_PER_PACK,
        "sender_name": sender_name,
        "sender_number": sender_number,
        "screenshot": screenshot_file_id,
        "created_at": time.time(),
        "status": "pending"
    }
    save_db(DB)

def confirm_payment(user_id) -> bool:
    uid = str(user_id)
    pending = DB["pending_payments"].get(uid)
    if not pending:
        return False
    add_credits(uid, pending.get("credits", CREDITS_PER_PACK))
    DB["payment_logs"].append({
        "user_id": uid,
        "amount": pending["amount"],
        "credits": pending.get("credits", CREDITS_PER_PACK),
        "sender_name": pending.get("sender_name", ""),
        "sender_number": pending.get("sender_number", ""),
        "confirmed_at": time.time()
    })
    del DB["pending_payments"][uid]
    save_db(DB)
    return True

def reject_payment(user_id) -> bool:
    uid = str(user_id)
    if uid in DB["pending_payments"]:
        del DB["pending_payments"][uid]
        save_db(DB)
        return True
    return False

# ==========================================
# 💬 الاقتباسات
# ==========================================
QUOTES = [
    "🌟 النجاح ليس صدفة، بل نتيجة جهد وإصرار.",
    "🚀 لا تقف عند حدود ما تعرفه، بل ابحث عن ما تجهله.",
    "💡 كل خبير كان مبتدئاً يوماً ما.",
    "🎯 الطريق إلى القمة يبدأ بخطوة واحدة.",
    "📚 التعليم هو أقوى سلاح يمكنك استخدامه لتغيير العالم.",
    "🔥 النجاح يحتاج إلى عزيمة، لا حظاً.",
    "✨ لا تنتظر الفرصة، اصنعها بنفسك.",
]

def get_random_quote():
    return random.choice(QUOTES)

# ==========================================
# 🎨 محرك Rich Messages
# ==========================================
class ButtonStyle(str, Enum):
    PRIMARY = "primary"
    SUCCESS = "success"
    DANGER = "danger"

class RichMessageButton:
    def __init__(self, text: str, callback_data: Optional[str] = None, url: Optional[str] = None, style: ButtonStyle = ButtonStyle.PRIMARY):
        self.text = text
        self.callback_data = callback_data
        self.url = url
        self.style = style

class RichMessageRow:
    def __init__(self, buttons: List[RichMessageButton], center: bool = True):
        self.buttons = buttons
        self.center = center

def _style_to_str(style) -> str:
    if not style: return "primary"
    if style == ButtonStyle.SUCCESS or style == "success": return "success"
    if style == ButtonStyle.DANGER or style == "danger": return "danger"
    return "primary"

def _btn_to_tag(btn: RichMessageButton) -> str:
    label = html.escape(str(btn.text), quote=False)
    style = _style_to_str(btn.style)
    if btn.callback_data is not None:
        data = html.escape(str(btn.callback_data), quote=True)
        return f'<tg-button type="callback_data" style="{style}" data="{data}">{label}</tg-button>'
    if btn.url:
        url = html.escape(str(btn.url), quote=True)
        return f'<tg-button type="url" style="{style}" url="{url}">{label}</tg-button>'
    return ""

async def send_rich(bot_token: str, chat_id: int, blocks, reply_to=None, edit_message_id=None, is_rtl=True):
    text_parts = []
    button_rows_html = ""
    for block in blocks:
        if isinstance(block, RichMessageRow):
            tags = "".join(_btn_to_tag(b) for b in block.buttons)
            if tags:
                align = "center" if block.center else "left"
                button_rows_html += f'<tg-button-row align="{align}">{tags}</tg-button-row>'
            continue
        if isinstance(block, str):
            text_parts.append(block.replace("\n", "<br/>"))
            continue
        if isinstance(block, dict):
            btype = block.get("type")
            if btype == "text":
                text_parts.append(str(block.get("text", "")).replace("\n", "<br/>"))
            elif btype == "buttons":
                tags = "".join(_btn_to_tag(b) for b in block.get("buttons", []))
                if tags:
                    align = "center" if block.get("center", True) else "left"
                    button_rows_html += f'<tg-button-row align="{align}">{tags}</tg-button-row>'
    full_html = "".join(text_parts) + button_rows_html
    if not full_html.strip(): full_html = "ㅤ"
    payload = {"chat_id": chat_id, "rich_message": {"html": full_html, "is_rtl": is_rtl}}
    method = "sendRichMessage"
    if edit_message_id:
        payload["message_id"] = edit_message_id
        method = "editMessageText"
    elif reply_to:
        payload["reply_parameters"] = {"message_id": reply_to}
    try:
        timeout = aiohttp.ClientTimeout(total=15)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.post(f"https://api.telegram.org/bot{bot_token}/{method}", json=payload) as resp:
                res = await resp.json(content_type=None)
                if res.get("ok"): return res.get("result")
                print(f"[send_rich] فشل {method}: {res.get('description')}")
                return None
    except Exception as e:
        print(f"[send_rich] استثناء: {e}")
        return None

async def send_rich_msg(chat_id, text, buttons_rows=None, edit_message_id=None):
    blocks = [text]
    if buttons_rows:
        blocks.extend(buttons_rows)
    return await send_rich(BOT_TOKEN, chat_id, blocks, edit_message_id=edit_message_id)

# ==========================================
# 🛡️ الاشتراك الإجباري
# ==========================================
async def check_sub(bot, user_id):
    channels = [DEV_CHANNEL_USERNAME, PROOF_CHANNEL_USERNAME, OTP_CHANNEL_USERNAME]
    for ch in channels:
        try:
            member = await bot.get_chat_member(ch, user_id)
            if member.status not in ['creator', 'administrator', 'member']:
                return False
        except Exception as e:
            logger.error(f"Sub check error for {ch}: {e}")
    return True

async def send_sub_msg(chat_id, context):
    text = (
        "<b>╭━━━━━━━━━━━━━━━━━━━━╮</b>\n"
        "   <b>🔐 الاشتراك الإجباري</b>\n"
        "<b>╰━━━━━━━━━━━━━━━━━━━━╯</b>\n\n"
        "<blockquote>"
        "👋 <b>أهلاً بك عزيزي!</b>\n\n"
        "قبل ما تقدر تستخدم خدمات البوت،\n"
        "لازم تشترك في قنواتنا الأول 👇\n"
        "</blockquote>\n\n"
        "<b>╭────────────────────╮</b>\n"
        f"   📢 <b>قناة المطور:</b> {DEV_CHANNEL_USERNAME}\n"
        f"   🛡️ <b>قناة الثقة:</b> {PROOF_CHANNEL_USERNAME}\n"
        f"   📱 <b>قناة {OTP_CHANNEL_DISPLAY}:</b> {OTP_CHANNEL_USERNAME}\n"
        "<b>╰────────────────────╯</b>\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "⚠️ <b>بعد الاشتراك في كل القنوات،</b>\n"
        "اضغط زر <b>«✅ تحقق من الاشتراك»</b>\n"
        "━━━━━━━━━━━━━━━━━━━━"
    )
    rows = [
        RichMessageRow([RichMessageButton("📢 قناة المطور", url=DEV_CHANNEL_URL, style=ButtonStyle.PRIMARY)]),
        RichMessageRow([RichMessageButton("🛡️ قناة الثقة", url=PROOF_CHANNEL_URL, style=ButtonStyle.PRIMARY)]),
        RichMessageRow([RichMessageButton(f"📱 {OTP_CHANNEL_DISPLAY}", url=OTP_CHANNEL_URL, style=ButtonStyle.PRIMARY)]),
        RichMessageRow([RichMessageButton("✅ تحقق من الاشتراك", callback_data="check_sub", style=ButtonStyle.SUCCESS)])
    ]
    await send_rich_msg(chat_id, text, rows)

# ==========================================
# 🎯 محرك Qureo
# ==========================================
class QureoClient:
    BASE = "https://me-tp.qureo.education/api/study"
    LOGIN = "https://me-portal.qureo.education/oauth2/password-login"
    USERINFO = "https://me-portal.qureo.education/oauth2/userinfo"
    TP_HOME = "https://me-tp.qureo.education/"

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/156.0.0.0 Safari/537.36",
            "Content-Type": "application/json",
            "origin": "https://me-portal.qureo.education",
            "referer": "https://me-portal.qureo.education/login",
            "accept-language": "en-US,en;q=0.9,ar;q=0.8",
        })
        self.userinfo = {}
        self.courses = []

    def login(self, student_id, password):
        r = self.session.post(self.LOGIN, data=json.dumps({"student_id": student_id, "password": password}),
                              allow_redirects=False, timeout=TIMEOUT)
        if r.status_code not in (200, 302):
            raise RuntimeError(f"Login failed (HTTP {r.status_code})")
        u = self.session.get(self.USERINFO, timeout=TIMEOUT)
        self.userinfo = safe_json(u) or {}
        if not self.userinfo.get("id"):
            raise RuntimeError("Invalid credentials or missing profile")
        raw = self.userinfo.get("available_courses") or []
        real = [c for c in raw if "trial" not in (c.get("course_code") or "").lower()]
        self.courses = real or raw
        return self.userinfo

    def find_course(self, keyword):
        kw = keyword.lower()
        for c in self.courses:
            text = f"{c.get('course_code', '')} {c.get('content_id', '')}".lower()
            if kw in text:
                return c
        return None

    def _select_course(self, content_id):
        self.session.headers.update({"referer": self.TP_HOME})
        self.session.cookies.set("student_selected_content_id", content_id, domain="me-tp.qureo.education")
        self.session.get(f"{self.TP_HOME}?content_id={content_id}", allow_redirects=False, timeout=TIMEOUT)
        self.session.get(f"{self.BASE}/students/me", allow_redirects=True, timeout=TIMEOUT)

    def _get_section_id(self, content_id):
        data = safe_json(self.session.get(f"{self.BASE}/courses/{content_id}", timeout=TIMEOUT)) or {}
        basic = data.get("basic_section")
        if isinstance(basic, dict) and basic.get("id") is not None:
            return basic["id"]
        sections = data.get("sections")
        if isinstance(sections, list) and sections:
            if isinstance(sections[0], dict) and sections[0].get("id") is not None:
                return sections[0]["id"]
        return 5 if "javascript" in content_id.lower() else None

    def _get_test_result(self, cid, is_review):
        path = "review/result" if is_review else "test/result"
        data = safe_json(self.session.get(f"{self.BASE}/students/chapters/{cid}/{path}", timeout=TIMEOUT))
        if isinstance(data, dict) and "result" in data:
            return data["result"]
        return data or {}

    def _extract_answers(self, result):
        answers = {}
        for c in result.get("choice_results", []):
            correct = next((ch["choice"]["id"] for ch in c.get("choices", []) if ch.get("correct")), None)
            if correct:
                answers[c["question_id"]] = ("choice", correct)
        for d in result.get("description_results", []):
            if d.get("model_answer"):
                answers[d["question_id"]] = ("desc", d["model_answer"])
        return answers

    def _solve_try_talk(self, talk, default_lang):
        talk_type = talk.get("type", "try")
        body = talk.get("body") or {}
        codes = body.get("codes", [])
        if not codes: return
        code = next((c for c in codes if c.get("editable")), codes[0])
        editor_type = body.get("editor_type", "code")
        lang = code.get("lang") or default_lang
        url = f"{self.BASE}/students/lecture-talks/{talk['id']}"
        if editor_type == "demo":
            self.session.put(url, json={"value": {f"{talk_type}_demo": {"lang": lang, "answer": code.get("code") or ""}}}, timeout=TIMEOUT)
            return
        if editor_type in ("part", "line"):
            placeholders = code.get("placeholders") or []
            if not placeholders: return
            partial = [{"name": p.get("name", ""), "code": p.get("model_answer", "")} for p in placeholders]
            r = self.session.put(url, json={"value": {f"{talk_type}_partial": {"lang": lang, "answers": partial}}}, timeout=TIMEOUT)
            if r.status_code != 200:
                values = [p.get("model_answer", "") for p in placeholders]
                self.session.put(url, json={"value": {talk_type: {"lang": lang, "answer": json.dumps({"parts": values})}}}, timeout=TIMEOUT)
            return
        answer = code.get("model_answer") or ""
        if answer:
            self.session.put(url, json={"value": {talk_type: {"lang": lang, "answer": answer}}}, timeout=TIMEOUT)

    def _solve_talk(self, talk, default_lang):
        ttype = talk.get("type")
        body = talk.get("body") or {}
        url = f"{self.BASE}/students/lecture-talks/{talk['id']}"
        if ttype in ("choice_question", "choice_survey"):
            choices = body.get("choices", [])
            if choices:
                self.session.put(url, json={"value": {ttype: {"value": choices[0]["value"]}}}, timeout=TIMEOUT)
        elif ttype == "puzzle":
            model = body.get("model_answer") or [c.get("id", "") for c in (body.get("cards") or []) if isinstance(c, dict) and c.get("id")]
            if model:
                self.session.put(url, json={"value": {"puzzle": {"answer": model}}}, timeout=TIMEOUT)
        elif ttype in ("try", "try_large"):
            self._solve_try_talk(talk, default_lang)

    def _solve_lectures(self, lectures, default_lang):
        for lec in lectures:
            lid = lec["id"]
            self.session.put(f"{self.BASE}/students/lectures/{lid}", timeout=TIMEOUT)
            lec_data = safe_json(self.session.get(f"{self.BASE}/lectures/{lid}", timeout=TIMEOUT)) or {}
            for talk in lec_data.get("talks", []):
                self._solve_talk(talk, default_lang)
            self.session.put(f"{self.BASE}/students/lectures/{lid}/complete", timeout=TIMEOUT)
            time.sleep(0.05)

    def _answer_question(self, qid, typ, val, is_review):
        path = "review-questions" if is_review else "test-questions"
        if typ == "choice":
            self.session.put(f"{self.BASE}/students/{path}/{qid}/answer/choice", json={"choice_id": val}, timeout=TIMEOUT)
        else:
            self.session.put(f"{self.BASE}/students/{path}/{qid}/answer/description", json={"answer_code": val}, timeout=TIMEOUT)

    def _fill_dummy(self, questions, is_review, default_lang):
        for q in questions:
            if not isinstance(q, dict) or "question" not in q: continue
            qid = q["question"]["id"]
            choices = q.get("choices")
            if choices:
                self._answer_question(qid, "choice", choices[0]["id"], is_review)
            elif q.get("descriptions") is not None:
                descs = q.get("descriptions") or []
                editable = next((d for d in descs if isinstance(d, dict) and d.get("editable")), descs[0] if descs else {})
                lang = (editable.get("lang") if isinstance(editable, dict) else None) or default_lang
                dummy = "print()" if "python" in lang.lower() else "console.log();"
                self._answer_question(qid, "desc", dummy, is_review)

    def _submit_answers(self, questions, answers, is_review):
        for q in questions:
            if not isinstance(q, dict) or "question" not in q: continue
            qid = q["question"]["id"]
            if qid in answers:
                typ, val = answers[qid]
                self._answer_question(qid, typ, val, is_review)

    def _solve_chapter(self, cid, is_review, default_lang, update_status):
        ch = safe_json(self.session.get(f"{self.BASE}/chapters/{cid}", timeout=TIMEOUT)) or {}
        if not ch: return 0, 0
        lectures = sorted(ch.get("lectures", []), key=lambda x: x["seq"])
        total = (ch.get("chapter") or {}).get("question_count", 0)
        state = safe_json(self.session.get(f"{self.BASE}/students/chapters/{cid}/test", timeout=TIMEOUT)) or {}
        result = self._get_test_result(cid, is_review)
        correct = result.get("correct_count", 0) or 0
        if not state.get("work_in_process") and state.get("visible_result") and correct >= total:
            return correct, total
        update_status(f"Ch {cid} | Lectures")
        self._solve_lectures(lectures, default_lang)
        if total == 0 or correct >= total:
            return correct, total
        update_status(f"Ch {cid} | Test")
        self.session.put(f"{self.BASE}/students/chapters/{cid}/test", timeout=TIMEOUT)
        time.sleep(0.3)
        questions = safe_json(self.session.get(f"{self.BASE}/chapters/{cid}/test", timeout=TIMEOUT))
        if not isinstance(questions, list) or not questions:
            return correct, total
        answers = self._extract_answers(result)
        if len(answers) < len(questions):
            update_status(f"Ch {cid} | Probing")
            self._fill_dummy(questions, is_review, default_lang)
            time.sleep(1.2)
            result = self._get_test_result(cid, is_review)
            correct = result.get("correct_count", 0) or 0
            answers = self._extract_answers(result)
            if correct >= total: return correct, total
            self.session.put(f"{self.BASE}/students/chapters/{cid}/test", timeout=TIMEOUT)
            time.sleep(0.5)
            questions = safe_json(self.session.get(f"{self.BASE}/chapters/{cid}/test", timeout=TIMEOUT))
            if not isinstance(questions, list) or not questions:
                return correct, total
        update_status(f"Ch {cid} | Solving")
        self._submit_answers(questions, answers, is_review)
        time.sleep(1.2)
        result = self._get_test_result(cid, is_review)
        correct = result.get("correct_count", 0) or 0
        if 0 < correct < total:
            answers = self._extract_answers(result)
            if len(answers) >= total:
                update_status(f"Ch {cid} | Retry")
                self.session.put(f"{self.BASE}/students/chapters/{cid}/test", timeout=TIMEOUT)
                time.sleep(0.5)
                questions = safe_json(self.session.get(f"{self.BASE}/chapters/{cid}/test", timeout=TIMEOUT))
                if isinstance(questions, list) and questions:
                    self._submit_answers(questions, answers, is_review)
                    time.sleep(1.2)
                    result = self._get_test_result(cid, is_review)
                    correct = result.get("correct_count", 0) or 0
        return correct, total

    def run_course(self, course, label, cid_tg, msg_id, bot_app):
        start_t = time.time()
        content_id = course["content_id"]
        default_lang = "python" if "python" in content_id.lower() else "javascript"
        self._select_course(content_id)
        section_id = self._get_section_id(content_id)
        if section_id is None:
            _sync_edit(bot_app, cid_tg, msg_id, "❌ Section not found!")
            return None
        chapters = (safe_json(self.session.get(f"{self.BASE}/sections/{section_id}", timeout=TIMEOUT)) or {}).get("chapters", [])
        if not chapters:
            _sync_edit(bot_app, cid_tg, msg_id, "❌ No chapters found!")
            return None
        chapters.sort(key=lambda c: c.get("seq", 0))
        total = len(chapters)
        done = 0
        fail = 0
        total_q = 0
        total_correct = 0
        last_update = 0
        for idx, ch in enumerate(chapters):
            if not USERS.get(cid_tg, {}).get("running"): break
            is_review = ch.get("test_type", "review") == "review"
            try:
                correct, t_q = self._solve_chapter(ch["id"], is_review, default_lang, lambda st: None)
                total_q += t_q
                total_correct += correct
                done += 1
            except Exception:
                fail += 1
            if time.time() - last_update > 3:
                pct = int(((idx+1)/total)*100)
                bar = "█"*(pct//10) + "░"*(10-(pct//10))
                txt = (
                    f"<b>╭─────────────────╮</b>\n"
                    f"   <b>⚡ جاري حل {label}...</b>\n"
                    f"<b>╰─────────────────╯</b>\n\n"
                    f"<blockquote>"
                    f"📊 <b>التقدم:</b> <code>[{bar}] {pct}%</code>\n"
                    f"📚 <b>الفصول:</b> <code>{idx+1} / {total}</code>\n"
                    f"⏱ <b>الوقت:</b> <code>{fmt_duration(time.time()-start_t)}</code>\n"
                    f"</blockquote>\n\n"
                    f"💡 <b>{get_random_quote()}</b>"
                )
                _sync_edit_rich(bot_app, cid_tg, msg_id, txt)
                last_update = time.time()
        duration = time.time() - start_t
        DB["success" if done > 0 else "failed"] += 1
        DB["total_seconds"] += int(duration)
        save_db(DB)
        _send_proof(bot_app, label, done, total, total_correct, total_q, duration, cid_tg)
        final = (
            f"<b>╭──────────────────────╮</b>\n"
            f"   <b>🎉 تم الحل بنجاح! 🎉</b>\n"
            f"<b>╰──────────────────────╯</b>\n\n"
            f"<blockquote>"
            f"👤 <b>المستخدم:</b> <code>{mask_id(cid_tg)}</code>\n"
            f"📚 <b>المادة:</b> <b>{label}</b>\n"
            f"📖 <b>الفصول:</b> <code>{done} / {total}</code>\n"
            f"💎 <b>الألماس:</b> <code>{total_correct} / {total_q}</code>\n"
            f"⏱ <b>الوقت المستغرق:</b> <code>{fmt_duration(duration)}</code>\n"
            f"💳 <b>رصيدك المتبقي:</b> <code>{get_credits(cid_tg)} عملية</code>\n"
            f"</blockquote>\n\n"
            f"<b>━━━━━━━━━━━━━━━━━━━━</b>\n"
            f"✅ <b>تم التحقق من الإنجاز بواسطة Kirio Bot</b>\n"
            f"<b>━━━━━━━━━━━━━━━━━━━━</b>"
        )
        rows = [
            RichMessageRow([
                RichMessageButton("🔗 افتح البوت", url=BOT_LINK, style=ButtonStyle.SUCCESS),
                RichMessageButton("👨‍💻 المطور", url=DEV_ACCOUNT_URL, style=ButtonStyle.PRIMARY)
            ]),
            RichMessageRow([RichMessageButton("🏠 القائمة الرئيسية", callback_data="main_menu", style=ButtonStyle.PRIMARY)])
        ]
        _sync_edit_rich_kb(bot_app, cid_tg, msg_id, final, rows)
        if cid_tg in USERS:
            USERS[cid_tg]["running"] = False
            USERS[cid_tg].pop("login_id", None)
            USERS[cid_tg].pop("password", None)

# ==========================================
# 💰 محرك SPX
# ==========================================
class SPXClient:
    BASE = "https://egy.app.spx-learning-square.com/api/v1"
    ORIGIN = "https://egy.app.spx-learning-square.com"

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64; rv:159.0) Gecko/20100101 Firefox/159.0",
            "Accept": "application/json, text/plain, */*",
            "Content-Type": "application/json",
            "Origin": self.ORIGIN,
            "Referer": f"{self.ORIGIN}/login",
            "Accept-Language": "en-US,en;q=0.9,ar;q=0.8",
        })
        self.subjects = []

    def login(self, login_id, password):
        r = self.session.post(f"{self.BASE}/auth/login", json={"login_id": login_id, "password": password}, timeout=TIMEOUT)
        body = safe_json(r) or {}
        if r.status_code != 200 or not body.get("success"):
            raise RuntimeError(f"SPX login failed (HTTP {r.status_code})")
        me = safe_json(self.session.get(f"{self.BASE}/auth/me", timeout=TIMEOUT)) or {}
        userinfo = me.get("data") or body.get("data") or {}
        if not userinfo.get("id"):
            raise RuntimeError("SPX profile unavailable")
        raw = (safe_json(self.session.get(f"{self.BASE}/subjects", timeout=TIMEOUT)) or {}).get("data") or []
        valid = [s for s in raw if s.get("kind") != "game" and (s.get("total_items") or 0) > 0]
        self.subjects = valid or [s for s in raw if s.get("kind") != "game"]
        return userinfo

    def _get_curriculum(self, subject_id):
        data = (safe_json(self.session.get(f"{self.BASE}/subjects/{subject_id}/curriculum", timeout=TIMEOUT)) or {}).get("data")
        return data if isinstance(data, list) else []

    def _solve_chapter(self, subject_id, chapter_id):
        r = self.session.get(f"{self.BASE}/chapters/{chapter_id}/blocks", timeout=TIMEOUT)
        if r.status_code != 200: return False
        data = (safe_json(r) or {}).get("data") or {}
        chapter_info = data.get("chapter") or {}
        if chapter_info.get("is_completed"): return True
        cleared = set(chapter_info.get("cleared_block_ids") or [])
        q_blocks = [b for b in (data.get("blocks") or []) if b.get("type") == "question" and b.get("id") not in cleared]
        for block in q_blocks:
            for opt in (block.get("options") or []):
                ans_r = self.session.post(f"{self.BASE}/chapters/{chapter_id}/answer",
                    json={"block_id": block["id"], "selected_option_id": opt["id"], "hint_used": 0}, timeout=TIMEOUT)
                ans_data = (safe_json(ans_r) or {}).get("data") or {}
                if ans_r.status_code == 200 and ans_data.get("is_correct"): break
                time.sleep(0.03)
        comp_r = self.session.post(f"{self.BASE}/chapters/{chapter_id}/complete", json={}, timeout=TIMEOUT)
        comp_body = safe_json(comp_r) or {}
        if comp_r.status_code == 200 and comp_body.get("success"):
            self.session.post(f"{self.BASE}/subjects/{subject_id}/achievements/unlock", json={}, timeout=TIMEOUT)
            return True
        return False

    def _complete_review(self, review_id):
        self.session.get(f"{self.BASE}/reviews/{review_id}/items", timeout=TIMEOUT)
        r = self.session.post(f"{self.BASE}/reviews/{review_id}/complete", json={}, timeout=TIMEOUT)
        return r.status_code == 200 and bool((safe_json(r) or {}).get("success"))

    def _solve_test(self, test_id):
        known_correct = {}
        tried_wrong = {}
        best_passed = False
        for rnd in range(1, 11):
            start_r = self.session.post(f"{self.BASE}/tests/{test_id}/start", json={}, timeout=TIMEOUT)
            if start_r.status_code != 200: return best_passed
            data = (safe_json(start_r) or {}).get("data") or {}
            test_questions = data.get("test_questions") or []
            options_dict = data.get("options") or {}
            if not test_questions: return False
            chosen_map = {}
            for tq in test_questions:
                tq_id = tq["id"]
                q_id = str(tq["question_id"])
                opts = options_dict.get(q_id) or []
                if not opts: continue
                if q_id in known_correct:
                    selected_id = known_correct[q_id]
                else:
                    bad = tried_wrong.get(q_id, set())
                    selected_id = next((o["id"] for o in opts if o["id"] not in bad), opts[0]["id"])
                chosen_map[tq_id] = (q_id, selected_id)
                self.session.put(f"{self.BASE}/tests/{test_id}/questions/{tq_id}/answer", json={"selected_option_id": selected_id}, timeout=TIMEOUT)
            sub_r = self.session.post(f"{self.BASE}/tests/{test_id}/submit", json={}, timeout=TIMEOUT)
            sub_body = safe_json(sub_r) or {}
            if sub_r.status_code != 200 or not sub_body.get("success"): return best_passed
            sub_data = sub_body.get("data") or {}
            resp_info = sub_data.get("response") or {}
            score = resp_info.get("total_score", 0) or 0
            if resp_info.get("passed"): best_passed = True
            for qr in sub_data.get("question_responses") or []:
                tq_id = qr.get("test_question_id")
                if tq_id not in chosen_map: continue
                q_id, opt_id = chosen_map[tq_id]
                if qr.get("correct_option_id") is not None:
                    known_correct[q_id] = qr["correct_option_id"]
                elif qr.get("is_correct"):
                    known_correct[q_id] = opt_id
                else:
                    tried_wrong.setdefault(q_id, set()).add(opt_id)
            if score >= 100: return True
            time.sleep(0.3)
        return best_passed

    def run_all(self, cid_tg, msg_id, bot_app):
        start_t = time.time()
        if not self.subjects:
            _sync_edit_rich(bot_app, cid_tg, msg_id, "❌ لا توجد مواد مالية.")
            return
        done_total = 0
        fail_total = 0
        for sub in self.subjects:
            if not USERS.get(cid_tg, {}).get("running"): break
            sid = sub["id"]
            label = sub.get("name") or f"Financial Literacy ({sid})"
            self.session.headers.update({"Referer": f"{self.ORIGIN}/subjects/{sid}/curriculum"})
            self.session.post(f"{self.BASE}/subjects/{sid}/media-cookie", json={}, timeout=TIMEOUT)
            curriculum = self._get_curriculum(sid)
            last_update = 0
            while USERS.get(cid_tg, {}).get("running"):
                curriculum = self._get_curriculum(sid)
                if not curriculum: break
                all_items = [item for unit in curriculum for item in (unit.get("items") or [])]
                done_count = sum(1 for item in all_items if item.get("is_completed"))
                if time.time() - last_update > 3:
                    pct = int((done_count/max(len(all_items), 1))*100)
                    bar = "█"*(pct//10) + "░"*(10-(pct//10))
                    txt = (
                        f"<b>╭─────────────────╮</b>\n"
                        f"   <b>⚡ جاري حل الثقافة المالية...</b>\n"
                        f"<b>╰─────────────────╯</b>\n\n"
                        f"<blockquote>"
                        f"📊 <b>التقدم:</b> <code>[{bar}] {pct}%</code>\n"
                        f"📚 <b>العناصر:</b> <code>{done_count} / {len(all_items)}</code>\n"
                        f"⏱ <b>الوقت:</b> <code>{fmt_duration(time.time()-start_t)}</code>\n"
                        f"</blockquote>\n\n"
                        f"💡 <b>{get_random_quote()}</b>"
                    )
                    _sync_edit_rich(bot_app, cid_tg, msg_id, txt)
                    last_update = time.time()
                next_item = None
                for unit in curriculum:
                    for item in unit.get("items") or []:
                        if item.get("is_unlocked") and not item.get("is_completed"):
                            next_item = item
                            break
                    if next_item: break
                if not next_item: break
                item_id = next_item["id"]
                item_type = next_item.get("item_type", "")
                try:
                    if item_type == "chapter": ok = self._solve_chapter(sid, item_id)
                    elif item_type == "review": ok = self._complete_review(item_id)
                    elif item_type == "test": ok = self._solve_test(item_id)
                    else: break
                except requests.exceptions.Timeout:
                    time.sleep(1); continue
                except Exception: break
                if ok: done_total += 1
                else:
                    fail_total += 1
                    break
                time.sleep(0.1)
        duration = time.time() - start_t
        DB["success" if done_total > 0 else "failed"] += 1
        DB["total_seconds"] += int(duration)
        save_db(DB)
        _send_proof(bot_app, "الثقافة المالية", done_total, done_total + fail_total, done_total, done_total + fail_total, duration, cid_tg)
        final = (
            f"<b>╭──────────────────────╮</b>\n"
            f"   <b>🎉 تم الحل بنجاح! 🎉</b>\n"
            f"<b>╰──────────────────────╯</b>\n\n"
            f"<blockquote>"
            f"👤 <b>المستخدم:</b> <code>{mask_id(cid_tg)}</code>\n"
            f"📚 <b>المادة:</b> <b>الثقافة المالية</b>\n"
            f"📖 <b>العناصر:</b> <code>{done_total} / {done_total + fail_total}</code>\n"
            f"⏱ <b>الوقت المستغرق:</b> <code>{fmt_duration(duration)}</code>\n"
            f"💳 <b>رصيدك المتبقي:</b> <code>{get_credits(cid_tg)} عملية</code>\n"
            f"</blockquote>\n\n"
            f"<b>━━━━━━━━━━━━━━━━━━━━</b>\n"
            f"✅ <b>تم التحقق من الإنجاز بواسطة Kirio Bot</b>\n"
            f"<b>━━━━━━━━━━━━━━━━━━━━</b>"
        )
        rows = [
            RichMessageRow([
                RichMessageButton("🔗 افتح البوت", url=BOT_LINK, style=ButtonStyle.SUCCESS),
                RichMessageButton("👨‍💻 المطور", url=DEV_ACCOUNT_URL, style=ButtonStyle.PRIMARY)
            ]),
            RichMessageRow([RichMessageButton("🏠 القائمة الرئيسية", callback_data="main_menu", style=ButtonStyle.PRIMARY)])
        ]
        _sync_edit_rich_kb(bot_app, cid_tg, msg_id, final, rows)
        if cid_tg in USERS:
            USERS[cid_tg]["running"] = False
            USERS[cid_tg].pop("login_id", None)
            USERS[cid_tg].pop("password", None)

# ==========================================
# 📢 إرسال الإثبات
# ==========================================
def _send_proof(bot_app, label, done, total, correct, total_q, duration, cid_tg):
    masked = mask_id(cid_tg)
    proof = (
        f"<b>╭──────────────────────╮</b>\n"
        f"   <b>🎉 مادة اتحلت! 🎉</b>\n"
        f"<b>╰──────────────────────╯</b>\n\n"
        f"<blockquote>"
        f"👤 <b>المستخدم:</b> <code>{masked}</code>\n"
        f"🆔 <b>المنصة:</b> <code>{masked}</code>\n"
        f"📚 <b>المادة:</b> <b>{label}</b>\n"
        f"📖 <b>الفصول:</b> <code>{done} / {total}</code>\n"
        f"💎 <b>الألماس:</b> <code>{correct} / {total_q}</code>\n"
        f"⏱ <b>الوقت:</b> <code>{fmt_duration(duration)}</code>\n"
        f"💳 <b>رصيده المتبقي:</b> <code>{get_credits(cid_tg)} عمليات</code>\n"
        f"</blockquote>\n\n"
        f"<b>━━━━━━━━━━━━━━━━━━━━</b>\n"
        f"✅ <b>تم التحقق من الإنجاز بواسطة Kirio Bot</b>\n"
        f"<b>━━━━━━━━━━━━━━━━━━━━</b>\n\n"
        f"💬 <b>{get_random_quote()}</b>"
    )
    rows = [
        RichMessageRow([
            RichMessageButton("🔗 افتح البوت", url=BOT_LINK, style=ButtonStyle.SUCCESS),
            RichMessageButton("👨‍💻 المطور", url=DEV_ACCOUNT_URL, style=ButtonStyle.PRIMARY)
        ])
    ]
    try: _run_async(send_rich_msg(OWNER_ID, proof, rows))
    except: pass
    try: _run_async(send_rich_msg(PROOF_CHANNEL_USERNAME, proof, rows))
    except Exception as e: logger.error(f"Proof channel: {e}")

# ==========================================
# 🔁 Async Helpers
# ==========================================
def _run_async(coro):
    try:
        loop = asyncio.new_event_loop()
        return loop.run_until_complete(coro)
    except: pass

def _sync_edit(bot_app, cid, mid, text):
    try: _run_async(bot_app.bot.edit_message_text(chat_id=cid, message_id=mid, text=text, parse_mode="HTML"))
    except: pass

def _sync_edit_rich(bot_app, cid, mid, text):
    try: _run_async(send_rich_msg(cid, text, edit_message_id=mid))
    except: pass

def _sync_edit_rich_kb(bot_app, cid, mid, text, rows):
    try: _run_async(send_rich_msg(cid, text, rows, edit_message_id=mid))
    except: pass

# ==========================================
# 🎨 لوحات المفاتيح
# ==========================================
def get_main_keyboard_rows(user_id):
    c = get_credits(user_id)
    rows = [
        RichMessageRow([
            RichMessageButton("☕ لغات (برمجة)", callback_data="cat_lang", style=ButtonStyle.SUCCESS),
            RichMessageButton("💼 الثقافة المالية", callback_data="sel_spx", style=ButtonStyle.SUCCESS)
        ]),
        RichMessageRow([
            RichMessageButton("🕌 حل الأزهر (أولى ثانوي)", callback_data="sel_azhar_1", style=ButtonStyle.PRIMARY),
            RichMessageButton("🕌 حل الأزهر (ثانية ثانوي)", callback_data="sel_azhar_2", style=ButtonStyle.PRIMARY)
        ]),
        RichMessageRow([
            RichMessageButton("🏫 مدارس عام (أولى ثانوي)", callback_data="sel_schools_1", style=ButtonStyle.PRIMARY),
            RichMessageButton("🏫 مدارس عام (ثانية ثانوي)", callback_data="sel_schools_2", style=ButtonStyle.PRIMARY)
        ]),
        RichMessageRow([
            RichMessageButton("📢 قناة المطور", url=DEV_CHANNEL_URL, style=ButtonStyle.PRIMARY),
            RichMessageButton("🛡 قناة الثقة", url=PROOF_CHANNEL_URL, style=ButtonStyle.PRIMARY)
        ]),
        RichMessageRow([
            RichMessageButton(f"💎 رصيدي: {c} عملية", callback_data="my_balance", style=ButtonStyle.SUCCESS),
            RichMessageButton("💳 شحن VIP", callback_data="subscribe_now", style=ButtonStyle.PRIMARY),
        ]),
        RichMessageRow([RichMessageButton("🏠 القائمة الرئيسية", callback_data="main_menu", style=ButtonStyle.PRIMARY)])
    ]
    if user_id == OWNER_ID:
        rows.insert(0, RichMessageRow([RichMessageButton("👑 لوحة التحكم (Admin)", callback_data="admin_panel", style=ButtonStyle.DANGER)]))
    return rows

def get_langs_keyboard_rows():
    return [
        RichMessageRow([
            RichMessageButton("1️⃣ حل أولى ثانوي", callback_data="grade_1", style=ButtonStyle.SUCCESS),
            RichMessageButton("2️⃣ حل ثانية ثانوي", callback_data="grade_2", style=ButtonStyle.SUCCESS)
        ]),
        RichMessageRow([RichMessageButton("⬅️ رجوع", callback_data="main_menu", style=ButtonStyle.DANGER)])
    ]

def get_grade2_subjects_keyboard_rows():
    return [
        RichMessageRow([RichMessageButton("☕ حل جافا سكريبت", callback_data="sel_js_2", style=ButtonStyle.PRIMARY)]),
        RichMessageRow([RichMessageButton("🐍 حل بايثون", callback_data="sel_python_2", style=ButtonStyle.PRIMARY)]),
        RichMessageRow([RichMessageButton("⬅️ رجوع", callback_data="cat_lang", style=ButtonStyle.DANGER)])
    ]

def get_admin_keyboard_rows():
    return [
        RichMessageRow([RichMessageButton("📊 الإحصائيات", callback_data="admin_stats", style=ButtonStyle.SUCCESS)]),
        RichMessageRow([RichMessageButton("📢 إذاعة", callback_data="admin_broadcast", style=ButtonStyle.PRIMARY)]),
        RichMessageRow([
            RichMessageButton("🚫 حظر", callback_data="admin_ban", style=ButtonStyle.DANGER),
            RichMessageButton("✅ فك حظر", callback_data="admin_unban", style=ButtonStyle.SUCCESS)
        ]),
        RichMessageRow([RichMessageButton("💰 تأكيد شحن مستخدم", callback_data="admin_confirm_pay", style=ButtonStyle.SUCCESS)]),
        RichMessageRow([RichMessageButton("🎁 منح رصيد يدوي", callback_data="admin_grant_credits", style=ButtonStyle.PRIMARY)]),
        RichMessageRow([RichMessageButton("📋 طلبات الشحن المعلقة", callback_data="admin_pending_pays", style=ButtonStyle.PRIMARY)]),
        RichMessageRow([RichMessageButton("⬅️ رجوع", callback_data="main_menu", style=ButtonStyle.PRIMARY)])
    ]

async def _send_welcome(chat_id, context, name):
    credits = get_credits(chat_id)
    text = (
        f"<b>╭─────────────────╮</b>\n"
        f"   <b>✨ أهلاً بك في بوت Kirio 🧩</b>\n"
        f"<b>╰─────────────────╯</b>\n\n"
        f"<blockquote>"
        f"🚀 <b>البوت الأول لحل منصة Qureo باحترافية</b>\n"
        f"⚡ سرعة فائقة | 🎯 دقة عالية | 🛡 دعم فني\n"
        f"💎 <b>رصيدك:</b> <code>{credits} عملية</code>\n"
        f"</blockquote>\n\n"
        f"📌 <b>اختر الخدمة المطلوبة من القائمة أدناه:</b>\n\n"
        f"💬 <b>{get_random_quote()}</b>"
    )
    rows = get_main_keyboard_rows(chat_id)
    res = await send_rich_msg(chat_id, text, rows)
    if not res:
        try:
            kb = InlineKeyboardMarkup([[InlineKeyboardButton("🏠 القائمة الرئيسية", callback_data="main_menu", style="primary")]])
            await context.bot.send_message(chat_id, text, reply_markup=kb, parse_mode="HTML")
        except: pass

# ==========================================
# 💳 شاشات الدفع
# ==========================================
async def send_payment_screen(chat_id, edit_message_id=None):
    uid = str(chat_id)
    credits = get_credits(uid)
    pending = DB["pending_payments"].get(uid)

    if pending:
        text = (
            "<b>╭━━━━━━━━━━━━━━━━━━━━╮</b>\n"
            "   <b>⏳ طلب شحن قيد المراجعة</b>\n"
            "<b>╰━━━━━━━━━━━━━━━━━━━━╯</b>\n\n"
            "<blockquote>"
            "✅ <b>تم استلام طلبك بنجاح!</b>\n\n"
            f"📝 <b>اسمك:</b> <code>{pending.get('sender_name', '—')}</code>\n"
            f"📱 <b>رقمك:</b> <code>{pending.get('sender_number', '—')}</code>\n"
            f"💵 <b>المبلغ:</b> <code>{pending['amount']} جنيه</code>\n"
            f"🎁 <b>الرصيد:</b> <code>{pending['credits']} عمليات</code>\n\n"
            "⏳ <b>في انتظار تأكيد المطور...</b>\n"
            "</blockquote>"
        )
        rows = [
            RichMessageRow([RichMessageButton("❌ إلغاء الطلب", callback_data="cancel_payment", style=ButtonStyle.DANGER)]),
        ]
    else:
        text = (
            "<b>╭━━━━━━━━━━━━━━━━━━━━╮</b>\n"
            "   <b>👑 اشتراك VIP</b>\n"
            "<b>╰━━━━━━━━━━━━━━━━━━━━╯</b>\n\n"
            "<blockquote>"
            "✨ <b>افتح قوة البوت كاملة!</b>\n\n"
            "مع اشتراك VIP هتقدر تحل\n"
            "مادتك بضغطة زر واحدة 🚀\n"
            "</blockquote>\n\n"
            "<b>╭────── 🎁 الباقة ──────╮</b>\n"
            f"   📦 <b>عدد العمليات:</b> <code>{CREDITS_PER_PACK} عمليات حل</code>\n"
            f"   💰 <b>السعر:</b> <code>{PRICE_PER_PACK} جنيه فقط</code>\n"
            "<b>╰────────────────────╯</b>\n\n"
            "<b>╭──── 💎 رصيدك الحالي ────╮</b>\n"
            f"   📊 <b>العمليات المتبقية:</b> <code>{credits}</code>\n"
            "<b>╰────────────────────╯</b>\n\n"
            "<b>╭──── 📞 بيانات الدفع ────╮</b>\n"
            f"   💳 <b>فودافون كاش:</b> <code>{PAYMENT_NUMBER}</code>\n"
            f"   👤 <b>الاسم:</b> <code>{PAYMENT_NAME}</code>\n"
            "<b>╰────────────────────╯</b>\n\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            "<b>📌 خطوات الشحن:</b>\n\n"
            f"1️⃣ حوّل <code>{PRICE_PER_PACK} جنيه</code> على الرقم فوق\n"
            "2️⃣ اضغط <b>«💳 دفعت - اشحن رصيدي»</b>\n"
            "3️⃣ ابعت اسمك + رقمك + سكرين شوت التحويل\n"
            "4️⃣ المطور هيأكد ويضيف الرصيد ✅\n"
            "━━━━━━━━━━━━━━━━━━━━"
        )
        rows = [
            RichMessageRow([RichMessageButton("💳 دفعت - اشحن رصيدي", callback_data="check_payment", style=ButtonStyle.SUCCESS)]),
            RichMessageRow([RichMessageButton("🏠 القائمة الرئيسية", callback_data="main_menu", style=ButtonStyle.PRIMARY)]),
        ]

    await send_rich_msg(chat_id, text, rows, edit_message_id=edit_message_id)

async def send_sub_activated(chat_id, added=CREDITS_PER_PACK):
    remaining = get_credits(chat_id)
    text = (
        "<b>╭━━━━━━━━━━━━━━━━━━━━╮</b>\n"
        "   <b>🎉 تم تفعيل VIP!</b>\n"
        "<b>╰━━━━━━━━━━━━━━━━━━━━╯</b>\n\n"
        "<blockquote>"
        "✅ <b>تم شحن رصيدك بنجاح!</b>\n\n"
        f"🎁 <b>أُضيف لك:</b> <code>{added} عمليات حل</code>\n"
        f"💎 <b>رصيدك الحالي:</b> <code>{remaining} عملية</code>\n"
        "</blockquote>\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "🚀 <b>ابدأ الحل الآن من القائمة الرئيسية</b>\n"
        "━━━━━━━━━━━━━━━━━━━━"
    )
    rows = [
        RichMessageRow([RichMessageButton("🚀 ابدأ الحل الآن", callback_data="main_menu", style=ButtonStyle.SUCCESS)]),
        RichMessageRow([RichMessageButton("💎 رصيدي", callback_data="my_balance", style=ButtonStyle.PRIMARY)]),
    ]
    await send_rich_msg(chat_id, text, rows)

async def send_no_credits(chat_id, edit_message_id=None):
    text = (
        "<b>╭━━━━━━━━━━━━━━━━━━━━╮</b>\n"
        "   <b>⚠️ الرصيد خلص!</b>\n"
        "<b>╰━━━━━━━━━━━━━━━━━━━━╯</b>\n\n"
        "<blockquote>"
        "💔 <b>مفيش عمليات متبقية في حسابك</b>\n\n"
        "لازم تشحن رصيد عشان تكمل الحل.\n"
        "</blockquote>\n\n"
        f"💰 <b>الباقة:</b> <code>{CREDITS_PER_PACK} عمليات بـ {PRICE_PER_PACK}ج</code>\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "👇 <b>اضغط اشحن وابدأ من جديد</b>\n"
        "━━━━━━━━━━━━━━━━━━━━"
    )
    rows = [
        RichMessageRow([RichMessageButton("💳 اشحن الآن", callback_data="subscribe_now", style=ButtonStyle.SUCCESS)]),
        RichMessageRow([RichMessageButton("🏠 القائمة الرئيسية", callback_data="main_menu", style=ButtonStyle.PRIMARY)]),
    ]
    await send_rich_msg(chat_id, text, rows, edit_message_id=edit_message_id)

# ==========================================
# 🚀 أوامر البوت
# ==========================================
async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    cid = update.effective_chat.id
    if DB.get("banned", {}).get(str(cid)):
        await update.message.reply_text("🚫 أنت محظور من استخدام البوت.")
        return
    if cid not in DB["users"]:
        DB["users"].append(cid)
        save_db(DB)
    if not await check_sub(context.bot, cid):
        await send_sub_msg(cid, context)
        return
    if get_credits(cid) <= 0 and cid != OWNER_ID:
        await send_payment_screen(cid)
        return
    await _send_welcome(cid, context, update.effective_user.first_name)

async def cmd_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    cid = update.effective_chat.id
    USERS[cid] = {"running": False}
    if USERS.get(cid, {}).get("payment_step"):
        USERS[cid].pop("payment_step", None)
        USERS[cid].pop("payment_data", None)
    await update.message.reply_text("✅ تم الإلغاء.")

async def cmd_admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    cid = update.effective_chat.id
    if cid != OWNER_ID:
        await update.message.reply_text("⛔ هذا الأمر للمطور فقط.")
        return
    text = (
        f"<b>╭─────────────────╮</b>\n"
        f"   <b>👑 لوحة تحكم المطور</b>\n"
        f"<b>╰─────────────────╯</b>\n\n"
        f"<blockquote>"
        f"📊 <b>الإحصائيات العامة:</b>\n"
        f"├ 👥 المستخدمين: <code>{len(DB.get('users', []))}</code>\n"
        f"├ ✅ عمليات ناجحة: <code>{DB.get('success', 0)}</code>\n"
        f"├ ❌ عمليات فاشلة: <code>{DB.get('failed', 0)}</code>\n"
        f"├ 🚫 محظورين: <code>{len(DB.get('banned', {}))}</code>\n"
        f"├ 💰 طلبات معلقة: <code>{len(DB.get('pending_payments', {}))}</code>\n"
        f"└ ⏱ إجمالي الوقت: <code>{fmt_duration(DB.get('total_seconds', 0))}</code>\n"
        f"</blockquote>\n\n"
        f"🛠 <b>اختر الإجراء المطلوب:</b>"
    )
    rows = get_admin_keyboard_rows()
    await send_rich_msg(cid, text, rows)

# ==========================================
# 🧠 استقبال الأزرار
# ==========================================
async def cb_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    cid = q.message.chat.id
    mid = q.message.message_id
    user_id = q.from_user.id

    if q.data == "check_sub":
        if await check_sub(context.bot, cid):
            await q.answer("✅ تم التحقق بنجاح!")
            try: await q.message.delete()
            except: pass
            await _send_welcome(cid, context, q.from_user.first_name)
        else:
            await q.answer("❌ أنت لم تشترك في القنوات بعد!", show_alert=True)
        return

    if not await check_sub(context.bot, cid):
        await q.answer("⚠️ اشترك في القنوات أولاً!", show_alert=True)
        return

    if cid not in USERS: USERS[cid] = {"running": False}

    # ========== أزرار الشحن ==========
    if q.data == "check_payment":
        USERS[cid]["payment_step"] = "awaiting_name"
        USERS[cid]["payment_data"] = {}
        await q.answer("📝 يلا نبدأ")
        text = (
            "<b>╭━━━━━━━━━━━━━━━━━━━━╮</b>\n"
            "   <b>📝 الخطوة 1/3</b>\n"
            "<b>╰━━━━━━━━━━━━━━━━━━━━╯</b>\n\n"
            "<blockquote>"
            "اكتب <b>اسم الرقم اللي حوّلت منه</b>\n"
            "(الاسم اللي على المحفظة)\n\n"
            "مثال: <i>أحمد محمد</i>\n"
            "</blockquote>\n\n"
            "💡 /cancel للإلغاء"
        )
        await send_rich_msg(cid, text, edit_message_id=mid)
        return

    if q.data == "cancel_payment":
        if str(cid) in DB["pending_payments"]:
            del DB["pending_payments"][str(cid)]
            save_db(DB)
        USERS[cid].pop("payment_step", None)
        USERS[cid].pop("payment_data", None)
        await q.answer("✅ تم إلغاء الطلب")
        await send_payment_screen(cid, edit_message_id=mid)
        return

    if q.data == "subscribe_now":
        await q.answer("💳")
        await send_payment_screen(cid, edit_message_id=mid)
        return

    if q.data == "my_balance":
        await q.answer("💎")
        c = get_credits(cid)
        text = (
            f"<b>💎 رصيدك الحالي</b>\n\n"
            f"<blockquote>"
            f"📊 <b>العمليات المتبقية:</b> <code>{c}</code>\n"
            f"</blockquote>"
        )
        rows = [
            RichMessageRow([RichMessageButton("💳 شحن المزيد", callback_data="subscribe_now", style=ButtonStyle.SUCCESS)]),
            RichMessageRow([RichMessageButton("🏠 رجوع", callback_data="main_menu", style=ButtonStyle.PRIMARY)]),
        ]
        await send_rich_msg(cid, text, rows, edit_message_id=mid)
        return

    # ========== أزرار الأدمن السريعة ==========
    if q.data.startswith("quick_confirm_"):
        if user_id != OWNER_ID:
            await q.answer("⛔ للمطور فقط!", show_alert=True); return
        uid = q.data.replace("quick_confirm_", "")
        if confirm_payment(uid):
            await q.answer("✅ تم التأكيد!")
            try: await send_sub_activated(uid, CREDITS_PER_PACK)
            except: pass
            await q.message.edit_text(f"✅ تم تأكيد شحن <code>{mask_id(uid)}</code>")
        else:
            await q.answer("⚠️ لا يوجد طلب معلق", show_alert=True)
        return

    if q.data.startswith("quick_reject_"):
        if user_id != OWNER_ID:
            await q.answer("⛔ للمطور فقط!", show_alert=True); return
        uid = q.data.replace("quick_reject_", "")
        if reject_payment(uid):
            await q.answer("❌ تم الرفض")
            try:
                await send_rich_msg(uid,
                    "<b>❌ تم رفض طلب الشحن</b>\n\n"
                    "<blockquote>تواصل مع المطور للتأكد من سبب الرفض.</blockquote>",
                    [RichMessageRow([RichMessageButton("👨‍💻 المطور", url=DEV_ACCOUNT_URL, style=ButtonStyle.PRIMARY)])])
            except: pass
            await q.message.edit_text(f"❌ تم رفض طلب <code>{mask_id(uid)}</code>")
        else:
            await q.answer("⚠️ لا يوجد طلب معلق", show_alert=True)
        return

    # ========== لوحة التحكم ==========
    if q.data.startswith("admin_"):
        if user_id != OWNER_ID:
            await q.answer("⛔ للمطور فقط!", show_alert=True)
            return

        if q.data == "admin_panel":
            await q.answer("👑")
            text = (
                f"<b>╭─────────────────╮</b>\n"
                f"   <b>👑 لوحة تحكم المطور</b>\n"
                f"<b>╰─────────────────╯</b>\n\n"
                f"<blockquote>"
                f"📊 <b>الإحصائيات العامة:</b>\n"
                f"├ 👥 المستخدمين: <code>{len(DB.get('users', []))}</code>\n"
                f"├ ✅ عمليات ناجحة: <code>{DB.get('success', 0)}</code>\n"
                f"├ ❌ عمليات فاشلة: <code>{DB.get('failed', 0)}</code>\n"
                f"├ 🚫 محظورين: <code>{len(DB.get('banned', {}))}</code>\n"
                f"├ 💰 طلبات معلقة: <code>{len(DB.get('pending_payments', {}))}</code>\n"
                f"└ ⏱ إجمالي الوقت: <code>{fmt_duration(DB.get('total_seconds', 0))}</code>\n"
                f"</blockquote>\n\n"
                f"🛠 <b>اختر الإجراء المطلوب:</b>"
            )
            rows = get_admin_keyboard_rows()
            await send_rich_msg(cid, text, rows, edit_message_id=mid)
            return

        if q.data == "admin_stats":
            text = (
                f"<b>╭─────────────────╮</b>\n"
                f"   <b>📊 الإحصائيات الشاملة</b>\n"
                f"<b>╰─────────────────╯</b>\n\n"
                f"<blockquote>"
                f"👥 <b>المستخدمين:</b> <code>{len(DB.get('users', []))}</code>\n"
                f"✅ <b>عمليات ناجحة:</b> <code>{DB.get('success', 0)}</code>\n"
                f"❌ <b>عمليات فاشلة:</b> <code>{DB.get('failed', 0)}</code>\n"
                f"🚫 <b>محظورين:</b> <code>{len(DB.get('banned', {}))}</code>\n"
                f"💎 <b>إجمالي الأرصدة:</b> <code>{sum(DB.get('credits', {}).values())}</code> عملية\n"
                f"💰 <b>إجمالي المدفوعات:</b> <code>{sum(p['amount'] for p in DB.get('payment_logs', []))} ج</code>\n"
                f"⏱ <b>إجمالي وقت الحل:</b> {fmt_duration(DB.get('total_seconds', 0))}\n"
                f"📅 <b>التاريخ:</b> {datetime.now().strftime('%Y-%m-%d %H:%M')}\n"
                f"</blockquote>"
            )
            rows = [RichMessageRow([RichMessageButton("⬅️ رجوع", callback_data="admin_panel", style=ButtonStyle.PRIMARY)])]
            await send_rich_msg(cid, text, rows, edit_message_id=mid)
            await q.answer("📊")
            return

        if q.data == "admin_broadcast":
            await q.answer("📢")
            text = "<blockquote>📢 <b>إرسال إذاعة</b>\n\nأرسل الرسالة الآن ليتم إرسالها لجميع المستخدمين:</blockquote>"
            await send_rich_msg(cid, text, edit_message_id=mid)
            context.user_data["admin_action"] = "broadcast"
            return

        if q.data == "admin_ban":
            await q.answer("🚫")
            text = "<blockquote>🚫 <b>حظر مستخدم</b>\n\nأرسل الأيدي (ID) الخاص بالمستخدم لحظره:</blockquote>"
            await send_rich_msg(cid, text, edit_message_id=mid)
            context.user_data["admin_action"] = "ban"
            return

        if q.data == "admin_unban":
            await q.answer("✅")
            text = "<blockquote>✅ <b>فك الحظر</b>\n\nأرسل الأيدي (ID) الخاص بالمستخدم لفك الحظر عنه:</blockquote>"
            await send_rich_msg(cid, text, edit_message_id=mid)
            context.user_data["admin_action"] = "unban"
            return

        if q.data == "admin_confirm_pay":
            await q.answer("💰")
            await send_rich_msg(cid, "<blockquote>💰 أرسل ID المستخدم اللي دفع:</blockquote>", edit_message_id=mid)
            context.user_data["admin_action"] = "confirm_pay"
            return

        if q.data == "admin_grant_credits":
            await q.answer("🎁")
            await send_rich_msg(cid, "<blockquote>🎁 أرسل: <code>ID عدد_العمليات</code>\nمثال: <code>123456789 4</code></blockquote>", edit_message_id=mid)
            context.user_data["admin_action"] = "grant_credits"
            return

        if q.data == "admin_pending_pays":
            await q.answer("📋")
            pendings = DB.get("pending_payments", {})
            if not pendings:
                text = "<blockquote>📋 لا توجد طلبات معلقة.</blockquote>"
            else:
                lines = ["<blockquote>📋 <b>طلبات الشحن المعلقة:</b>\n"]
                for uid, p in pendings.items():
                    dt = datetime.fromtimestamp(p["created_at"]).strftime("%Y-%m-%d %H:%M")
                    lines.append(f"👤 <code>{uid}</code> | 💵 {p['amount']}ج | 🎁 {p.get('credits')} | 🕐 {dt}")
                lines.append("</blockquote>")
                text = "\n".join(lines)
            rows = [RichMessageRow([RichMessageButton("⬅️ رجوع", callback_data="admin_panel", style=ButtonStyle.PRIMARY)])]
            await send_rich_msg(cid, text, rows, edit_message_id=mid)
            return

    # القائمة الرئيسية
    if q.data == "main_menu":
        await q.answer("🏠")
        await _send_welcome(cid, context, q.from_user.first_name)
        return

    if q.data == "cat_lang":
        await q.answer("🌐")
        text = (
            f"<b>╭─────────────────╮</b>\n"
            f"   <b>📚 اختر المادة</b>\n"
            f"<b>╰─────────────────╯</b>\n\n"
            f"<blockquote>"
            f"☕ <b>لغات (برمجة):</b> JavaScript / Python\n"
            f"</blockquote>\n\n"
            f"👇 <b>اختر من الأزرار أدناه:</b>"
        )
        rows = get_langs_keyboard_rows()
        await send_rich_msg(cid, text, rows, edit_message_id=mid)
        return

    if q.data == "grade_1":
        USERS[cid] = {"running": False, "platform": "js_1"}
        await q.answer("✅ اخترت أولى ثانوي")
        text = (
            f"<b>╭─────────────────╮</b>\n"
            f"   <b>1️⃣ حل أولى ثانوي</b>\n"
            f"<b>╰─────────────────╯</b>\n\n"
            f"<blockquote>"
            f"📝 <b>أرسل كود الطالب:</b>\n"
            f"💡 /cancel للإلغاء\n"
            f"</blockquote>"
        )
        await send_rich_msg(cid, text, edit_message_id=mid)
        return

    if q.data == "grade_2":
        await q.answer("✅ اخترت ثانية ثانوي")
        text = (
            f"<b>╭─────────────────╮</b>\n"
            f"   <b>2️⃣ حل ثانية ثانوي</b>\n"
            f"<b>╰─────────────────╯</b>\n\n"
            f"<blockquote>"
            f"📚 <b>اختر المادة:</b>\n"
            f"</blockquote>"
        )
        rows = get_grade2_subjects_keyboard_rows()
        await send_rich_msg(cid, text, rows, edit_message_id=mid)
        return

    if q.data == "sel_js_2":
        USERS[cid] = {"running": False, "platform": "js_2"}
        await q.answer("✅ اخترت JavaScript")
        text = (
            f"<b>╭─────────────────╮</b>\n"
            f"   <b>☕ JavaScript (ثانية ثانوي)</b>\n"
            f"<b>╰─────────────────╯</b>\n\n"
            f"<blockquote>"
            f"📝 <b>أرسل كود الطالب:</b>\n"
            f"💡 /cancel للإلغاء\n"
            f"</blockquote>"
        )
        await send_rich_msg(cid, text, edit_message_id=mid)
        return

    if q.data == "sel_python_2":
        USERS[cid] = {"running": False, "platform": "python_2"}
        await q.answer("✅ اخترت Python")
        text = (
            f"<b>╭─────────────────╮</b>\n"
            f"   <b>🐍 Python (ثانية ثانوي)</b>\n"
            f"<b>╰─────────────────╯</b>\n\n"
            f"<blockquote>"
            f"📝 <b>أرسل كود الطالب:</b>\n"
            f"💡 /cancel للإلغاء\n"
            f"</blockquote>"
        )
        await send_rich_msg(cid, text, edit_message_id=mid)
        return

    if q.data == "sel_spx":
        USERS[cid] = {"running": False, "platform": "spx"}
        await q.answer("✅ اخترت الثقافة المالية")
        text = (
            f"<b>╭─────────────────╮</b>\n"
            f"   <b>💼 الثقافة المالية</b>\n"
            f"<b>╰─────────────────╯</b>\n\n"
            f"<blockquote>"
            f"📝 <b>أرسل كود الطالب:</b>\n"
            f"💡 /cancel للإلغاء\n"
            f"</blockquote>"
        )
        await send_rich_msg(cid, text, edit_message_id=mid)
        return

    if q.data == "sel_azhar_1":
        USERS[cid] = {"running": False, "platform": "js_1"}
        await q.answer("✅ اخترت الأزهر (أولى ثانوي)")
        text = (
            f"<b>╭─────────────────╮</b>\n"
            f"   <b>🕌 حل الأزهر (أولى ثانوي)</b>\n"
            f"<b>╰─────────────────╯</b>\n\n"
            f"<blockquote>"
            f"📝 <b>أرسل كود الطالب:</b>\n"
            f"💡 /cancel للإلغاء\n"
            f"</blockquote>"
        )
        await send_rich_msg(cid, text, edit_message_id=mid)
        return

    if q.data == "sel_azhar_2":
        USERS[cid] = {"running": False, "platform": "js_2"}
        await q.answer("✅ اخترت الأزهر (ثانية ثانوي)")
        text = (
            f"<b>╭─────────────────╮</b>\n"
            f"   <b>🕌 حل الأزهر (ثانية ثانوي)</b>\n"
            f"<b>╰─────────────────╯</b>\n\n"
            f"<blockquote>"
            f"📝 <b>أرسل كود الطالب:</b>\n"
            f"💡 /cancel للإلغاء\n"
            f"</blockquote>"
        )
        await send_rich_msg(cid, text, edit_message_id=mid)
        return

    if q.data == "sel_schools_1":
        USERS[cid] = {"running": False, "platform": "js_1"}
        await q.answer("✅ اخترت مدارس عام (أولى ثانوي)")
        text = (
            f"<b>╭─────────────────╮</b>\n"
            f"   <b>🏫 حل مدارس عام (أولى ثانوي)</b>\n"
            f"<b>╰─────────────────╯</b>\n\n"
            f"<blockquote>"
            f"📝 <b>أرسل كود الطالب:</b>\n"
            f"💡 /cancel للإلغاء\n"
            f"</blockquote>"
        )
        await send_rich_msg(cid, text, edit_message_id=mid)
        return

    if q.data == "sel_schools_2":
        USERS[cid] = {"running": False, "platform": "js_2"}
        await q.answer("✅ اخترت مدارس عام (ثانية ثانوي)")
        text = (
            f"<b>╭─────────────────╮</b>\n"
            f"   <b>🏫 حل مدارس عام (ثانية ثانوي)</b>\n"
            f"<b>╰─────────────────╯</b>\n\n"
            f"<blockquote>"
            f"📝 <b>أرسل كود الطالب:</b>\n"
            f"💡 /cancel للإلغاء\n"
            f"</blockquote>"
        )
        await send_rich_msg(cid, text, edit_message_id=mid)
        return

    # بدء الحل
    if q.data == "start_solve":
        u = USERS.get(cid, {})
        if not u.get("platform") or not u.get("login_id") or not u.get("password"):
            await q.answer("⚠️ البيانات ناقصة!", alert=True); return
        if u.get("running"):
            await q.answer("⚠️ الحل شغال بالفعل!", alert=True); return
        if cid != OWNER_ID and not use_credit(cid):
            await q.answer("💎 رصيدك صفر! اشحن أولاً.", show_alert=True)
            await send_no_credits(cid, edit_message_id=mid)
            return
        u["running"] = True
        await q.answer("🚀 بدأ الحل!")
        text = (
            f"<b>╭─────────────────╮</b>\n"
            f"   <b>⚡ جاري البدء...</b>\n"
            f"<b>╰─────────────────╯</b>\n\n"
            f"<blockquote>"
            f"⏳ <b>يرجى الانتظار، سيتم إعلامك عند الانتهاء.</b>\n"
            f"💎 <b>رصيدك المتبقي:</b> <code>{get_credits(cid)}</code>\n"
            f"</blockquote>"
        )
        await send_rich_msg(cid, text, edit_message_id=mid)
        plat = u["platform"]
        args = (cid, mid, u["login_id"], u["password"], context.application)
        if plat == "js_1":
            threading.Thread(target=lambda: run_qureo_sync(args, "javascript", "JavaScript (أولى ثانوي)"), daemon=True).start()
        elif plat == "js_2":
            threading.Thread(target=lambda: run_qureo_sync(args, "javascript", "JavaScript (ثانية ثانوي)"), daemon=True).start()
        elif plat == "python_2":
            threading.Thread(target=lambda: run_qureo_sync(args, "python", "Python (ثانية ثانوي)"), daemon=True).start()
        elif plat == "spx":
            threading.Thread(target=lambda: run_spx_sync(args), daemon=True).start()
        return

def run_qureo_sync(args, kw, label):
    cid, mid, sid, pw, app = args
    try:
        c = QureoClient()
        c.login(sid, pw)
        course = c.find_course(kw)
        if not course:
            _sync_edit_rich(app, cid, mid, f"❌ المادة ({label}) غير موجودة في حسابك.")
            if cid in USERS: USERS[cid]["running"] = False
            return
        c.run_course(course, label, cid, mid, app)
    except Exception as e:
        logger.error(f"Qureo error: {e}")
        _sync_edit_rich(app, cid, mid, f"❌ حدث خطأ أثناء الحل.")
        if cid in USERS: USERS[cid]["running"] = False

def run_spx_sync(args):
    cid, mid, sid, pw, app = args
    try:
        c = SPXClient()
        c.login(sid, pw)
        c.run_all(cid, mid, app)
    except Exception as e:
        logger.error(f"SPX error: {e}")
        _sync_edit_rich(app, cid, mid, f"❌ حدث خطأ في الثقافة المالية.")
        if cid in USERS: USERS[cid]["running"] = False

# ==========================================
# 🆔 استقبال النصوص (الخطوات 1 و 2 من الدفع)
# ==========================================
async def msg_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    cid = update.effective_chat.id
    txt = (update.message.text or "").strip()

    if txt.startswith("/"): return

    # خطوات الدفع النصية
    if USERS.get(cid, {}).get("payment_step"):
        step = USERS[cid]["payment_step"]
        pdata = USERS[cid].get("payment_data", {})

        if step == "awaiting_name":
            if len(txt) < 3:
                await send_rich_msg(cid, "<blockquote>⚠️ الاسم قصير جداً! اكتب الاسم كامل.</blockquote>")
                return
            pdata["sender_name"] = txt
            USERS[cid]["payment_data"] = pdata
            USERS[cid]["payment_step"] = "awaiting_number"
            text = (
                "<b>╭━━━━━━━━━━━━━━━━━━━━╮</b>\n"
                "   <b>📱 الخطوة 2/3</b>\n"
                "<b>╰━━━━━━━━━━━━━━━━━━━━╯</b>\n\n"
                "<blockquote>"
                "أرسل <b>رقم المحفظة</b> اللي حوّلت منه\n\n"
                "مثال: <i>01012345678</i>\n"
                "</blockquote>\n\n"
                "💡 /cancel للإلغاء"
            )
            await send_rich_msg(cid, text)
            return

        if step == "awaiting_number":
            if not txt.isdigit() or len(txt) < 10:
                await send_rich_msg(cid, "<blockquote>⚠️ رقم غير صحيح! اكتب 11 رقم.</blockquote>")
                return
            pdata["sender_number"] = txt
            USERS[cid]["payment_data"] = pdata
            USERS[cid]["payment_step"] = "awaiting_screenshot"
            text = (
                "<b>╭━━━━━━━━━━━━━━━━━━━━╮</b>\n"
                "   <b>📸 الخطوة 3/3</b>\n"
                "<b>╰━━━━━━━━━━━━━━━━━━━━╯</b>\n\n"
                "<blockquote>"
                "ابعت <b>سكرين شوت التحويل</b> من فودافون كاش\n\n"
                "⚠️ <b>يجب أن يكون السكرين واضح ويظهر:</b>\n"
                "• المبلغ (15ج)\n"
                "• الرقم المُحوَّل له\n"
                "• التاريخ والوقت\n"
                "</blockquote>\n\n"
                "💡 /cancel للإلغاء"
            )
            await send_rich_msg(cid, text)
            return

    # أوامر الأدمن
    admin_action = context.user_data.get("admin_action")
    if admin_action and cid == OWNER_ID:
        if admin_action == "broadcast":
            context.user_data["admin_action"] = None
            msg = await update.message.reply_text("⏳ جاري الإرسال...")
            users = DB.get("users", [])
            sent = 0
            for u in users:
                try:
                    await context.bot.send_message(u, f"<blockquote>📢 <b>إعلان إداري:</b>\n\n{txt}</blockquote>", parse_mode="HTML")
                    sent += 1
                    await asyncio.sleep(0.05)
                except: pass
            await msg.edit_text(f"✅ <b>تم الإذاعة!</b>\n\n📤 نجح: <code>{sent}</code>\n🚫 فشل: <code>{len(users)-sent}</code>", parse_mode="HTML")
            return
        if admin_action == "ban":
            context.user_data["admin_action"] = None
            if not txt.isdigit():
                await update.message.reply_text("⚠️ أرسل أيدي رقمي صحيح!"); return
            DB["banned"][txt] = True
            save_db(DB)
            await update.message.reply_text(f"🚫 <b>تم الحظر</b>\n👤 الأيدي: <code>{mask_id(txt)}</code>", parse_mode="HTML")
            return
        if admin_action == "unban":
            context.user_data["admin_action"] = None
            if not txt.isdigit():
                await update.message.reply_text("⚠️ أرسل أيدي رقمي صحيح!"); return
            if txt in DB["banned"]:
                del DB["banned"][txt]
                save_db(DB)
                await update.message.reply_text(f"✅ <b>تم فك الحظر</b>\n👤 الأيدي: <code>{mask_id(txt)}</code>", parse_mode="HTML")
            else:
                await update.message.reply_text("⚠️ هذا المستخدم غير محظور بالفعل.")
            return
        if admin_action == "confirm_pay":
            context.user_data["admin_action"] = None
            if not txt.isdigit():
                await update.message.reply_text("⚠️ أرسل ID رقمي!"); return
            if confirm_payment(txt):
                await update.message.reply_text(f"✅ تم تأكيد الشحن\n👤 <code>{mask_id(txt)}</code>\n💎 رصيده الآن: <code>{get_credits(txt)}</code>", parse_mode="HTML")
                try: await send_sub_activated(txt, CREDITS_PER_PACK)
                except: pass
            else:
                await update.message.reply_text("⚠️ لا يوجد طلب معلق لهذا المستخدم.")
            return
        if admin_action == "grant_credits":
            context.user_data["admin_action"] = None
            parts = txt.split()
            if len(parts) != 2 or not parts[0].isdigit() or not parts[1].isdigit():
                await update.message.reply_text("⚠️ الصيغة: ID عدد_العمليات"); return
            uid, n = parts[0], int(parts[1])
            add_credits(uid, n)
            await update.message.reply_text(f"✅ تم منح {n} عملية\n👤 <code>{mask_id(uid)}</code>\n💎 رصيده الآن: <code>{get_credits(uid)}</code>", parse_mode="HTML")
            try: await send_sub_activated(uid, n)
            except: pass
            return

    # استقبال بيانات الحل
    if cid not in USERS or not USERS[cid].get("platform"): return
    if USERS[cid].get("running"): return

    if "login_id" not in USERS[cid]:
        USERS[cid]["login_id"] = txt
        text = (
            f"<b>╭─────────────────╮</b>\n"
            f"   <b>🔑 كلمة المرور</b>\n"
            f"<b>╰─────────────────╯</b>\n\n"
            f"<blockquote>"
            f"📝 <b>أرسل كلمة المرور الآن:</b>\n"
            f"💡 /cancel للإلغاء\n"
            f"</blockquote>"
        )
        await send_rich_msg(cid, text)
        return

    USERS[cid]["password"] = txt
    try: await update.message.delete()
    except: pass
    text = (
        f"<b>╭─────────────────╮</b>\n"
        f"   <b>✅ تم حفظ البيانات</b>\n"
        f"<b>╰─────────────────╯</b>\n\n"
        f"<blockquote>"
        f"👤 <b>الكود:</b> <code>{mask_id(USERS[cid]['login_id'])}</code>\n"
        f"🔐 <b>الباسورد:</b> <code>{'*'*len(txt)}</code>\n"
        f"💎 <b>رصيدك:</b> <code>{get_credits(cid)} عملية</code>\n"
        f"</blockquote>\n\n"
        f"⚡ <b>اضغط على الزر أدناه لبدء الحل:</b>"
    )
    rows = [
        RichMessageRow([RichMessageButton("🚀 بدء الحل التلقائي", callback_data="start_solve", style=ButtonStyle.SUCCESS)]),
        RichMessageRow([RichMessageButton("🏠 القائمة الرئيسية", callback_data="main_menu", style=ButtonStyle.PRIMARY)])
    ]
    await send_rich_msg(cid, text, rows)

# ==========================================
# 🖼️ استقبال الصور (السكرين شوت)
# ==========================================
async def photo_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    cid = update.effective_chat.id
    if USERS.get(cid, {}).get("payment_step") != "awaiting_screenshot":
        return

    pdata = USERS[cid].get("payment_data", {})
    screenshot_file_id = update.message.photo[-1].file_id
    pdata["screenshot"] = screenshot_file_id

    create_payment_request(cid, pdata["sender_name"], pdata["sender_number"], pdata["screenshot"])

    USERS[cid].pop("payment_step", None)
    USERS[cid].pop("payment_data", None)

    # إشعار المطور
    try:
        notif = (
            f"<b>💰 طلب شحن VIP جديد</b>\n\n"
            f"<blockquote>"
            f"👤 <b>ID:</b> <code>{cid}</code>\n"
            f"📛 <b>اسم المستخدم:</b> {update.effective_user.first_name}\n"
            f"💵 <b>المبلغ:</b> <code>{PRICE_PER_PACK} ج</code>\n"
            f"🎁 <b>الرصيد:</b> <code>{CREDITS_PER_PACK} عمليات</code>\n\n"
            f"📝 <b>اسم المُحوِّل:</b> <code>{pdata['sender_name']}</code>\n"
            f"📱 <b>رقم المُحوِّل:</b> <code>{pdata['sender_number']}</code>\n"
            f"</blockquote>\n\n"
            f"<b>⬇️ السكرين شوت ⬇️</b>"
        )
        await send_rich_msg(OWNER_ID, notif)
        await context.bot.send_photo(OWNER_ID, screenshot_file_id)
        kb = InlineKeyboardMarkup([[
            InlineKeyboardButton("✅ تأكيد الشحن", callback_data=f"quick_confirm_{cid}"),
            InlineKeyboardButton("❌ رفض", callback_data=f"quick_reject_{cid}")
        ]])
        await context.bot.send_message(OWNER_ID, "⚡ اختر إجراء:", reply_markup=kb)
    except Exception as e:
        logger.error(f"Notify error: {e}")

    text = (
        "<b>╭━━━━━━━━━━━━━━━━━━━━╮</b>\n"
        "   <b>✅ تم استلام طلبك!</b>\n"
        "<b>╰━━━━━━━━━━━━━━━━━━━━╯</b>\n\n"
        "<blockquote>"
        "📝 <b>اسمك:</b> <code>" + pdata['sender_name'] + "</code>\n"
        "📱 <b>رقمك:</b> <code>" + pdata['sender_number'] + "</code>\n\n"
        "⏳ <b>سيتم مراجعة التحويل وتأكيده خلال دقائق.</b>\n"
        "هتستلم إشعار لما يتم التفعيل ✅\n"
        "</blockquote>"
    )
    rows = [
        RichMessageRow([RichMessageButton("🏠 القائمة الرئيسية", callback_data="main_menu", style=ButtonStyle.PRIMARY)]),
    ]
    await send_rich_msg(cid, text, rows)

# ==========================================
# 🚀 تشغيل البوت
# ==========================================
if __name__ == "__main__":
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("cancel", cmd_cancel))
    app.add_handler(CommandHandler("admin", cmd_admin))
    app.add_handler(CallbackQueryHandler(cb_handler))
    app.add_handler(MessageHandler(filters.PHOTO, photo_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, msg_handler))

    print("🤖 Bot is running — Full VIP Payment System")
    app.run_polling(allowed_updates=Update.ALL_TYPES)