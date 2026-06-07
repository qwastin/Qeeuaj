import sys
import os
import re
import json
import time
import threading
import asyncio
import random
import hashlib
from datetime import datetime, timedelta
from collections import defaultdict
from typing import Optional, Any

# ============= ПРОВЕРКА ЗАВИСИМОСТЕЙ =============
def install_dependencies():
    try:
        import telebot
        import httpx
        import requests
        from bs4 import BeautifulSoup
    except ImportError:
        print("📦 Устанавливаю зависимости...")
        os.system("pip install pyTelegramBotAPI httpx requests beautifulsoup4")
        print("✅ Зависимости установлены!")

install_dependencies()

import telebot
from telebot import types
import httpx
import requests
from bs4 import BeautifulSoup

# ============= ТОКЕНЫ ИЗ ПЕРЕМЕННЫХ ОКРУЖЕНИЯ =============
# Для Bothost: добавьте эти переменные в настройках проекта
BOT_TOKEN = os.environ.get("BOT_TOKEN")
GROQ_API_KEY = os.environ.get("GROQ_API_KEY")
VK_TOKEN = os.environ.get("VK_TOKEN")
LEAKCHECK_KEY = os.environ.get("LEAKCHECK_KEY")
SMSC_LOGIN = os.environ.get("SMSC_LOGIN")
SMSC_PSW = os.environ.get("SMSC_PSW")
NUMLOOKUP_KEY = os.environ.get("NUMLOOKUP_KEY")
IPGEO_API_KEY = os.environ.get("IPGEO_API_KEY")
SHODAN_KEY = os.environ.get("SHODAN_KEY")
ABUSEIPDB_KEY = os.environ.get("ABUSEIPDB_KEY")
HUNTER_API_KEY = os.environ.get("HUNTER_API_KEY")
DEPSEARCH_TOKEN = os.environ.get("DEPSEARCH_TOKEN")
DEPSEARCH_BACKUP_TOKEN = os.environ.get("DEPSEARCH_BACKUP_TOKEN")
API_BASE = os.environ.get("API_BASE", "http://94.26.90.84:8000")
API_TOKEN = os.environ.get("API_TOKEN")
CRYVEN_KEY = os.environ.get("CRYVEN_KEY")
CRYVEN_BASE = os.environ.get("CRYVEN_BASE", "https://cryven.info")

# Проверка обязательного токена
if not BOT_TOKEN:
    print("❌ ОШИБКА: BOT_TOKEN не задан в переменных окружения!")
    print("Добавьте переменную BOT_TOKEN в настройках Bothost")
    sys.exit(1)

# ============= КОНФИГУРАЦИЯ =============
ADMIN_IDS = [8557521484, 6138292855, 5277564584]
OWNER_ID = 6138292855

CFG = {
    'DEPSEARCH_TOKEN': DEPSEARCH_TOKEN,
    'DEPSEARCH_BACKUP_TOKEN': DEPSEARCH_BACKUP_TOKEN,
    'API_BASE': API_BASE,
    'API_TOKEN': API_TOKEN,
    'SMSC_LOGIN': SMSC_LOGIN,
    'SMSC_PSW': SMSC_PSW,
    'NUMLOOKUP_KEY': NUMLOOKUP_KEY,
    'LEAKCHECK_KEY': LEAKCHECK_KEY,
    'SHODAN_KEY': SHODAN_KEY,
    'ABUSEIPDB_KEY': ABUSEIPDB_KEY,
    'VK_TOKEN': VK_TOKEN,
    'IPGEO_API_KEY': IPGEO_API_KEY,
    'HUNTER_API_KEY': HUNTER_API_KEY,
}

# ============= ДАННЫЕ ПОЛЬЗОВАТЕЛЕЙ =============
user_requests = defaultdict(list)
user_extra_requests = defaultdict(int)
user_request_history = defaultdict(list)
promocodes = {}
user_promo_used = defaultdict(list)
banned_users = set()
user_captcha = {}
ai_histories = {}
ai_sessions = set()
last_menu_msg = {}
pending_prompt_msg = {}

CAPTCHA_QUESTIONS = [
    {"q": "2 + 2 = ?", "a": "4"}, {"q": "5 - 3 = ?", "a": "2"},
    {"q": "3 * 3 = ?", "a": "9"}, {"q": "10 / 2 = ?", "a": "5"},
]

PRICES = {4: 15, 10: 30, 15: 40, 25: 50, 55: 85, 100: 150, "unlimited": 350}

# ============= ASYNC НАСТРОЙКИ =============
_loop = asyncio.new_event_loop()
_loop_thread = threading.Thread(target=_loop.run_forever, daemon=True)
_loop_thread.start()

def run_async(coro):
    future = asyncio.run_coroutine_threadsafe(coro, _loop)
    return future.result(timeout=90)

_client = None
_client_lock = asyncio.Lock()

async def get_client():
    global _client
    async with _client_lock:
        if _client is None or _client.is_closed:
            _client = httpx.AsyncClient(
                timeout=httpx.Timeout(30.0),
                limits=httpx.Limits(max_keepalive_connections=30),
                headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"},
                follow_redirects=True,
            )
    return _client

async def _get(url, headers=None):
    try:
        client = await get_client()
        return await client.get(url, headers=headers or {})
    except:
        return None

# ============= API ЗАПРОСЫ =============
async def query_local_db(endpoint, query):
    url = f"{API_BASE}/{endpoint}?token={API_TOKEN}&q={query}"
    for _ in range(3):
        try:
            r = await _get(url)
            if r and r.status_code == 200 and r.text and len(r.text.strip()) > 3:
                text = r.text.strip()
                if text.lower() not in ('null', '[]', '{}', 'false', 'none', '0'):
                    return text
        except:
            pass
        await asyncio.sleep(0.5)
    return None

async def query_depsearch(query):
    for token in [DEPSEARCH_TOKEN, DEPSEARCH_BACKUP_TOKEN]:
        try:
            r = await _get(f"https://api.depsearch.sbs/quest={query}&token={token}")
            if r and r.status_code == 200 and r.text and len(r.text.strip()) > 3:
                t = r.text.strip()
                if t.lower() not in ('null', '[]', '{}', 'false'):
                    return t
        except:
            pass
    return None

async def query_cryven(query):
    try:
        r = await _get(f"{CRYVEN_BASE}/api/search?search={query}&key={CRYVEN_KEY}")
        if r and r.status_code == 200:
            try:
                data = r.json()
                if data.get("success") and data.get("results_count", 0) > 0:
                    return data
            except:
                if r.text and len(r.text.strip()) > 3:
                    return r.text
    except:
        pass
    return None

async def check_smsc(phone):
    try:
        r = await _get(f"https://smsc.ru/sys/info.php?get_operator=1&login={SMSC_LOGIN}&psw={SMSC_PSW}&phone={phone}")
        return r.text.strip() if r and r.status_code == 200 else None
    except:
        return None

async def check_numlookup(phone):
    try:
        r = await _get(f"https://api.numlookupapi.com/v1/validate/{phone}?apikey={NUMLOOKUP_KEY}")
        if r and r.status_code == 200:
            try:
                return r.json()
            except:
                return r.text
    except:
        return None

async def check_leakcheck(query):
    try:
        r = await _get(f"https://leakcheck.net/api/public?key={LEAKCHECK_KEY}&check={query}")
        if r and r.status_code == 200:
            try:
                return r.json()
            except:
                return r.text
    except:
        return None

async def check_ipinfo(ip):
    try:
        r = await _get(f"https://ipinfo.io/{ip}/json")
        if r and r.status_code == 200:
            try:
                return r.json()
            except:
                return r.text
    except:
        return None

async def check_ipwhois(ip):
    try:
        r = await _get(f"https://ipwhois.app/json/{ip}")
        if r and r.status_code == 200:
            try:
                return r.json()
            except:
                return r.text
    except:
        return None

async def check_ipgeolocation(ip):
    try:
        r = await _get(f"https://api.ipgeolocation.io/ipgeo?apiKey={IPGEO_API_KEY}&ip={ip}")
        if r and r.status_code == 200:
            try:
                return r.json()
            except:
                return r.text
    except:
        return None

async def check_shodan(ip):
    try:
        r = await _get(f"https://api.shodan.io/shodan/host/{ip}?key={SHODAN_KEY}")
        if r and r.status_code == 200:
            try:
                return r.json()
            except:
                return r.text
    except:
        return None

async def check_abuseipdb(ip):
    try:
        r = await _get(f"https://api.abuseipdb.com/api/v2/check?ipAddress={ip}", headers={"Key": ABUSEIPDB_KEY})
        if r and r.status_code == 200:
            try:
                return r.json()
            except:
                return r.text
    except:
        return None

async def check_vk_official(user_id):
    try:
        r = await _get(f"https://api.vk.com/method/users.get?user_ids={user_id}&access_token={VK_TOKEN}&v=5.199&fields=first_name,last_name,bdate,city")
        if r and r.status_code == 200:
            try:
                data = r.json()
                if 'response' in data and data['response']:
                    return data['response'][0]
            except:
                pass
    except:
        pass
    return None

async def check_egrul(inn):
    try:
        r = await _get(f"https://egrul.itsoft.ru/{inn}.json")
        if r and r.status_code == 200:
            return r.text[:2000]
    except:
        pass
    return None

async def check_zvonili(phone):
    phone_url = phone[1:] if phone.startswith('7') else phone
    try:
        r = await _get(f"https://zvonili.com/phone/{phone_url}")
        if r and r.status_code == 200:
            try:
                soup = BeautifulSoup(r.text, 'html.parser')
                result = {}
                main_content = soup.find('div', class_='col-lg-9')
                if main_content:
                    full_text = main_content.get_text()
                    op = re.search(r'оператору\s+([^в]+?)\s+в', full_text)
                    if op:
                        result['operator'] = op.group(1).strip()
                    reg = re.search(r'регионе\s+([^\n]+)', full_text)
                    if reg:
                        result['region'] = reg.group(1).strip()
                return result if result else None
            except:
                return None
    except:
        pass
    return None

async def check_htmlweb_geo(phone):
    try:
        r = await _get(f"https://htmlweb.ru/geo/api.php?json&telcod={phone}")
        if r and r.status_code == 200:
            try:
                return r.json()
            except:
                return r.text
    except:
        return None

async def check_phone_reputation(phone):
    try:
        r = await _get(f"https://phone-reputation-api.com/check?number={phone}")
        if r and r.status_code == 200:
            try:
                return r.json()
            except:
                return r.text
    except:
        return None

async def check_proxynova(email):
    try:
        r = await _get(f"https://api.proxynova.com/comb?query={email}")
        if r and r.status_code == 200:
            try:
                return r.json()
            except:
                return r.text
    except:
        return None

async def check_cavalier(email):
    try:
        r = await _get(f"https://cavalier.hudsonrock.com/api/json/v2/osint-tools/search-by-email?email={email}")
        if r and r.status_code == 200:
            try:
                return r.json()
            except:
                return r.text
    except:
        return None

async def check_hunter_verify(email):
    try:
        r = await _get(f"https://api.hunter.io/v2/email-verifier?email={email}&api_key={HUNTER_API_KEY}")
        if r and r.status_code == 200:
            try:
                return r.json()
            except:
                return r.text
    except:
        return None

async def check_xposed(email):
    try:
        r = await _get(f"https://api.xposedornot.com/v1/check-email/{email}")
        if r and r.status_code == 200:
            try:
                return r.json()
            except:
                return r.text
    except:
        return None

async def check_freegeoip(ip):
    try:
        r = await _get(f"https://freegeoip.app/json/{ip}")
        if r and r.status_code == 200:
            try:
                return r.json()
            except:
                return r.text
    except:
        return None

async def check_ip2location(ip):
    try:
        r = await _get(f"https://api.ip2location.io/?key=965108E0429BB3E9329066D8D015564C&ip={ip}")
        if r and r.status_code == 200:
            try:
                return r.json()
            except:
                return r.text
    except:
        return None

async def check_ipbase(ip):
    try:
        r = await _get(f"https://api.ipbase.com/v1/json/{ip}")
        if r and r.status_code == 200:
            try:
                return r.json()
            except:
                return r.text
    except:
        return None

async def check_dbip(ip):
    try:
        r = await _get(f"https://api.db-ip.com/v2/free/{ip}")
        if r and r.status_code == 200:
            try:
                return r.json()
            except:
                return r.text
    except:
        return None

async def check_ipleak(ip):
    try:
        r = await _get(f"https://ipleak.net/json/{ip}")
        if r and r.status_code == 200:
            try:
                return r.json()
            except:
                return r.text
    except:
        return None

async def check_sypexgeo(ip):
    try:
        r = await _get(f"https://api.sypexgeo.net/json/{ip}")
        if r and r.status_code == 200:
            try:
                return r.json()
            except:
                return r.text
    except:
        return None

async def check_geoplugin(ip):
    try:
        r = await _get(f"http://www.geoplugin.net/json.gp?ip={ip}")
        if r and r.status_code == 200:
            try:
                return r.json()
            except:
                return r.text
    except:
        return None

# ============= ПОИСКОВЫЕ ФУНКЦИИ =============
def _clean_cryven(data):
    if not isinstance(data, dict):
        return str(data) if data else None
    result = {}
    fast = data.get("fast-result", {})
    if isinstance(fast, dict) and fast:
        result["Основное"] = {k: v for k, v in fast.items() if v not in (None, "", [], {})}
    full = data.get("full-result", {})
    if isinstance(full, dict):
        bases = full.get("Базы Данных", [])
        if isinstance(bases, list) and bases:
            result["Базы данных"] = bases[:50]
        base_info = full.get("Базовая информация", {})
        if isinstance(base_info, dict) and base_info:
            cleaned = {k: v for k, v in base_info.items() if v not in (None, "", [], {})}
            if cleaned:
                result["Базовая информация"] = cleaned
    providers = data.get("successful_providers", [])
    if providers:
        result["Источники"] = providers
    rc = data.get("results_count", 0)
    if rc:
        result["Результатов"] = rc
    if not result:
        return None
    return json.dumps(result, indent=2, ensure_ascii=False)

def _build_sections(labels, results):
    sections = []
    for label, data in zip(labels, results):
        if isinstance(data, Exception) or not data:
            continue
        if label in ("[BD API]", "[BD API SHERLOCK]") and isinstance(data, dict):
            text = _clean_cryven(data)
        else:
            text = data if isinstance(data, str) else json.dumps(data, indent=2, ensure_ascii=False)
        if text and len(text.strip()) > 2:
            sections.append((label, text))
    return sections

async def search_phone(phone):
    results = await asyncio.gather(
        query_cryven(phone), query_depsearch(phone), query_local_db("phone", phone),
        check_smsc(phone), check_numlookup(phone), check_leakcheck(phone),
        check_zvonili(phone), check_htmlweb_geo(phone), check_phone_reputation(phone),
        return_exceptions=True,
    )
    return _build_sections(["[BD API]", "[DEPSEARCH]", "[LOCAL DB]", "[SMSC]", "[NUMLOOKUP]",
         "[LEAKCHECK]", "[ZVONILI]", "[HTMLWEB GEO]", "[PHONE REPUTATION]"], results)

async def search_email(email):
    results = await asyncio.gather(
        query_cryven(email), query_depsearch(email), query_local_db("email", email),
        check_leakcheck(email), check_proxynova(email), check_cavalier(email),
        check_hunter_verify(email), check_xposed(email), return_exceptions=True,
    )
    return _build_sections(["[BD API]", "[DEPSEARCH]", "[LOCAL DB]", "[LEAKCHECK]", "[PROXYNOVA]",
         "[CAVALIER]", "[HUNTER]", "[XPOSED]"], results)

async def search_ip(ip):
    results = await asyncio.gather(
        query_cryven(ip), query_depsearch(ip), query_local_db("ip", ip),
        check_ipinfo(ip), check_ipwhois(ip), check_ipgeolocation(ip),
        check_freegeoip(ip), check_ip2location(ip), check_ipbase(ip),
        check_dbip(ip), check_ipleak(ip), check_sypexgeo(ip),
        check_geoplugin(ip), check_shodan(ip), check_abuseipdb(ip),
        return_exceptions=True,
    )
    return _build_sections(["[BD API]", "[DEPSEARCH]", "[LOCAL DB]", "[IPINFO]", "[IPWHOIS]",
         "[IPGEOLOCATION]", "[FREEGEOIP]", "[IP2LOCATION]", "[IPBASE]", "[DB-IP]",
         "[IPLEAK]", "[SYPEXGEO]", "[GEOPLUGIN]", "[SHODAN]", "[ABUSEIPDB]"], results)

async def search_vk(vk_id):
    results = await asyncio.gather(
        query_cryven(vk_id), query_depsearch(vk_id), query_local_db("vkid", vk_id),
        check_vk_official(vk_id), return_exceptions=True,
    )
    return _build_sections(["[BD API]", "[DEPSEARCH]", "[LOCAL DB]", "[VK OFFICIAL]"], results)

async def search_tg(tg_id):
    results = await asyncio.gather(
        query_cryven(tg_id), query_depsearch(tg_id), query_local_db("tgid", tg_id),
        return_exceptions=True,
    )
    return _build_sections(["[BD API]", "[DEPSEARCH]", "[LOCAL DB]"], results)

async def search_nick(nick):
    results = await asyncio.gather(
        query_cryven(nick), query_depsearch(nick), query_local_db("nick", nick),
        return_exceptions=True,
    )
    return _build_sections(["[BD API]", "[DEPSEARCH]", "[LOCAL DB]"], results)

async def search_egrul(inn):
    results = await asyncio.gather(
        query_cryven(inn), query_depsearch(inn), query_local_db("inn", inn),
        check_egrul(inn), return_exceptions=True,
    )
    return _build_sections(["[BD API]", "[DEPSEARCH]", "[LOCAL DB]", "[ЕГРЮЛ]"], results)

async def search_simple(endpoint, query):
    results = await asyncio.gather(
        query_cryven(query), query_depsearch(query), query_local_db(endpoint, query),
        return_exceptions=True,
    )
    return _build_sections(["[BD API]", "[DEPSEARCH]", "[LOCAL DB]"], results)

# ============= БОТ =============
bot = telebot.TeleBot(BOT_TOKEN)

def get_random_captcha():
    return random.choice(CAPTCHA_QUESTIONS)

def is_admin(user_id):
    return user_id in ADMIN_IDS or user_id == OWNER_ID

# ============= ФУНКЦИИ ДЛЯ ЗАПРОСОВ =============
def save_user_data():
    data = {
        "user_requests": {k: [d.isoformat() if hasattr(d, 'isoformat') else d for d in v] for k, v in dict(user_requests).items()},
        "user_extra_requests": dict(user_extra_requests),
        "user_request_history": dict(user_request_history),
        "promocodes": promocodes,
        "user_promo_used": dict(user_promo_used),
        "banned_users": list(banned_users)
    }
    try:
        with open("user_data.json", "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    except:
        pass

def load_user_data():
    global user_requests, user_extra_requests, user_request_history, promocodes, user_promo_used, banned_users
    try:
        if os.path.exists("user_data.json"):
            with open("user_data.json", "r", encoding="utf-8") as f:
                data = json.load(f)
                user_requests = defaultdict(list)
                for k, v in data.get("user_requests", {}).items():
                    for d in v:
                        try:
                            user_requests[int(k)].append(datetime.fromisoformat(d) if isinstance(d, str) else d)
                        except:
                            pass
                user_extra_requests = defaultdict(int, {int(k): v for k, v in data.get("user_extra_requests", {}).items()})
                user_request_history = defaultdict(list, {int(k): v for k, v in data.get("user_request_history", {}).items()})
                promocodes = data.get("promocodes", {})
                user_promo_used = defaultdict(list, {int(k): v for k, v in data.get("user_promo_used", {}).items()})
                banned_users = set(data.get("banned_users", []))
    except:
        pass

load_user_data()

def can_make_request(user_id):
    if user_id in banned_users:
        return False, "вы забанены"
    if is_admin(user_id):
        return True, "админ"
    today = datetime.now().date()
    if user_id in user_requests:
        user_requests[user_id] = [d for d in user_requests[user_id] if d == today]
    daily_used = len(user_requests[user_id])
    extra_total = user_extra_requests.get(user_id, 0)
    if extra_total == 999999:
        return True, "премиум"
    if extra_total > 0:
        return True, f"дополнительные (осталось {extra_total})"
    if daily_used >= 4:
        return False, "дневной лимит (4 в день)"
    return True, f"ежедневные (осталось {4 - daily_used})"

def use_request(user_id, query_type, query_value):
    if is_admin(user_id):
        user_request_history[user_id].append({"date": datetime.now().isoformat(), "query_type": query_type, "query_value": query_value, "used": "admin"})
        save_user_data()
        return True
    today = datetime.now().date()
    if user_id in user_requests:
        user_requests[user_id] = [d for d in user_requests[user_id] if d == today]
    extra_total = user_extra_requests.get(user_id, 0)
    if extra_total > 0 and extra_total != 999999:
        user_extra_requests[user_id] -= 1
        user_request_history[user_id].append({"date": datetime.now().isoformat(), "query_type": query_type, "query_value": query_value, "used": f"дополнительный (осталось {user_extra_requests[user_id]})"})
        save_user_data()
        return True
    if extra_total == 999999:
        user_request_history[user_id].append({"date": datetime.now().isoformat(), "query_type": query_type, "query_value": query_value, "used": "премиум (безлимит)"})
        save_user_data()
        return True
    if len(user_requests[user_id]) < 4:
        user_requests[user_id].append(today)
        user_request_history[user_id].append({"date": datetime.now().isoformat(), "query_type": query_type, "query_value": query_value, "used": f"ежедневный (осталось {3 - len(user_requests[user_id])})"})
        save_user_data()
        return True
    return False

def add_requests(user_id, amount):
    if amount == "unlimited":
        user_extra_requests[user_id] = 999999
    else:
        user_extra_requests[user_id] += amount
    save_user_data()

def remove_requests(user_id, amount):
    if amount == "all":
        user_extra_requests[user_id] = 0
    else:
        current = user_extra_requests.get(user_id, 0)
        user_extra_requests[user_id] = max(0, current - amount)
    save_user_data()

def create_promocode(code, requests_amount, max_uses, created_by):
    if code in promocodes:
        return False
    promocodes[code] = {
        "requests": requests_amount,
        "max_uses": max_uses,
        "used_by": [],
        "created_by": created_by,
        "created_at": datetime.now().isoformat(),
        "active": True
    }
    save_user_data()
    return True

def use_promocode(user_id, code):
    if code not in promocodes:
        return False, "Промокод не найден"
    
    promo = promocodes[code]
    if not promo.get("active", True):
        return False, "Промокод неактивен"
    
    if len(promo["used_by"]) >= promo["max_uses"]:
        return False, f"Промокод уже использован {promo['max_uses']} раз(а) и больше не действует"
    
    if user_id in promo["used_by"]:
        return False, "Вы уже использовали этот промокод"
    
    if promo["requests"] == "unlimited":
        add_requests(user_id, "unlimited")
    else:
        add_requests(user_id, promo["requests"])
    
    promo["used_by"].append(user_id)
    user_promo_used[user_id].append(code)
    save_user_data()
    
    remaining = promo["max_uses"] - len(promo["used_by"])
    return True, f"Активирован! +{promo['requests']} запросов. Осталось активаций: {remaining}"

def get_user_stats():
    stats = {}
    all_users = set(list(user_requests.keys()) + list(user_extra_requests.keys()) + list(user_request_history.keys()))
    for uid in all_users:
        today = datetime.now().date()
        daily_used = len([d for d in user_requests.get(uid, []) if d == today])
        extra_total = user_extra_requests.get(uid, 0)
        total_queries = len(user_request_history.get(uid, []))
        stats[uid] = {
            "daily_used": daily_used,
            "extra_total": extra_total if extra_total != 999999 else "∞",
            "total_queries": total_queries,
            "is_admin": uid in ADMIN_IDS,
            "is_owner": uid == OWNER_ID
        }
    return stats

def get_user_requests_left(user_id):
    if is_admin(user_id):
        return "безлимит"
    extra_total = user_extra_requests.get(user_id, 0)
    if extra_total == 999999:
        return "безлимит (премиум)"
    if extra_total > 0:
        return f"{extra_total} дополнительных"
    today = datetime.now().date()
    daily_used = len([d for d in user_requests.get(user_id, []) if d == today])
    return f"{4 - daily_used} / 4"

# ============= ФУНКЦИИ ДЛЯ ОЧИСТКИ =============
def clean_phone(phone):
    phone = re.sub(r'[\s\-\(\)\+]', '', phone)
    if phone.startswith('8') and len(phone) == 11:
        phone = '7' + phone[1:]
    if len(phone) == 10 and phone.startswith('9'):
        phone = '7' + phone
    return phone

def clean_ip(ip):
    return ip if re.match(r'^(\d{1,3}\.){3}\d{1,3}$', ip) else None

def clean_email(email):
    return email.lower() if re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', email) else None

# ============= ФУНКЦИИ ДЛЯ СТРУКТУРИРОВАНИЯ =============
def extract_fio_from_data(data):
    if not data:
        return None
    patterns = [r'"fio"\s*:\s*"([^"]+)"', r'"full_name"\s*:\s*"([^"]+)"', r'"name"\s*:\s*"([А-Яа-яЁё\s]{5,})"', r'"ФИО"\s*:\s*"([^"]+)"', r'([А-Я][а-я]+)\s+([А-Я][а-я]+)\s+([А-Я][а-я]+)']
    for pattern in patterns:
        matches = re.findall(pattern, str(data), re.IGNORECASE)
        for match in matches:
            if isinstance(match, tuple) and len(match) == 3:
                name = f"{match[0]} {match[1]} {match[2]}"
            else:
                name = match if isinstance(match, str) else match[0]
            name = re.sub(r'[^\w\sА-Яа-яЁё\-]', '', name).strip()
            if len(name) > 5 and len(name.split()) >= 2:
                return name
    return None

def extract_address_from_data(data):
    if not data:
        return None
    patterns = [r'"address"\s*:\s*"([^"]{10,})"', r'"адрес"\s*:\s*"([^"]{10,})"', r'"location"\s*:\s*"([^"]{10,})"', r'адрес[:\s]+([А-Яа-я0-9\.,\-\s\/]{10,})']
    for pattern in patterns:
        matches = re.findall(pattern, str(data), re.IGNORECASE)
        for match in matches:
            addr = re.sub(r'[\\n\\r\t]', ' ', match).strip()
            if len(addr) > 8:
                return addr
    return None

def format_section_html(data):
    lines = []
    def parse(obj, indent=0):
        prefix = "&nbsp;" * (indent * 2)
        if isinstance(obj, dict):
            for k, v in obj.items():
                if v is None or v == "" or v == [] or v == {}:
                    continue
                if isinstance(v, (dict, list)):
                    lines.append(f"{prefix}<b>{k}</b>:")
                    parse(v, indent + 1)
                else:
                    v_str = str(v)[:200]
                    lines.append(f"{prefix}<b>{k}</b>: {v_str}")
        elif isinstance(obj, list):
            for i, item in enumerate(obj[:20]):
                if isinstance(item, (dict, list)):
                    lines.append(f"{prefix}[{i+1}]")
                    parse(item, indent + 1)
                else:
                    if str(item).strip():
                        item_str = str(item)[:150]
                        lines.append(f"{prefix}{item_str}")
            if len(obj) > 20:
                lines.append(f"{prefix}... и ещё {len(obj)-20}")
        else:
            if str(obj).strip():
                lines.append(f"{prefix}{str(obj)[:300]}")
    if isinstance(data, str):
        try:
            parsed = json.loads(data)
            parse(parsed)
        except:
            for line in str(data).splitlines()[:100]:
                line = line.strip()
                if line and line not in ['{', '}', '[', ']']:
                    lines.append(line[:200])
    else:
        parse(data)
    return "<br>".join(lines) or "Данные не найдены"

# ============= ФУНКЦИЯ ДЛЯ ФОРМАТИРОВАНИЯ ОТВЕТА В TELEGRAM =============
def format_telegram_response(structured_data, counts):
    """Форматирует структурированные данные для отправки в Telegram"""
    text = "🔮 **INFO CLEARANCE — РЕЗУЛЬТАТ ПОИСКА** 🔮\n\n"
    
    # Общая сводка
    text += "📋 **ОБЩАЯ СВОДКА**\n"
    text += "┌─────────────────────────┐\n"
    
    if structured_data.get('fio'):
        fio = structured_data['fio'][0]
        count = counts.get(f'fio_{fio}', 0)
        text += f"│ 👤 ФИО: {fio}\n"
        text += f"│    (найдено {count} раз)\n"
    else:
        text += "│ 👤 ФИО: не найдено\n"
    
    if structured_data.get('phone'):
        phone = structured_data['phone'][0]
        count = counts.get(f'phone_{phone}', 0)
        text += f"│ 📞 ТЕЛЕФОН: {phone}\n"
        text += f"│    (найдено {count} раз)\n"
    else:
        text += "│ 📞 ТЕЛЕФОН: не найден\n"
    
    if structured_data.get('email'):
        email = structured_data['email'][0]
        count = counts.get(f'email_{email}', 0)
        text += f"│ 📧 EMAIL: {email}\n"
        text += f"│    (найдено {count} раз)\n"
    else:
        text += "│ 📧 EMAIL: не найден\n"
    
    if structured_data.get('passport'):
        passport = structured_data['passport'][0]
        count = counts.get(f'passport_{passport}', 0)
        text += f"│ 🛂 ПАСПОРТ: {passport}\n"
        text += f"│    (найдено {count} раз)\n"
    
    if structured_data.get('snils'):
        snils = structured_data['snils'][0]
        count = counts.get(f'snils_{snils}', 0)
        text += f"│ 🆔 СНИЛС: {snils}\n"
        text += f"│    (найдено {count} раз)\n"
    
    if structured_data.get('inn'):
        inn = structured_data['inn'][0]
        count = counts.get(f'inn_{inn}', 0)
        text += f"│ 🔢 ИНН: {inn}\n"
        text += f"│    (найдено {count} раз)\n"
    
    if structured_data.get('address'):
        addr = structured_data['address'][0]
        text += f"│ 📍 АДРЕС: {addr[:60]}\n"
    else:
        text += "│ 📍 АДРЕС: не найден\n"
    
    if structured_data.get('birthdate'):
        bdate = structured_data['birthdate'][0]
        text += f"│ 🎂 ДАТА РОЖДЕНИЯ: {bdate}\n"
    
    text += "└─────────────────────────┘\n\n"
    
    # Дополнительная информация
    if structured_data.get('banks'):
        text += "🏦 **БАНКИ**\n"
        for bank in structured_data['banks'][:5]:
            text += f"• {bank}\n"
        text += "\n"
    
    if structured_data.get('names_variants'):
        text += "📝 **ВОЗМОЖНЫЕ ИМЕНА**\n"
        for name in structured_data['names_variants'][:10]:
            text += f"• {name}\n"
        text += "\n"
    
    if structured_data.get('credit_card'):
        text += "💳 **БАНКОВСКИЕ КАРТЫ**\n"
        for card in structured_data['credit_card'][:3]:
            text += f"• {card}\n"
        text += "\n"
    
    text += f"📊 **СТАТИСТИКА:** найдено {sum(len(v) for v in structured_data.values())} полей\n"
    text += f"⏱️ {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
    text += "💰 Для покупки запросов — @thremorr"
    
    return text

def extract_all_data(data_str):
    """Извлекает все структурированные данные из текста"""
    result = {
        'fio': [], 'phone': [], 'address': [], 'inn': [], 'snils': [],
        'birthdate': [], 'passport': [], 'email': [], 'credit_card': [],
        'operator': [], 'region': [], 'vk_id': [], 'tg_id': [],
        'banks': [], 'profiles': [], 'names_variants': []
    }
    
    # ФИО (только 3 слова)
    fio_patterns = [
        r'"fio"\s*:\s*"([А-Яа-яЁё]+\s+[А-Яа-яЁё]+\s+[А-Яа-яЁё]+)"',
        r'"full_name"\s*:\s*"([А-Яа-яЁё]+\s+[А-Яа-яЁё]+\s+[А-Яа-яЁё]+)"',
        r'"name"\s*:\s*"([А-Яа-яЁё]+\s+[А-Яа-яЁё]+\s+[А-Яа-яЁё]+)"',
        r'"ФИО"\s*:\s*"([А-Яа-яЁё]+\s+[А-Яа-яЁё]+\s+[А-Яа-яЁё]+)"',
        r'ФИО[:\s]+([А-Яа-яЁё]+\s+[А-Яа-яЁё]+\s+[А-Яа-яЁё]+)',
        r'([А-Яа-яЁё]+)\s+([А-Яа-яЁё]+)\s+([А-Яа-яЁё]+)(?=[,\s]|$)',
    ]
    seen_fio = set()
    for pattern in fio_patterns:
        matches = re.findall(pattern, data_str, re.IGNORECASE | re.UNICODE)
        for match in matches:
            if isinstance(match, tuple) and len(match) == 3:
                name = f"{match[0].capitalize()} {match[1].capitalize()} {match[2].capitalize()}"
            elif isinstance(match, str):
                parts = match.strip().split()
                if len(parts) == 3:
                    name = f"{parts[0].capitalize()} {parts[1].capitalize()} {parts[2].capitalize()}"
                else:
                    continue
            else:
                continue
            valid = True
            for part in name.split():
                if len(part) < 2 or not re.match(r'^[А-Яа-яЁё]+$', part):
                    valid = False
                    break
            if valid and name not in seen_fio:
                seen_fio.add(name)
                result['fio'].append(name)
    
    # Телефоны
    phone_patterns = [
        r'"phone"\s*:\s*"([^"]+)"', r'"phone2"\s*:\s*"([^"]+)"', r'"phone3"\s*:\s*"([^"]+)"',
        r'(\+?7\d{10})', r'(\+?7[\s\-]?\d{3}[\s\-]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2})',
        r'8[\s\-]?(\d{3}[\s\-]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2})',
    ]
    seen_phones = set()
    for pattern in phone_patterns:
        matches = re.findall(pattern, data_str, re.IGNORECASE)
        for match in matches:
            phone = re.sub(r'[\s\-]', '', str(match))
            if phone.startswith('8'):
                phone = '+7' + phone[1:]
            elif phone.startswith('7') and len(phone) == 11:
                phone = '+' + phone
            elif len(phone) == 10:
                phone = '+7' + phone
            if phone not in seen_phones and len(phone) >= 11:
                seen_phones.add(phone)
                result['phone'].append(phone)
    
    # Адреса
    addr_patterns = [
        r'"address"\s*:\s*"([^"]{10,})"', r'"адрес"\s*:\s*"([^"]{10,})"', r'"location"\s*:\s*"([^"]{10,})"',
        r'адрес[:\s]+([А-Яа-я0-9\.,\-\s\/]{10,})', r'проживает[:\s]+([А-Яа-я0-9\.,\-\s\/]{10,})',
    ]
    seen_addrs = set()
    for pattern in addr_patterns:
        matches = re.findall(pattern, data_str, re.IGNORECASE)
        for match in matches:
            addr = re.sub(r'[\\n\\r\t]', ' ', match).strip()
            if len(addr) > 8 and addr not in seen_addrs:
                seen_addrs.add(addr)
                result['address'].append(addr[:200])
    
    # ИНН
    inn_patterns = [r'"inn"\s*:\s*"([^"]+)"', r'"ИНН"\s*:\s*"([^"]+)"', r'ИНН[:\s]+(\d{10,12})']
    seen_inn = set()
    for pattern in inn_patterns:
        matches = re.findall(pattern, data_str, re.IGNORECASE)
        for match in matches:
            inn = re.sub(r'[^\d]', '', str(match))
            if len(inn) in [10, 12] and inn not in seen_inn:
                seen_inn.add(inn)
                result['inn'].append(inn)
    
    # СНИЛС
    snils_patterns = [
        r'"snils"\s*:\s*"([^"]+)"', r'"СНИЛС"\s*:\s*"([^"]+)"',
        r'СНИЛС[:\s]+(\d{3}[\-\s]?\d{3}[\-\s]?\d{3}[\-\s]?\d{2})',
    ]
    seen_snils = set()
    for pattern in snils_patterns:
        matches = re.findall(pattern, data_str, re.IGNORECASE)
        for match in matches:
            snils = re.sub(r'[^\d]', '', str(match))
            if len(snils) == 11 and snils not in seen_snils:
                seen_snils.add(snils)
                result['snils'].append(snils)
    
    # Даты рождения
    date_patterns = [
        r'"bday"\s*:\s*"([^"]+)"', r'"birth_date"\s*:\s*"([^"]+)"', r'"dob"\s*:\s*"([^"]+)"',
        r'дата\s*рождения[:\s]+(\d{2}[.\-]\d{2}[.\-]\d{4})', r'(\d{2}[.\-]\d{2}[.\-]\d{4})',
    ]
    seen_dates = set()
    for pattern in date_patterns:
        matches = re.findall(pattern, data_str, re.IGNORECASE)
        for match in matches:
            if re.search(r'\d{2}[.\-]\d{2}[.\-]\d{4}', str(match)):
                date = re.sub(r'[^\d\.\-]', '', str(match))
                if date not in seen_dates:
                    seen_dates.add(date)
                    result['birthdate'].append(date)
    
    # Паспорта
    passport_patterns = [r'"passport"\s*:\s*"([^"]+)"', r'"паспорт"\s*:\s*"([^"]+)"', r'паспорт[:\s]+(\d{4}\s?\d{6})']
    seen_passports = set()
    for pattern in passport_patterns:
        matches = re.findall(pattern, data_str, re.IGNORECASE)
        for match in matches:
            passport = re.sub(r'[^\d]', '', str(match))
            if len(passport) == 10 and passport not in seen_passports:
                seen_passports.add(passport)
                result['passport'].append(passport)
    
    # Email
    email_patterns = [r'"email"\s*:\s*"([^"]+)"', r'([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})']
    seen_emails = set()
    for pattern in email_patterns:
        matches = re.findall(pattern, data_str, re.IGNORECASE)
        for match in matches:
            email = match.lower()
            if email not in seen_emails and '@' in email:
                seen_emails.add(email)
                result['email'].append(email)
    
    # Банковские карты
    card_patterns = [r'"credit_card"\s*:\s*"([^"]+)"', r'"card"\s*:\s*"([^"]+)"', r'(\d{4}[\-\s]?\d{4}[\-\s]?\d{4}[\-\s]?\d{4})']
    for pattern in card_patterns:
        matches = re.findall(pattern, data_str, re.IGNORECASE)
        for match in matches:
            card = re.sub(r'[^\d]', '', str(match))
            if len(card) == 16 and card not in result['credit_card']:
                result['credit_card'].append(card)
    
    # Банки
    bank_patterns = ['alfabank', 'альфа', 'sber', 'сбер', 'vtb', 'втб', 'promsvyaz', 'промсвязь', 'tinkoff', 'тинькофф', 'raiffeisen']
    data_lower = data_str.lower()
    for bank in bank_patterns:
        if bank in data_lower and bank not in result['banks']:
            result['banks'].append(bank.upper())
    
    # Имена (варианты)
    name_variants = re.findall(r'([А-Я][а-я]+(?:\s+[А-Я][а-я]+){0,2})', data_str)
    for name in name_variants[:30]:
        if len(name) > 3 and name not in result['names_variants'] and name not in result['fio']:
            result['names_variants'].append(name)
    
    # Очистка от дублей
    for key in result:
        result[key] = list(dict.fromkeys(result[key]))[:15]
    
    return result

def calculate_counts(data_str, structured_data):
    counts = {}
    for fio in structured_data.get('fio', []):
        counts[f'fio_{fio}'] = len(re.findall(re.escape(fio), data_str, re.IGNORECASE))
    for phone in structured_data.get('phone', []):
        counts[f'phone_{phone}'] = len(re.findall(re.escape(phone), data_str))
    for email in structured_data.get('email', []):
        counts[f'email_{email}'] = len(re.findall(re.escape(email), data_str, re.IGNORECASE))
    for passport in structured_data.get('passport', []):
        counts[f'passport_{passport}'] = len(re.findall(re.escape(passport), data_str))
    for snils in structured_data.get('snils', []):
        counts[f'snils_{snils}'] = len(re.findall(re.escape(snils), data_str))
    for inn in structured_data.get('inn', []):
        counts[f'inn_{inn}'] = len(re.findall(re.escape(inn), data_str))
    return counts

# ============= HTML ОТЧЕТ (ТОЛЬКО ИНФОРМАЦИЯ, БЕЗ ИСТОЧНИКОВ) =============
def create_html_report(title, sections, report_type, fio_info=None, address_info=None, additional_results=None):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    request_id = hashlib.md5(f"{title}{timestamp}".encode()).hexdigest()[:8]

    # Собираем ВСЕ данные из всех секций в одну строку
    all_data_str = ""
    for _, data in sections:
        all_data_str += str(data) + " "
    if additional_results:
        for _, data in additional_results:
            all_data_str += str(data) + " "
    
    # Извлекаем структурированные данные
    structured_data = extract_all_data(all_data_str)
    counts = calculate_counts(all_data_str, structured_data)
    
    # Формируем HTML только с информацией (без источников)
    info_sections = ""
    
    # ФИО
    if structured_data.get('fio'):
        info_sections += '<div class="info-block"><div class="info-title">👤 ФИО</div><div class="info-grid">'
        for fio in structured_data['fio'][:5]:
            count = counts.get(f'fio_{fio}', 0)
            info_sections += f'<div class="info-item" onclick="copyToClipboard(\'{fio}\')"><span class="info-value">{fio}</span><span class="info-count">×{count}</span></div>'
        info_sections += '</div></div>'
    
    # Телефоны
    if structured_data.get('phone'):
        info_sections += '<div class="info-block"><div class="info-title">📞 ТЕЛЕФОНЫ</div><div class="info-grid">'
        for phone in structured_data['phone'][:5]:
            count = counts.get(f'phone_{phone}', 0)
            info_sections += f'<div class="info-item" onclick="copyToClipboard(\'{phone}\')"><span class="info-value">{phone}</span><span class="info-count">×{count}</span></div>'
        info_sections += '</div></div>'
    
    # Email
    if structured_data.get('email'):
        info_sections += '<div class="info-block"><div class="info-title">📧 EMAIL</div><div class="info-grid">'
        for email in structured_data['email'][:5]:
            count = counts.get(f'email_{email}', 0)
            info_sections += f'<div class="info-item" onclick="copyToClipboard(\'{email}\')"><span class="info-value">{email}</span><span class="info-count">×{count}</span></div>'
        info_sections += '</div></div>'
    
    # Паспорта
    if structured_data.get('passport'):
        info_sections += '<div class="info-block"><div class="info-title">🛂 ПАСПОРТА</div><div class="info-grid">'
        for passport in structured_data['passport'][:3]:
            count = counts.get(f'passport_{passport}', 0)
            info_sections += f'<div class="info-item" onclick="copyToClipboard(\'{passport}\')"><span class="info-value">{passport}</span><span class="info-count">×{count}</span></div>'
        info_sections += '</div></div>'
    
    # СНИЛС
    if structured_data.get('snils'):
        info_sections += '<div class="info-block"><div class="info-title">🆔 СНИЛС</div><div class="info-grid">'
        for snils in structured_data['snils'][:3]:
            count = counts.get(f'snils_{snils}', 0)
            info_sections += f'<div class="info-item" onclick="copyToClipboard(\'{snils}\')"><span class="info-value">{snils}</span><span class="info-count">×{count}</span></div>'
        info_sections += '</div></div>'
    
    # ИНН
    if structured_data.get('inn'):
        info_sections += '<div class="info-block"><div class="info-title">🔢 ИНН</div><div class="info-grid">'
        for inn in structured_data['inn'][:3]:
            count = counts.get(f'inn_{inn}', 0)
            info_sections += f'<div class="info-item" onclick="copyToClipboard(\'{inn}\')"><span class="info-value">{inn}</span><span class="info-count">×{count}</span></div>'
        info_sections += '</div></div>'
    
    # Адреса
    if structured_data.get('address'):
        info_sections += '<div class="info-block"><div class="info-title">📍 АДРЕСА</div><div class="info-grid">'
        for addr in structured_data['address'][:3]:
            short_addr = addr[:80] + '...' if len(addr) > 80 else addr
            info_sections += f'<div class="info-item" onclick="copyToClipboard(\'{addr}\')"><span class="info-value">{short_addr}</span><span class="info-count">×1</span></div>'
        info_sections += '</div></div>'
    
    # Даты рождения
    if structured_data.get('birthdate'):
        info_sections += '<div class="info-block"><div class="info-title">🎂 ДАТЫ РОЖДЕНИЯ</div><div class="info-grid">'
        for bdate in structured_data['birthdate'][:3]:
            info_sections += f'<div class="info-item" onclick="copyToClipboard(\'{bdate}\')"><span class="info-value">{bdate}</span><span class="info-count">×1</span></div>'
        info_sections += '</div></div>'
    
    # Банки
    if structured_data.get('banks'):
        info_sections += '<div class="info-block"><div class="info-title">🏦 БАНКИ</div><div class="info-grid tags">'
        for bank in structured_data['banks'][:5]:
            info_sections += f'<span class="tag" onclick="copyToClipboard(\'{bank}\')">{bank}</span>'
        info_sections += '</div></div>'
    
    # Возможные имена
    if structured_data.get('names_variants'):
        info_sections += '<div class="info-block"><div class="info-title">📝 ВОЗМОЖНЫЕ ИМЕНА</div><div class="info-grid tags">'
        for name in structured_data['names_variants'][:15]:
            info_sections += f'<span class="tag" onclick="copyToClipboard(\'{name}\')">{name}</span>'
        info_sections += '</div></div>'
    
    # Банковские карты
    if structured_data.get('credit_card'):
        info_sections += '<div class="info-block"><div class="info-title">💳 БАНКОВСКИЕ КАРТЫ</div><div class="info-grid">'
        for card in structured_data['credit_card'][:3]:
            info_sections += f'<div class="info-item" onclick="copyToClipboard(\'{card}\')"><span class="info-value">{card}</span><span class="info-count">×1</span></div>'
        info_sections += '</div></div>'
    
    # Общая статистика
    total_fields = sum(len(v) for v in structured_data.values())
    
    html_template = f'''<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>⟡ INFO CLEARANCE ⟡ {title}</title>
<style>
    @import url('https://fonts.googleapis.com/css2?family=Share+Tech+Mono&display=swap');
    * {{ margin: 0; padding: 0; box-sizing: border-box; }}
    body {{
        background: linear-gradient(135deg, #0a0a0f 0%, #0d0b14 100%);
        color: #e2ddf5;
        font-family: 'Share Tech Mono', 'Courier New', monospace;
        font-size: 13px;
        line-height: 1.6;
        min-height: 100vh;
        padding: 24px 16px 48px;
        position: relative;
        overflow-x: hidden;
    }}
    #particle-canvas {{ position: fixed; top: 0; left: 0; width: 100%; height: 100%; pointer-events: none; z-index: 0; }}
    body::before {{
        content: '';
        position: fixed;
        top: 0;
        left: 0;
        width: 100%;
        height: 100%;
        background-image: repeating-linear-gradient(0deg, rgba(124,77,220,0.03) 0px, rgba(124,77,220,0.03) 1px, transparent 1px, transparent 50px);
        pointer-events: none;
        z-index: 0;
    }}
    .container {{ max-width: 1000px; margin: 0 auto; position: relative; z-index: 2; }}
    .header {{
        background: linear-gradient(135deg, rgba(15,10,25,0.95), rgba(10,8,18,0.95));
        backdrop-filter: blur(12px);
        border: 1px solid rgba(124,77,220,0.5);
        border-radius: 20px;
        padding: 28px 32px;
        margin-bottom: 32px;
        text-align: center;
    }}
    .neon-title {{ font-size: 34px; font-weight: 800; background: linear-gradient(135deg, #c4a5ff, #9b6eff, #7c4ddc, #c4a5ff); -webkit-background-clip: text; background-clip: text; color: transparent; animation: textGlow 2s ease-in-out infinite alternate; }}
    @keyframes textGlow {{ from {{ text-shadow: 0 0 15px rgba(176,132,245,0.3); }} to {{ text-shadow: 0 0 25px rgba(176,132,245,0.7); }} }}
    .subtitle {{ font-size: 10px; color: #7c4ddc; letter-spacing: 3px; margin-top: 8px; }}
    .query {{
        background: rgba(0,0,0,0.5);
        border: 1px solid #3d2d6e;
        border-radius: 12px;
        padding: 14px 22px;
        font-size: 14px;
        color: #c4a5ff;
        font-family: monospace;
        margin: 20px 0;
        text-align: center;
    }}
    .stats {{
        display: flex;
        justify-content: center;
        gap: 20px;
        margin-bottom: 32px;
        flex-wrap: wrap;
    }}
    .stat-card {{
        background: rgba(10,8,18,0.9);
        border: 1px solid #3d2d6e;
        border-radius: 14px;
        padding: 12px 24px;
        text-align: center;
        min-width: 100px;
    }}
    .stat-num {{ font-size: 32px; font-weight: 800; background: linear-gradient(135deg, #b084f5, #7c4ddc); -webkit-background-clip: text; background-clip: text; color: transparent; }}
    .stat-label {{ font-size: 9px; color: #9b90c8; text-transform: uppercase; margin-top: 5px; }}
    .info-block {{
        background: rgba(10,8,18,0.85);
        border: 1px solid #2a1f3a;
        border-radius: 16px;
        padding: 20px;
        margin-bottom: 20px;
        transition: all 0.3s;
    }}
    .info-block:hover {{ border-color: #7c4ddc; transform: translateX(5px); }}
    .info-title {{
        font-size: 16px;
        font-weight: 700;
        color: #c084fc;
        margin-bottom: 16px;
        padding-bottom: 8px;
        border-bottom: 1px solid #2a1f3a;
        display: flex;
        align-items: center;
        gap: 8px;
    }}
    .info-grid {{
        display: grid;
        grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
        gap: 12px;
    }}
    .info-grid.tags {{
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
    }}
    .info-item {{
        background: #0a0a0f;
        border-radius: 10px;
        padding: 10px 14px;
        display: flex;
        justify-content: space-between;
        align-items: center;
        cursor: pointer;
        transition: all 0.2s;
        border: 1px solid #1a1a2a;
    }}
    .info-item:hover {{
        background: #1a1a2a;
        border-color: #7c4ddc;
        transform: translateX(3px);
    }}
    .info-value {{ font-family: monospace; font-size: 12px; color: #c4a5ff; word-break: break-all; }}
    .info-count {{ font-size: 10px; color: #a855f7; }}
    .tag {{
        background: #1a1a2a;
        border-radius: 20px;
        padding: 6px 14px;
        font-size: 11px;
        cursor: pointer;
        transition: all 0.2s;
        border: 1px solid #2a1f3a;
        color: #c4a5ff;
    }}
    .tag:hover {{
        background: #2a2a3a;
        border-color: #7c4ddc;
        transform: translateY(-2px);
    }}
    .footer {{
        margin-top: 40px;
        padding-top: 20px;
        text-align: center;
        border-top: 1px solid #2a1f3a;
        font-size: 10px;
        color: #5c5280;
        display: flex;
        justify-content: space-between;
        flex-wrap: wrap;
    }}
    .toast {{
        position: fixed;
        bottom: 20px;
        right: 20px;
        background: #1a1a2a;
        border: 1px solid #a855f7;
        border-radius: 10px;
        padding: 10px 18px;
        font-size: 12px;
        color: #c084fc;
        z-index: 1000;
        animation: fadeOut 2s ease;
    }}
    @keyframes fadeOut {{
        0% {{ opacity: 1; }}
        70% {{ opacity: 1; }}
        100% {{ opacity: 0; visibility: hidden; }}
    }}
    @media (max-width: 700px) {{
        .header {{ padding: 20px; }}
        .neon-title {{ font-size: 24px; }}
        .info-grid {{ grid-template-columns: 1fr; }}
    }}
</style>
</head>
<body>
<canvas id="particle-canvas"></canvas>
<div class="container">
<div class="header">
<div class="neon-title">⟡ INFO CLEARANCE ⟡</div>
<div class="subtitle">OSINT INTELLIGENCE SYSTEM</div>
<div class="query">🔍 {title}</div>
<div class="stats">
<div class="stat-card"><div class="stat-num">{len([v for v in structured_data.values() if v])}</div><div class="stat-label">КАТЕГОРИЙ</div></div>
<div class="stat-card"><div class="stat-num">{total_fields}</div><div class="stat-label">НАЙДЕНО ПОЛЕЙ</div></div>
<div class="stat-card"><div class="stat-num">{timestamp.split()[1]}</div><div class="stat-label">ВРЕМЯ</div></div>
</div>
</div>
{info_sections if info_sections else '<div class="info-block" style="text-align:center; padding:40px;">🔍 СТРУКТУРИРОВАННЫЕ ДАННЫЕ НЕ ОБНАРУЖЕНЫ</div>'}
<div class="footer"><span>INFO CLEARANCE — НЕОНОВЫЙ ОТЧЁТ</span><span>#{request_id}</span><span>{timestamp}</span></div>
</div>
<script>
    function copyToClipboard(text) {{
        if (!text || text === '—') return;
        navigator.clipboard.writeText(text).then(() => {{
            showToast('✅ Скопировано: ' + text.slice(0, 50));
        }}).catch(() => {{
            const textarea = document.createElement('textarea');
            textarea.value = text;
            document.body.appendChild(textarea);
            textarea.select();
            document.execCommand('copy');
            document.body.removeChild(textarea);
            showToast('✅ Скопировано: ' + text.slice(0, 50));
        }});
    }}
    function showToast(message) {{
        const toast = document.createElement('div');
        toast.className = 'toast';
        toast.textContent = message;
        document.body.appendChild(toast);
        setTimeout(() => toast.remove(), 2000);
    }}
    (function() {{
        const canvas = document.getElementById('particle-canvas');
        const ctx = canvas.getContext('2d');
        let width, height, particles = [];
        function resizeCanvas() {{ width = window.innerWidth; height = window.innerHeight; canvas.width = width; canvas.height = height; }}
        class Particle {{
            constructor() {{
                this.x = Math.random() * width;
                this.y = Math.random() * height;
                this.size = Math.random() * 2 + 0.5;
                this.speedY = Math.random() * 0.5 + 0.1;
                this.speedX = (Math.random() - 0.5) * 0.2;
                this.opacity = Math.random() * 0.3 + 0.05;
                this.color = `rgba(124, 77, 220, ${{this.opacity}})`;
            }}
            update() {{
                this.x += this.speedX;
                this.y += this.speedY;
                if (this.y > height) {{ this.y = -5; this.x = Math.random() * width; }}
            }}
            draw() {{ ctx.beginPath(); ctx.arc(this.x, this.y, this.size, 0, Math.PI * 2); ctx.fillStyle = this.color; ctx.fill(); }}
        }}
        function initParticles() {{ particles = []; for (let i = 0; i < 120; i++) particles.push(new Particle()); }}
        function animate() {{ ctx.clearRect(0, 0, width, height); particles.forEach(p => {{ p.update(); p.draw(); }}); requestAnimationFrame(animate); }}
        window.addEventListener('resize', () => {{ resizeCanvas(); initParticles(); }});
        resizeCanvas(); initParticles(); animate();
    }})();
</script>
</body>
</html>'''
    return html_template

# ============= МЕНЮ =============
def get_main_menu(user_id):
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.row(types.InlineKeyboardButton("📱 ПРОБИВ", callback_data="probitie"), types.InlineKeyboardButton("🗄️ БАЗЫ ДАННЫХ", callback_data="search_bases"))
    markup.row(types.InlineKeyboardButton("🤖 AI ASSISTANT", callback_data="ai_assistant"), types.InlineKeyboardButton("👤 ПРОФИЛЬ", callback_data="profile"))
    markup.row(types.InlineKeyboardButton("💰 ЦЕНЫ / КУПИТЬ", callback_data="prices"), types.InlineKeyboardButton("🎟️ АКТИВИРОВАТЬ ПРОМОКОД", callback_data="activate_promo"))
    if is_admin(user_id):
        markup.row(types.InlineKeyboardButton("🛡️ АДМИН ПАНЕЛЬ", callback_data="admin_panel"))
    return markup

def get_admin_menu():
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.row(types.InlineKeyboardButton("➕ ВЫДАТЬ ЗАПРОСЫ", callback_data="admin_give"), types.InlineKeyboardButton("➖ ЗАБРАТЬ ЗАПРОСЫ", callback_data="admin_take"))
    markup.row(types.InlineKeyboardButton("🎟️ СОЗДАТЬ ПРОМОКОД", callback_data="admin_create_promo"), types.InlineKeyboardButton("📊 СТАТИСТИКА", callback_data="admin_stats"), types.InlineKeyboardButton("💰 ЦЕНЫ", callback_data="admin_prices"))
    markup.row(types.InlineKeyboardButton("🚫 БАН/РАЗБАН", callback_data="admin_ban"), types.InlineKeyboardButton("📋 СПИСОК ПОЛЬЗОВАТЕЛЕЙ", callback_data="admin_users"), types.InlineKeyboardButton("👤 ИНФО ПОЛЬЗОВАТЕЛЯ", callback_data="admin_user_info"))
    markup.row(types.InlineKeyboardButton("◀️ НАЗАД В ГЛАВНОЕ МЕНЮ", callback_data="back_main"))
    return markup

def get_probitie_menu():
    markup = types.InlineKeyboardMarkup(row_width=2)
    for text, cb in [("📧 ПОЧТА","email"),("✨ НИКНЕЙМ","nick"),("📞 НОМЕР","phone"),("🌐 IP","ip"),("🎯 VK ID","vk"),("📱 TG ID","tg"),("🔌 MAC","mac"),("◀️ НАЗАД","back_main")]:
        markup.row(types.InlineKeyboardButton(text, callback_data=cb))
    return markup

def get_search_bases_menu():
    markup = types.InlineKeyboardMarkup(row_width=2)
    for text, cb in [("🔢 ИНН","inn"),("🏢 ЕГРЮЛ","egrul"),("👤 ФИО","fio"),("🚗 АВТО","car"),("🆔 СНИЛС","snils"),("🏠 АДРЕС","address"),("🛂 ПАСПОРТ","passport"),("🔑 ПАРОЛЬ","password"),("◀️ НАЗАД","back_main")]:
        markup.row(types.InlineKeyboardButton(text, callback_data=cb))
    return markup

def send_banner_with_menu(chat_id, status=None, clear_ai=False):
    if clear_ai:
        ai_sessions.discard(chat_id)
        ai_histories.pop(chat_id, None)
    if status:
        bot.send_message(chat_id, status, parse_mode="HTML")
    if chat_id in last_menu_msg:
        try:
            bot.delete_message(chat_id, last_menu_msg[chat_id])
        except:
            pass
        del last_menu_msg[chat_id]
    m = bot.send_message(chat_id, "🔮 INFO CLEARANCE\nСТРУКТУРИРОВАННЫЙ OSINT", reply_markup=get_main_menu(chat_id))
    last_menu_msg[chat_id] = m.message_id

def send_admin_panel(chat_id):
    m = bot.send_message(chat_id, "🛡️ **АДМИН-ПАНЕЛЬ**\nВыберите действие:", parse_mode="Markdown", reply_markup=get_admin_menu())
    last_menu_msg[chat_id] = m.message_id

def _clear_pending_prompt(chat_id):
    if chat_id in pending_prompt_msg:
        try:
            bot.delete_message(chat_id, pending_prompt_msg[chat_id])
        except:
            pass
        del pending_prompt_msg[chat_id]

def _send_report(message, title_str, report_type, filename_prefix, sections, original_query=None):
    if not sections:
        bot.send_message(message.chat.id, "❌ ДАННЫЕ НЕ НАЙДЕНЫ")
        send_banner_with_menu(message.chat.id)
        return
    
    all_data = str(sections)
    fio = extract_fio_from_data(all_data)
    addr = extract_address_from_data(all_data)
    
    print(f"🔍 НАЙДЕНО ФИО: {fio}")
    print(f"🔍 НАЙДЕН АДРЕС: {addr}")
    
    extra = None
    if fio and report_type != "fio" and original_query != fio:
        bot.send_message(message.chat.id, f"🔍 НАЙДЕНО ФИО: {fio}\nВЫПОЛНЯЮ ДОПОЛНИТЕЛЬНЫЙ ПОИСК...")
        extra = run_async(search_simple("fio", fio))
    
    # Собираем все данные для структурированного вывода
    all_sections_data = list(sections)
    if extra:
        all_sections_data.extend(extra)
    
    # Извлекаем структурированные данные
    all_data_str = ""
    for _, data in all_sections_data:
        all_data_str += str(data) + " "
    
    structured_data = extract_all_data(all_data_str)
    counts = calculate_counts(all_data_str, structured_data)
    
    # Отправляем структурированное сообщение в Telegram (без источников)
    telegram_text = format_telegram_response(structured_data, counts)
    bot.send_message(message.chat.id, telegram_text, parse_mode="Markdown")
    
    # Создаём HTML отчёт (только информация, без источников)
    html = create_html_report(title_str, sections, report_type, fio, addr, extra)
    fname = f"report_{hashlib.md5(title_str.encode()).hexdigest()[:16]}.html"
    with open(fname, 'w', encoding='utf-8') as f:
        f.write(html)
    with open(fname, 'rb') as f:
        bot.send_document(message.chat.id, f, caption="🔮 INFO CLEARANCE — СТРУКТУРИРОВАННЫЙ ОТЧЁТ")
    os.remove(fname)
    
    send_banner_with_menu(message.chat.id, f"✅ ГОТОВО. ОСТАЛОСЬ ЗАПРОСОВ: {get_user_requests_left(message.from_user.id)}")

def _check_limit(message):
    uid = message.from_user.id
    can, reason = can_make_request(uid)
    if not can:
        bot.send_message(message.chat.id, f"❌ НЕВОЗМОЖНО СДЕЛАТЬ ЗАПРОС: {reason}")
        return False
    return True

def _run_thread(fn, *args):
    threading.Thread(target=fn, args=args, daemon=True).start()

# ============= ОБРАБОТЧИКИ =============
def process_phone(m):
    phone = clean_phone(m.text)
    if len(phone) < 10:
        return bot.send_message(m.chat.id, "❌ НЕВЕРНЫЙ ФОРМАТ НОМЕРА")
    if not _check_limit(m): return
    if not use_request(m.from_user.id, "phone", phone):
        bot.send_message(m.chat.id, "❌ НЕВОЗМОЖНО СДЕЛАТЬ ЗАПРОС")
        return
    bot.send_message(m.chat.id, f"🔍 ПОИСК: +{phone}...")
    _run_thread(lambda: _send_report(m, f"Phone: +{phone}", "phone", "phone", run_async(search_phone(phone)), phone))

def process_email(m):
    email = clean_email(m.text)
    if not email:
        return bot.send_message(m.chat.id, "❌ НЕВЕРНЫЙ EMAIL")
    if not _check_limit(m): return
    if not use_request(m.from_user.id, "email", email):
        bot.send_message(m.chat.id, "❌ НЕВОЗМОЖНО СДЕЛАТЬ ЗАПРОС")
        return
    bot.send_message(m.chat.id, f"🔍 ПОИСК: {email}...")
    _run_thread(lambda: _send_report(m, f"Email: {email}", "email", "email", run_async(search_email(email)), email))

def process_nick(m):
    nick = m.text.strip()
    if not nick:
        return bot.send_message(m.chat.id, "❌ ПУСТОЙ НИКНЕЙМ")
    if not _check_limit(m): return
    if not use_request(m.from_user.id, "nick", nick):
        bot.send_message(m.chat.id, "❌ НЕВОЗМОЖНО СДЕЛАТЬ ЗАПРОС")
        return
    bot.send_message(m.chat.id, f"🔍 ПОИСК: {nick}...")
    _run_thread(lambda: _send_report(m, f"Nick: {nick}", "nick", "nick", run_async(search_nick(nick)), nick))

def process_ip(m):
    ip = clean_ip(m.text.strip())
    if not ip:
        return bot.send_message(m.chat.id, "❌ НЕВЕРНЫЙ IP")
    if not _check_limit(m): return
    if not use_request(m.from_user.id, "ip", ip):
        bot.send_message(m.chat.id, "❌ НЕВОЗМОЖНО СДЕЛАТЬ ЗАПРОС")
        return
    bot.send_message(m.chat.id, f"🔍 ПОИСК: {ip}...")
    _run_thread(lambda: _send_report(m, f"IP: {ip}", "ip", "ip", run_async(search_ip(ip)), ip))

def process_vk(m):
    vk = m.text.strip()
    if not vk:
        return bot.send_message(m.chat.id, "❌ ПУСТОЙ VK ID")
    if not _check_limit(m): return
    if not use_request(m.from_user.id, "vk", vk):
        bot.send_message(m.chat.id, "❌ НЕВОЗМОЖНО СДЕЛАТЬ ЗАПРОС")
        return
    bot.send_message(m.chat.id, f"🔍 ПОИСК VK: {vk}...")
    _run_thread(lambda: _send_report(m, f"VK: {vk}", "vk", "vk", run_async(search_vk(vk)), vk))

def process_tg(m):
    tg = m.text.strip()
    if not tg:
        return bot.send_message(m.chat.id, "❌ ПУСТОЙ TG ID")
    if not _check_limit(m): return
    if not use_request(m.from_user.id, "tg", tg):
        bot.send_message(m.chat.id, "❌ НЕВОЗМОЖНО СДЕЛАТЬ ЗАПРОС")
        return
    bot.send_message(m.chat.id, f"🔍 ПОИСК TG: {tg}...")
    _run_thread(lambda: _send_report(m, f"TG: {tg}", "tg", "tg", run_async(search_tg(tg)), tg))

def process_mac(m):
    mac = m.text.strip()
    if not mac:
        return bot.send_message(m.chat.id, "❌ ПУСТОЙ MAC")
    if not _check_limit(m): return
    if not use_request(m.from_user.id, "mac", mac):
        bot.send_message(m.chat.id, "❌ НЕВОЗМОЖНО СДЕЛАТЬ ЗАПРОС")
        return
    bot.send_message(m.chat.id, f"🔍 ПОИСК MAC: {mac}...")
    try:
        r = requests.get(f'https://www.macvendorlookup.com/api/v2/{mac}', timeout=10)
        s = r.json()[0]
        res = f"ПРОИЗВОДИТЕЛЬ: {s.get('company','N/A')}\nСТРАНА: {s.get('country','N/A')}"
    except:
        res = "ДАННЫЕ НЕ НАЙДЕНЫ"
    _send_report(m, f"MAC: {mac}", "mac", "mac", [("[MACVENDORLOOKUP]", res)], mac)

def process_egrul(m):
    inn = m.text.strip()
    if not inn:
        return bot.send_message(m.chat.id, "❌ ПУСТОЙ ИНН")
    if not _check_limit(m): return
    if not use_request(m.from_user.id, "egrul", inn):
        bot.send_message(m.chat.id, "❌ НЕВОЗМОЖНО СДЕЛАТЬ ЗАПРОС")
        return
    bot.send_message(m.chat.id, f"🔍 ПОИСК ЕГРЮЛ: {inn}...")
    _run_thread(lambda: _send_report(m, f"EGRUL: {inn}", "egrul", "egrul", run_async(search_egrul(inn)), inn))

def simple_process(m, label, ep, title):
    q = m.text.strip()
    if not q:
        return bot.send_message(m.chat.id, "❌ ПУСТОЙ ЗАПРОС")
    if not _check_limit(m): return
    if not use_request(m.from_user.id, ep, q):
        bot.send_message(m.chat.id, "❌ НЕВОЗМОЖНО СДЕЛАТЬ ЗАПРОС")
        return
    bot.send_message(m.chat.id, f"🔍 ПОИСК {label}: {q}...")
    _run_thread(lambda: _send_report(m, f"{title}: {q}", ep, ep, run_async(search_simple(ep, q)), q))

def process_fio(m): simple_process(m, "ФИО", "fio", "FIO")
def process_car(m): simple_process(m, "АВТО", "car", "CAR")
def process_snils(m): simple_process(m, "СНИЛС", "snils", "SNILS")
def process_address(m): simple_process(m, "АДРЕСУ", "address", "ADDRESS")
def process_passport(m): simple_process(m, "ПАСПОРТУ", "passport", "PASSPORT")
def process_inn(m): simple_process(m, "ИНН", "inn", "INN")
def process_password(m): simple_process(m, "ПАРОЛЮ", "password", "PASSWORD")

# ============= АДМИН-ФУНКЦИИ =============
def process_give_requests(message):
    try:
        parts = message.text.strip().split()
        target_id = int(parts[0])
        amount = parts[1]
        if amount == "unlimited":
            add_requests(target_id, "unlimited")
            bot.send_message(message.chat.id, f"✅ ПОЛЬЗОВАТЕЛЮ {target_id} ВЫДАНЫ БЕСКОНЕЧНЫЕ ЗАПРОСЫ")
        else:
            amount_int = int(amount)
            add_requests(target_id, amount_int)
            bot.send_message(message.chat.id, f"✅ ПОЛЬЗОВАТЕЛЮ {target_id} ВЫДАНО {amount_int} ДОПОЛНИТЕЛЬНЫХ ЗАПРОСОВ")
    except:
        bot.send_message(message.chat.id, "❌ ОШИБКА. ИСПОЛЬЗУЙТЕ: ID КОЛИЧЕСТВО")

def process_take_requests(message):
    try:
        parts = message.text.strip().split()
        target_id = int(parts[0])
        amount = parts[1]
        if amount == "all":
            remove_requests(target_id, "all")
            bot.send_message(message.chat.id, f"✅ У ПОЛЬЗОВАТЕЛЯ {target_id} ЗАБРАНЫ ВСЕ ДОПОЛНИТЕЛЬНЫЕ ЗАПРОСЫ")
        else:
            amount_int = int(amount)
            remove_requests(target_id, amount_int)
            bot.send_message(message.chat.id, f"✅ У ПОЛЬЗОВАТЕЛЯ {target_id} ЗАБРАНО {amount_int} ДОПОЛНИТЕЛЬНЫХ ЗАПРОСОВ")
    except:
        bot.send_message(message.chat.id, "❌ ОШИБКА. ИСПОЛЬЗУЙТЕ: ID КОЛИЧЕСТВО")

def process_create_promo(message):
    try:
        parts = message.text.strip().split()
        code = parts[0].upper()
        amount = parts[1]
        max_uses = int(parts[2]) if len(parts) > 2 else 1
        requests_amount = "unlimited" if amount == "unlimited" else int(amount)
        if create_promocode(code, requests_amount, max_uses, message.from_user.id):
            bot.send_message(message.chat.id, f"✅ ПРОМОКОД СОЗДАН:\nКОД: `{code}`\nЗАПРОСОВ: {requests_amount}\nАКТИВАЦИЙ: {max_uses}", parse_mode="Markdown")
        else:
            bot.send_message(message.chat.id, "❌ ПРОМОКОД УЖЕ СУЩЕСТВУЕТ")
    except Exception as e:
        bot.send_message(message.chat.id, f"❌ ОШИБКА. ИСПОЛЬЗУЙТЕ: КОД ЗАПРОСЫ АКТИВАЦИИ\nПример: `PROMO2024 10 5`")

def process_activate_promo(message, user_id):
    code = message.text.strip().upper()
    success, msg = use_promocode(user_id, code)
    bot.send_message(message.chat.id, f"{'✅' if success else '❌'} {msg}")
    send_banner_with_menu(message.chat.id)

def process_ban_user(message):
    try:
        target_id = int(message.text.strip())
        if target_id in banned_users:
            banned_users.remove(target_id)
            bot.send_message(message.chat.id, f"✅ ПОЛЬЗОВАТЕЛЬ {target_id} РАЗБАНЕН")
        else:
            banned_users.add(target_id)
            bot.send_message(message.chat.id, f"✅ ПОЛЬЗОВАТЕЛЬ {target_id} ЗАБАНЕН")
        save_user_data()
    except:
        bot.send_message(message.chat.id, "❌ ОШИБКА. ВВЕДИТЕ ID")

def process_user_info(message):
    try:
        target_id = int(message.text.strip())
        stats = get_user_stats()
        if target_id in stats:
            s = stats[target_id]
            text = f"👤 **ПОЛЬЗОВАТЕЛЬ {target_id}**\n\n📊 ЕЖЕДНЕВНЫХ: {s['daily_used']}/4\n🎁 ДОПОЛНИТЕЛЬНЫХ: {s['extra_total']}\n📈 ВСЕГО ЗАПРОСОВ: {s['total_queries']}\n👑 АДМИН: {'ДА' if s['is_admin'] else 'НЕТ'}"
            bot.send_message(message.chat.id, text, parse_mode="Markdown")
        else:
            bot.send_message(message.chat.id, f"❌ ПОЛЬЗОВАТЕЛЬ {target_id} НЕ НАЙДЕН")
    except:
        bot.send_message(message.chat.id, "❌ ОШИБКА. ВВЕДИТЕ ID")

# ============= КОМАНДЫ =============
@bot.message_handler(commands=['start'])
def start(m):
    uid = m.from_user.id
    captcha = get_random_captcha()
    user_captcha[uid] = captcha["a"]
    bot.send_message(m.chat.id, f"🔮 INFO CLEARANCE\n\nДЛЯ ДОСТУПА РЕШИТЕ:\n<b>{captcha['q']}</b>", parse_mode="HTML")

@bot.message_handler(commands=['admin', 'ppnl'])
def admin_panel(m):
    uid = m.from_user.id
    if is_admin(uid):
        send_admin_panel(m.chat.id)
    else:
        bot.send_message(m.chat.id, "⛔ НЕТ ДОСТУПА")

@bot.message_handler(func=lambda m: m.from_user.id in user_captcha)
def captcha_check(m):
    uid = m.from_user.id
    if uid not in user_captcha: return
    if m.text.strip() == user_captcha[uid]:
        del user_captcha[uid]
        send_banner_with_menu(m.chat.id, "✅ ДОСТУП ПОЛУЧЕН")
    else:
        captcha = get_random_captcha()
        user_captcha[uid] = captcha["a"]
        bot.send_message(m.chat.id, f"❌ НЕВЕРНО! ПОПРОБУЙТЕ:\n<b>{captcha['q']}</b>", parse_mode="HTML")

@bot.message_handler(commands=['exit'])
def exit_cmd(m):
    uid = m.from_user.id
    if uid in ai_sessions:
        ai_sessions.discard(uid)
        ai_histories.pop(uid, None)
        send_banner_with_menu(m.chat.id, "🤖 AI СЕССИЯ ЗАВЕРШЕНА")
    else:
        bot.send_message(m.chat.id, "❌ НЕТ АКТИВНОЙ AI СЕССИИ")

# ============= AI =============
def process_ai(m):
    uid = m.from_user.id
    if uid not in ai_sessions: return
    text = m.text.strip()
    if text.lower() == '/exit':
        ai_sessions.discard(uid)
        ai_histories.pop(uid, None)
        return send_banner_with_menu(m.chat.id, "🤖 СЕССИЯ ЗАВЕРШЕНА")
    try:
        bot.delete_message(m.chat.id, m.message_id)
    except:
        pass
    wait = bot.send_message(m.chat.id, "💭 ...")
    def _do():
        try:
            import requests as req
            hist = ai_histories.get(uid, [{'role':'system','content':GROQ_SYSTEM}])
            hist.append({'role':'user','content':text})
            r = req.post(GROQ_API_URL, headers={'Authorization':f'Bearer {GROQ_API_KEY}'}, json={'model':GROQ_MODEL,'messages':hist[-10:],'temperature':0.7}, timeout=30)
            if r.status_code == 200:
                reply = r.json()['choices'][0]['message']['content']
                hist.append({'role':'assistant','content':reply})
                ai_histories[uid] = hist
            else:
                reply = f"ОШИБКА: {r.status_code}"
        except Exception as e:
            reply = f"ОШИБКА: {e}"
        try:
            bot.delete_message(m.chat.id, wait.message_id)
        except:
            pass
        for chunk in [reply[i:i+4000] for i in range(0, len(reply), 4000)]:
            bot.send_message(m.chat.id, chunk)
        if uid in ai_sessions:
            bot.register_next_step_handler(m, process_ai)
    _run_thread(_do)

# ============= CALLBACK =============
@bot.callback_query_handler(func=lambda c: True)
def callback(c):
    uid = c.from_user.id
    if uid in banned_users:
        return bot.answer_callback_query(c.id, "⛔ ВЫ ЗАБАНЕНЫ")
    if uid in user_captcha:
        return bot.answer_callback_query(c.id, "🔒 СНАЧАЛА ПРОЙДИТЕ КАПЧУ")
    data = c.data
    chat_id = c.message.chat.id
    if data == "back_main":
        try:
            bot.delete_message(chat_id, c.message.message_id)
        except:
            pass
        send_banner_with_menu(chat_id)
    elif data == "admin_panel" and is_admin(uid):
        try:
            bot.delete_message(chat_id, c.message.message_id)
        except:
            pass
        send_admin_panel(chat_id)
    elif data == "probitie":
        try:
            bot.delete_message(chat_id, c.message.message_id)
        except:
            pass
        m = bot.send_message(chat_id, "🔍 ВЫБЕРИТЕ ТИП:", reply_markup=get_probitie_menu())
        last_menu_msg[chat_id] = m.message_id
    elif data == "search_bases":
        try:
            bot.delete_message(chat_id, c.message.message_id)
        except:
            pass
        m = bot.send_message(chat_id, "🗄️ ВЫБЕРИТЕ ТИП:", reply_markup=get_search_bases_menu())
        last_menu_msg[chat_id] = m.message_id
    elif data == "profile":
        left = get_user_requests_left(uid)
        can, reason = can_make_request(uid)
        text = f"👤 **ПРОФИЛЬ {uid}**\n\n📊 СТАТУС: {reason.upper()}\n🎟️ ОСТАЛОСЬ: {left}\n📈 ВСЕГО: {len(user_request_history.get(uid, []))}\n\n💰 ПОКУПКА — @thremorr"
        try:
            bot.edit_message_text(text, chat_id, c.message.message_id, reply_markup=get_main_menu(uid), parse_mode="Markdown")
        except:
            bot.send_message(chat_id, text, reply_markup=get_main_menu(uid), parse_mode="Markdown")
    elif data == "ai_assistant":
        ai_sessions.add(uid)
        try:
            bot.delete_message(chat_id, c.message.message_id)
        except:
            pass
        bot.send_message(chat_id, "🧠 AI ASSISTANT АКТИВИРОВАН\nВОПРОСЫ СЮДА. /exit ДЛЯ ВЫХОДА")
        bot.register_next_step_handler(c.message, process_ai)
    elif data == "prices":
        text = "💰 **ЦЕНЫ НА ЗАПРОСЫ** 💰\n\n┌─────────────────────────┐\n│ 4 запроса      →   15 🌟   │\n│ 10 запросов    →   30 🌟   │\n│ 15 запросов    →   40 🌟   │\n│ 25 запросов    →   50 🌟   │\n│ 55 запросов    →   85 🌟   │\n│ 100 запросов   →   150 🌟  │\n│ Бесконечные    →   350 🌟  │\n└─────────────────────────┘\n\n✨ **ПОКУПКА:** @thremorr"
        try:
            bot.edit_message_text(text, chat_id, c.message.message_id, reply_markup=get_main_menu(uid), parse_mode="Markdown")
        except:
            bot.send_message(chat_id, text, reply_markup=get_main_menu(uid), parse_mode="Markdown")
    elif data == "activate_promo":
        msg = bot.send_message(chat_id, "🎟️ **ВВЕДИТЕ ПРОМОКОД:**", parse_mode="Markdown")
        pending_prompt_msg[chat_id] = msg.message_id
        bot.register_next_step_handler(msg, lambda m: process_activate_promo(m, uid))
    elif data == "admin_give" and is_admin(uid):
        msg = bot.send_message(chat_id, "➕ **ВЫДАТЬ ЗАПРОСЫ**\nВведите: ID КОЛИЧЕСТВО\nПример: `123456789 10`\nДля бесконечных: `123456789 unlimited`", parse_mode="Markdown")
        pending_prompt_msg[chat_id] = msg.message_id
        bot.register_next_step_handler(msg, process_give_requests)
    elif data == "admin_take" and is_admin(uid):
        msg = bot.send_message(chat_id, "➖ **ЗАБРАТЬ ЗАПРОСЫ**\nВведите: ID КОЛИЧЕСТВО\nПример: `123456789 10`\nДля всех: `123456789 all`", parse_mode="Markdown")
        pending_prompt_msg[chat_id] = msg.message_id
        bot.register_next_step_handler(msg, process_take_requests)
    elif data == "admin_create_promo" and is_admin(uid):
        msg = bot.send_message(chat_id, "🎟️ **СОЗДАТЬ ПРОМОКОД**\nВведите: КОД ЗАПРОСЫ АКТИВАЦИИ\nПример: `PROMO2024 10 5`\nДля бесконечных: `PROMO2024 unlimited 3`", parse_mode="Markdown")
        pending_prompt_msg[chat_id] = msg.message_id
        bot.register_next_step_handler(msg, process_create_promo)
    elif data == "admin_stats" and is_admin(uid):
        stats = get_user_stats()
        total_users = len(stats)
        total_queries = sum(s['total_queries'] for s in stats.values())
        active_today = sum(1 for s in stats.values() if s['daily_used'] > 0)
        text = f"📊 **СТАТИСТИКА**\n\n👥 ПОЛЬЗОВАТЕЛЕЙ: {total_users}\n📈 ЗАПРОСОВ: {total_queries}\n⭐ АКТИВНЫХ СЕГОДНЯ: {active_today}"
        try:
            bot.edit_message_text(text, chat_id, c.message.message_id, reply_markup=get_admin_menu(), parse_mode="Markdown")
        except:
            bot.send_message(chat_id, text, reply_markup=get_admin_menu(), parse_mode="Markdown")
    elif data == "admin_prices" and is_admin(uid):
        text = "💰 **ЦЕНЫ НА ЗАПРОСЫ**\n\n4 → 15🌟\n10 → 30🌟\n15 → 40🌟\n25 → 50🌟\n55 → 85🌟\n100 → 150🌟\nБесконечные → 350🌟"
        try:
            bot.edit_message_text(text, chat_id, c.message.message_id, reply_markup=get_admin_menu(), parse_mode="Markdown")
        except:
            bot.send_message(chat_id, text, reply_markup=get_admin_menu(), parse_mode="Markdown")
    elif data == "admin_ban" and is_admin(uid):
        msg = bot.send_message(chat_id, "🚫 **БАН/РАЗБАН**\nВведите ID:", parse_mode="Markdown")
        pending_prompt_msg[chat_id] = msg.message_id
        bot.register_next_step_handler(msg, process_ban_user)
    elif data == "admin_users" and is_admin(uid):
        stats = get_user_stats()
        sorted_users = sorted(stats.items(), key=lambda x: x[1]['total_queries'], reverse=True)
        text = "📋 **СПИСОК ПОЛЬЗОВАТЕЛЕЙ**\n\n"
        for uid_user, s in sorted_users[:30]:
            text += f"`{uid_user}` — {s['total_queries']} запросов\n"
        if len(sorted_users) > 30:
            text += f"\n... и ещё {len(sorted_users)-30}"
        bot.send_message(chat_id, text, reply_markup=get_admin_menu(), parse_mode="Markdown")
    elif data == "admin_user_info" and is_admin(uid):
        msg = bot.send_message(chat_id, "👤 **ИНФО ПОЛЬЗОВАТЕЛЯ**\nВведите ID:", parse_mode="Markdown")
        pending_prompt_msg[chat_id] = msg.message_id
        bot.register_next_step_handler(msg, process_user_info)
    elif data in ["email","nick","phone","ip","vk","tg","mac","inn","egrul","fio","car","snils","address","passport","password"]:
        prompts = {"email":"📧 EMAIL:","nick":"✨ НИКНЕЙМ:","phone":"📞 НОМЕР:","ip":"🌐 IP:","vk":"🎯 VK ID:","tg":"📱 TG ID:","mac":"🔌 MAC:","inn":"🔢 ИНН:","egrul":"🏢 ИНН ДЛЯ ЕГРЮЛ:","fio":"👤 ФИО:","car":"🚗 НОМЕР АВТО:","snils":"🆔 СНИЛС:","address":"🏠 АДРЕС:","passport":"🛂 ПАСПОРТ:","password":"🔑 ПАРОЛЬ:"}
        handlers = {"email":process_email,"nick":process_nick,"phone":process_phone,"ip":process_ip,"vk":process_vk,"tg":process_tg,"mac":process_mac,"inn":process_inn,"egrul":process_egrul,"fio":process_fio,"car":process_car,"snils":process_snils,"address":process_address,"passport":process_passport,"password":process_password}
        msg = bot.send_message(chat_id, prompts[data])
        pending_prompt_msg[chat_id] = msg.message_id
        bot.register_next_step_handler(msg, handlers[data])
    bot.answer_callback_query(c.id)

# ============= ЗАПУСК =============
if __name__ == "__main__":
    print("🚀 INFO CLEARANCE БОТ ЗАПУЩЕН")
    print("👑 АДМИНЫ:", ADMIN_IDS)
    print("⭐ ВЛАДЕЛЕЦ:", OWNER_ID)
    print("✅ ТОКЕНЫ БЕРУТСЯ ИЗ ПЕРЕМЕННЫХ ОКРУЖЕНИЯ")
    print("📊 В ОТВЕТЕ ТОЛЬКО СТРУКТУРИРОВАННАЯ ИНФОРМАЦИЯ (БЕЗ ИСТОЧНИКОВ)")
    try:
        bot.remove_webhook()
    except:
        pass
    while True:
        try:
            bot.infinity_polling(timeout=30, allowed_updates=["message", "callback_query"])
            break
        except Exception as e:
            print(f"ОШИБКА: {e}")
            time.sleep(5)