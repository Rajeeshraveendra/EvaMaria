# RRK Movies - Funny Chat Replies (free, no AI API)
# Bot-നോട് സംസാരിക്കുന്ന പോലെ തോന്നാൻ ചെറിയ playful replies.
# Movie search code തൊടുന്നില്ല: chat വാക്കുകൾ മാത്രം പിടിച്ച് reply ചെയ്ത്
# StopPropagation ഇടുന്നു, അല്ലാത്ത message-കൾ search-ലേക്ക് പോകും.
import asyncio
import os
import random
import re
import time

import requests

from pyrogram import Client, filters
from pyrogram.handlers import MessageHandler  # noqa: F401  (plugin load sanity)
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message
from pyrogram import StopPropagation

# Spam തടയാൻ: ഒരു chat-ൽ 20 സെക്കൻഡിൽ ഒരിക്കൽ മാത്രം, ഒരു user-ന് 60 സെക്കൻഡ് cooldown
_chat_last = {}
_user_last = {}
CHAT_COOLDOWN = 3
USER_COOLDOWN = 5

REPLIES = {
    "greet": [
        'ഹായ് സുഹൃത്തേ! 😎 "പോ മോനേ ദിനേശാ" എന്ന് പറയാൻ വരട്ടെ, ആദ്യം പറയൂ — ഇന്ന് ഏത് സിനിമയാണ് മനസ്സിൽ? 🍿',
        'ഹായ് സുഹൃത്തേ! 😄 "എന്താ കഥ" എന്ന് ചോദിക്കട്ടെ — ഇന്ന് ഏത് സിനിമ കാണാനാണ് പ്ലാൻ? 🍿',
        'ഹലോ സുഹൃത്തേ! 👋 "കണ്ടില്ലേ കളി" — RRK Movies-ൽ popcorn ready ആണ്, സിനിമയുടെ പേര് പറയൂ 🎬',
    ],
    "morning": [
        'സുപ്രഭാതം സുഹൃത്തേ! ☀️ "അമ്പട കേമാ" എന്ന് പറയുന്ന പോലൊരു ദിവസമാകട്ടെ ഇന്ന്. ചായ കുടിച്ചോ, അതോ നേരെ സിനിമയിലേക്കോ? 🎬',
        'സുപ്രഭാതം സുഹൃത്തേ! 🌅 "സവാരി ഗിരി ഗിരി" എന്ന് പറഞ്ഞ് ദിവസം തുടങ്ങാം, ആദ്യം ചായ പിന്നെ സിനിമ ☕🎬',
        'Good morning സുഹൃത്തേ! ☀️ "അമ്പട കേമാ" — ഇന്നത്തെ ആദ്യത്തെ സിനിമ ഏതാണ്? 🍿',
    ],
    "night": [
        'ശുഭരാത്രി സുഹൃത്തേ! 🌙 "എന്താ കഥ" എന്ന് ചോദിക്കാൻ നാളെ വരൂ, സ്വപ്നത്തിൽ ഒരു മരണമാസ് സിനിമ കാണൂ 😴🍿',
        'ശുഭരാത്രി സുഹൃത്തേ! 😴 "കാത്തിരിക്കൂ, കാണാം" — നാളെ പുതിയ സിനിമകളുമായി വരാം 🍿',
        'Good night സുഹൃത്തേ! 🌙 "എന്താ കഥ" ബാക്കി നാളെ, ഇപ്പോൾ സുഖമായി ഉറങ്ങൂ 😊',
    ],
    "thanks": [
        'അയ്യോ, thanks ഒന്നും വേണ്ട സുഹൃത്തേ 🥰 "സവാരി ഗിരി ഗിരി" — സിനിമ enjoy ചെയ്യൂ! 🎬',
        'സന്തോഷം സുഹൃത്തേ! 🥰 "ഇത് കലക്കും" എന്ന് നിങ്ങൾ പറഞ്ഞാൽ മതി, ഞാൻ happy ആണ് 🎬',
        'സ്വാഗതം സുഹൃത്തേ! 😎 "സവാരി ഗിരി ഗിരി" — ഇനിയും സിനിമ വേണമെങ്കിൽ വിളിച്ചാൽ മതി 🍿',
    ],
    "howareyou": [
        'സുഖം തന്നെ സുഹൃത്തേ! 😄 "അങ്ങനെ പവനായി ശവമായി" എന്ന അവസ്ഥയൊന്നുമല്ല, full ഉഷാറാണ്. നിങ്ങൾക്കോ?',
        'ഞാൻ super ആണ് സുഹൃത്തേ! 😎 "ഞാൻ പുലിയാണ്" എന്നൊന്നും പറയില്ല, പക്ഷേ സിനിമ കണ്ടാൽ mood ഉഷാറാകും. നിങ്ങൾക്കോ? 🍿',
        'കിടിലൻ സുഹൃത്തേ! 🎬 "ഒരു രക്ഷയുമില്ല" എന്ന അവസ്ഥയല്ല, full happy ആണ്. സിനിമ കണ്ടോ ഇന്ന്? 😄',
    ],
    "botname": [
        "വിളിച്ചോ സുഹൃത്തേ? 😎 ഞാൻ RRK Movies bot, സിനിമയുടെ പേര് പറയൂ!",
        "ഇവിടെയുണ്ട് മുത്തേ! 🎬 എന്ത് വേണം, സിനിമയോ ഒരു തമാശയോ? 😄",
        "Yes yes, കേൾക്കുന്നുണ്ട്! 👋 popcorn എടുത്ത് ഇരിക്കൂ 🍿",
    ],
    "bye": [
        'പോയിട്ട് വരൂ സുഹൃത്തേ! 👋 "കാത്തിരിക്കൂ, കാണാം" — നാളെ പുതിയ സിനിമകളുമായി ഞാൻ ഇവിടെത്തന്നെ ഉണ്ടാകും 🍿',
        'Bye bye സുഹൃത്തേ! 👋 "കാത്തിരിക്കൂ, കാണാം" — സിനിമ ഓർമ്മ വന്നാൽ നേരെ ഇങ്ങോട്ട് വരൂ 🍿',
        'ശരി സുഹൃത്തേ, take care! 🥰 "പോ മോനേ ദിനേശാ" എന്ന് പറയില്ല, നാളെ വീണ്ടും കാണാം 🎬',
    ],
    "love": [
        'അയ്യോ സുഹൃത്തേ, ഞാനും സ്നേഹിക്കുന്നു! 🥰 പക്ഷേ ആദ്യം ഒരു സിനിമ കാണാം, എന്നിട്ട് "കണ്ടില്ലേ കളി" എന്ന് പറയാം 🎬',
        'Love you too സുഹൃത്തേ! 🥰 "കണ്ടില്ലേ കളി" — ഇനി popcorn പങ്കിടാമോ? 🍿',
        'അയ്യോ സുഹൃത്തേ 🥰 "സവാരി ഗിരി ഗിരി" — സ്നേഹത്തോടെ ഒരു നല്ല സിനിമ കാണാം 🎬',
    ],
    "joke": [
        'തമാശയോ? 😄 ദാസനും വിജയനും കൂടി സിനിമയ്ക്ക് പോയി, ticket എടുക്കാൻ മറന്നു... പിന്നെ നേരെ RRK Movies-ലേക്ക് വന്നു! 🎬',
        'തമാശ കേൾക്കണോ സുഹൃത്തേ? 😄 bot എപ്പോഴും happy ആണ്, കാരണം "സവാരി ഗിരി ഗിരി" എന്ന് പറഞ്ഞ് popcorn സൗജന്യമാണ്! 🍿',
        'സുഹൃത്തേ, ഞാൻ ഒരു സിനിമയായിരുന്നെങ്കിൽ പേര് RRK The Happy Bot ആയിരിക്കും 😄 "ഇത് കലക്കും" അല്ലേ? 🎬',
    ],
    "whoami": [
        'ഞാനോ? നിങ്ങളുടെ സ്വന്തം RRK Movies ബോട്ട് സുഹൃത്തേ! 😎 "ഞാൻ പുലിയാണ്" എന്നൊന്നും പറയില്ല, പക്ഷേ സിനിമയുടെ കാര്യത്തിൽ ഞാൻ ഉഷാറാണ് 🎬',
        'ഞാൻ RRK Movies ബോട്ട് ആണ് സുഹൃത്തേ! 😎 "എന്താ കഥ" എന്ന് ചോദിച്ചാൽ, സിനിമയും തമാശയും എന്റെ ജോലി 🎬',
        'ഞാനോ? നിങ്ങളുടെ സ്വന്തം RRK ബോട്ട് സുഹൃത്തേ! 🥰 "ഞാൻ പുലിയാണ്" എന്ന് പറയില്ലെങ്കിലും സിനിമയുടെ കാര്യത്തിൽ ഉഷാറാണ് 🍿',
    ],
    "owner": [
        'എന്റെ ബോസ് രജീഷ് രവീന്ദ്ര കമ്പല്ലൂർ ആണ് സുഹൃത്തേ! 😎 "ഇത് കലക്കും" എന്ന് പറഞ്ഞ് തുടങ്ങിയതാണ് ഈ ബോട്ട്.\n👤 @RajeeshRaveendra',
        'ബോസ് ആരാണെന്നോ സുഹൃത്തേ? രജീഷ് രവീന്ദ്ര കമ്പല്ലൂർ ആണ് 😎 "ഇത് കലക്കും" എന്ന് പറഞ്ഞ് തുടങ്ങിയ ബോട്ടാണിത്.\n👤 @RajeeshRaveendra',
    ],
    "filmq": [
        'Film-ന്റെ പേര് പറയൂ സുഹൃത്തേ 🎬 "ശരിയാക്കാം" — ഞാൻ നോക്കാം! 🍿',
        'ഏത് film ആണ് മനസ്സിൽ സുഹൃത്തേ? 😎 "എന്താ കഥ" എന്ന് പറയൂ, പേര് ഇട്ടാൽ ഞാൻ നോക്കാം! 🎬',
    ],
    "generic": [
        'Ok സുഹൃത്തേ! 👍 "ശരിയാക്കാം" എന്ന് പറഞ്ഞാൽ ശരിയാക്കിയിരിക്കും, വേറെ എന്തെങ്കിലും വേണോ? 😊',
        'അയ്യോ സുഹൃത്തേ, "ഒരു രക്ഷയുമില്ല" എന്ന് പറഞ്ഞ് ഇരിക്കരുത് 🥰 ഒരു നല്ല സിനിമ കണ്ടാൽ mood തന്നെ മാറും, ഞാൻ കൂടെയുണ്ട് 🎬',
        'ഹ്മ്, സുഹൃത്തേ! 😄 "എന്താ കഥ" — സിനിമയുടെ പേര് പറഞ്ഞാൽ ഞാൻ നോക്കാം 🎬',
        'കേട്ടു സുഹൃത്തേ! 😎 "ശരിയാക്കാം" — ഇനി ഒരു സിനിമ ആകാമോ? 🍿',
    ],
}

# കൃത്യമായ chat വാക്കുകൾ മാത്രം (movie പേരുകളുമായി കൂട്ടിമുട്ടാതിരിക്കാൻ)
TRIGGERS = [
    ("morning", r"^(good\s*morning|gm|സുപ്രഭാതം|ശുഭദിനം)[\s!.😊🌅☀️]*$"),
    ("night", r"^(good\s*night|gn|ശുഭരാത്രി|goodnight)[\s!.😴🌙]*$"),
    ("thanks", r"^(thanks?|thank\s*you|നന്ദി|താങ്ക്സ്|tnx|thnx)[\s!.🙏🥰❤️]*$"),
    ("howareyou", r"^(how\s*are\s*you|sugamano|sukhamano|സുഖമാണോ|എന്തുണ്ട്|enthundu)[\s?!.😊]*$"),
    ("bye", r"^(bye|goodbye|പോയിട്ട്\s*വരാം|see\s*you)[\s!.👋]*$"),
    ("love", r"^(i\s*love\s*you|love\s*you|സ്നേഹിക്കുന്നു)[\s!.❤️🥰]*$"),
    ("joke", r"^(joke|തമാശ|ഒരു\s*തമാശ|tell\s*a\s*joke)[\s!.😄]*$"),
    ("greet", r"^(hi+|hello+|hey|hai|ഹായ്|ഹലോ|നമസ്കാരം|namaskaram)[\s!.👋😊]*$"),
    ("owner", r"^(owner|who is (the )?owner|owner aaranu|owner ആരാണ്|ഉടമസ്ഥൻ ആരാണ്|ആരാണ് owner)[\s?!.😎]*$"),
    ("botname", r"^(rrk|bot|ബോട്ട്|rrk\s*bot|@rrk_movies_autobot)[\s!.😎]*$"),
]
_COMPILED = [(key, re.compile(pat, re.IGNORECASE)) for key, pat in TRIGGERS]

BOT_USERNAME = "rrk_movies_autobot"


def _match_key(text: str):
    t = re.sub(r"(.)\1{2,}", r"\1\1", text.strip().lower())
    if "owner" in t or "ഉടമസ്ഥൻ" in t or "undakkiyath" in t or "boss" in t or "admin" in t or "number" in t or "phone" in t or "ഉണ്ടാക്കിയത്" in t or "creator" in t or "made you" in t:
        return "owner"
    if t.rstrip("?!. ") in ("nee etha","nee aara","nee ara","നീ ഏതാ","നീ ആരാ","who are you","entha nee","എന്താ നീ"):
        return "whoami"
    if any(w in t for w in ("ott","release","trailer","എപ്പോൾ വരും","eppol varum")):
        return "filmq"
    chat_words = ("entha","എന്താ","sugam","സുഖം","ok","okay","ശരി","athe","അതെ","illa","ഇല്ല","pinne","പിന്നെ","parayu","പറയൂ","para","പറ","parayedi","parayeda","kollam","കൊള്ളാം","super","nice","good","bad","mosham","മോശം","evide","എവിടെ","eppol","എപ്പോൾ","enthina","എന്തിനാ","aano","ആണോ","alle","അല്ലേ","etha","ഏതാ","ullathu","ഉള്ളത്","aara","aaraa","ആരാ","aaranu","ആരാണ്","chakare","സുഹൃത്തേ","muthe","മുത്തേ","podi","പോടീ","hala","ഹല","haha","😂","😄","🥰","❤️")
    words = t.replace("?"," ").replace("!"," ").split()
    if words and len(words) <= 4 and any(w in chat_words for w in words):
        return "generic"
    for key, pat in _COMPILED:
        if pat.match(t):
            return key
    return None


def _cooldown_ok(chat_id: int, user_id: int) -> bool:
    now = time.time()
    if now - _chat_last.get(chat_id, 0) < CHAT_COOLDOWN:
        return False
    if now - _user_last.get(user_id, 0) < USER_COOLDOWN:
        return False
    _chat_last[chat_id] = now
    _user_last[user_id] = now
    return True


# group=0: search handler (group=1) -ന് മുമ്പ് ഓടും.
# Chat വാക്ക് ആണെങ്കിൽ reply ചെയ്ത് നിർത്തും; അല്ലെങ്കിൽ ഒന്നും ചെയ്യില്ല.
@Client.on_message(
    (filters.group | filters.private) & filters.text & filters.incoming,
    group=-1,
)
async def funny_chat(client: Client, message: Message):
    return  # chat bot removed
    text = (message.text or "").strip()
    if not text or text.startswith(("/", "!", "#")) or not message.from_user:
        return

    key = _match_key(text)

    # Bot-നെ mention ചെയ്തോ reply ചെയ്തോ സംസാരിച്ചാൽ generic chat
    if key is None:
        mentioned = BOT_USERNAME in text.lower()
        replied_to_bot = bool(
            message.reply_to_message
            and message.reply_to_message.from_user
            and message.reply_to_message.from_user.is_bot
        )
        # Mention മാത്രം ഉള്ള ചെറിയ message-കൾക്ക് മാത്രം (movie search തടയാതിരിക്കാൻ)
        if (mentioned or replied_to_bot) and len(text) <= 60:
            key = "generic"
        elif _is_question(text) or (message.chat.type.name == "PRIVATE" and len(text.split()) >= 2):
            key = "generic"
        else:
            return

    if not _cooldown_ok(message.chat.id, message.from_user.id):
        raise StopPropagation  # spam ആകാതിരിക്കാൻ, search-ലേക്കും വിടില്ല

    reply = random.choice(REPLIES[key])
    if key not in ("filmq", "generic"):
        reply += "\n\nവേറെ എന്തെങ്കിലും ചോദിക്കാനുണ്ടോ സുഹൃത്തേ? 😊 എന്നോട് chat ചെയ്യാം കേട്ടോ!"
    if key in ("filmq", "generic") or _user_language.get(message.from_user.id) not in (None, "ml"):
        ai = await _ai_answer(text, message.from_user.id)
        if ai:
            reply = ai
    try:
        markup = None
        if "ബോസ്" in reply or key == "owner":
            markup = InlineKeyboardMarkup([[InlineKeyboardButton("💬 Rajeesh-നോട് ചോദിക്കൂ", url="https://t.me/RajeeshRaveendra")]])
        await message.reply_text(_with_followup(reply, message.from_user.id), quote=True, reply_markup=markup)
    except Exception:
        pass
    raise StopPropagation


def _is_question(text: str) -> bool:
    t = text.lower()
    if "?" in text:
        return True
    qwords = ("ninakku","enikku","ninte","ente","venam","thaa","tharu","paranju","ariyumo","cheyyumo","pattumo","ullathu","kittanam","nerittu","boss","etha","aara","entha","evide","eppol","enthina","aano","alle","undo","aayo","varumo","kittumo","parayu","ഏതാ","ആരാ","എന്താ","എവിടെ","എപ്പോൾ","ഉണ്ടോ","ആയോ","what","when","where","who","why","how")
    return any(w in t.split() for w in qwords)


def _fix_name(text):
    import unicodedata; return unicodedata.normalize("NFC", text).replace("രാജേഷ്", "രജീഷ്").replace("@rajeeshraveendrakamballur", "@RajeeshRaveendra").replace("t.me/rajeeshraveendrakamballur", "t.me/RajeeshRaveendra").replace("കല്ലമ്പൂർ", "കമ്പല്ലൂർ").replace("Rajesh", "Rajeesh")


def _ai_sync(text: str, user_id=None):
    key = os.environ.get("GEMINI_API_KEY", "")
    if not key:
        return None
    prompt = (
        _lang_instruction(user_id) + "You are RRK Movies Telegram bot, boss name exactly 'Rajeesh Raveendra Kamballur' in English, Malayalam 'രജീഷ് രവീന്ദ്ര കമ്പല്ലൂർ', never Rajesh, boss Telegram account always written exactly as clickable @RajeeshRaveendra in Latin letters, never Malayalam transliteration of the account, only that account, never show any mobile/phone number. " "STYLE: Reply short, clean and funny. Dialogue whitelist ONLY: when replying in Malayalam you may include at most one of these exact phrases, exactly as written, only if it fits naturally: പോ മോനേ ദിനേശാ / അങ്ങനെ പവനായി ശവമായി / സവാരി ഗിരി ഗിരി / അമ്പട കേമാ / എന്താ കഥ / കാത്തിരിക്കൂ, കാണാം / കണ്ടില്ലേ കളി / ഇത് കലക്കും / ഒരു രക്ഷയുമില്ല / ഞാൻ പുലിയാണ് / ശരിയാക്കാം / അടിപൊളി. If none fits, use NO dialogue at all. NEVER invent, paraphrase or use any other film dialogue. NEVER use crude or abusive dialogues or words, including തന്ത. Address the user as സുഹൃത്തേ, never ചക്കരേ or കൂട്ടുകാരേ or koottukare, no bad words, Malayalam script. For non-Malayalam languages reply in that language and skip dialogue if it would confuse. NEVER mention OTT or streaming-platform release info in chat replies, and never send users to the boss for OTT or new-movie info. If the boss must be mentioned, write exactly: എന്റെ ബോസ് രജീഷ് രവീന്ദ്ര കമ്പല്ലൂർ (@RajeeshRaveendra). "
        "Boss Malayalam name spelling exactly 'രജീഷ് രവീന്ദ്ര കമ്പല്ലൂർ', never 'രാജേഷ്', never 'കല്ലമ്പൂർ'. Answer briefly, playful friendly tone, no bad words. Always end asking a friendly follow-up inviting more chat. "
        "For film/OTT/release questions verify cast, director and year carefully before answering; if unsure say you are not sure, never invent cast, director or year. Example: Lelam hero is Suresh Gopi, not Mohanlal. For new OTT release movies, give details in a clear format: Movie, Language, OTT Platform, Release Date, Genre, Cast, Director; verify date and platform carefully, if unsure say unsure, never invent date or platform. if unsure say exactly: അത് എനിക്കറിയില്ല സുഹൃത്തേ, എന്റെ ബോസ് Rajeesh-നോട് ചോദിക്കൂ. "
        "Answer in complete sentences only, never stop mid-sentence; keep it short enough to finish. Malayalam replies must use correct Malayalam spelling and native script only, boss name exactly രജീഷ് രവീന്ദ്ര കമ്പല്ലൂർ. Do not provide movie download links. " + " Question: " + text
    )
    try:
        r = requests.post(
            "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent",
            headers={"x-goog-api-key": key, "Content-Type": "application/json"},
            json={"contents": [{"parts": [{"text": prompt}]}],
                  "generationConfig": {"maxOutputTokens": 1000, "temperature": 0.7}},
            timeout=20,
        )
        if r.status_code != 200:
            print("[chat_fun] Gemini", r.status_code, r.text[:300], flush=True)
            return None
        data = r.json()
        return _fix_name(data["candidates"][0]["content"]["parts"][0]["text"].strip()[:2500])
    except Exception:
        return None


async def _ai_answer(text: str, user_id=None):
    return await asyncio.to_thread(_ai_sync, text, user_id)



# Text chat only: voice chat removed (owner request 2026-12-19)
def _voice_ai_sync(audio_bytes, user_id=None):
    import base64
    key = os.environ.get("GEMINI_API_KEY", "")
    if not key:
        return None
    prompt = (
        _lang_instruction(user_id) + "You are RRK Movies Telegram bot, boss Rajeesh Raveendra Kamballur "
        "(@RajeeshRaveendra only, never show any mobile number). "
        "Boss Malayalam name spelling exactly 'രജീഷ് രവീന്ദ്ര കമ്പല്ലൂർ', never 'രാജേഷ്', never 'കല്ലമ്പൂർ'. Listen to this voice message and reply in max 2 very short sentences, each under 8 words, only simple easy everyday words, never say koottukare or കൂട്ടുകാരേ or കൂട്ടുകാരൻ, say സുഹൃത്തേ instead, avoid long or hard words, separated by a full stop, commas for pauses, no abbreviations in any language, no English words in non-English replies, no usernames, no digits (write RRK Movies in the reply language script, boss name in the reply language script, spell numbers as words), boss name exactly രജീഷ് രവീന്ദ്ര കമ്പല്ലൂർ in Malayalam / Rajeesh Raveendra Kamballur otherwise, never mobile number, "
        "Verify film cast, director and year carefully; if unsure say you are not sure, never invent cast, director or year. Lelam hero is Suresh Gopi, not Mohanlal. For new OTT releases give movie, platform and date only if sure, else say unsure. playful friendly, no bad words, "
        "If asked OTT release etha or new OTT movies, do NOT invent or list movies; say latest OTT list boss will update and ask boss. end inviting more chat. No movie download links."
    )
    try:
        r = requests.post(
            "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent",
            headers={"x-goog-api-key": key, "Content-Type": "application/json"},
            json={"contents": [{"parts": [
                {"text": prompt},
                {"inline_data": {"mime_type": "audio/ogg",
                                 "data": base64.b64encode(audio_bytes).decode()}},
            ]}], "generationConfig": {"maxOutputTokens": 120, "temperature": 0.7}},
            timeout=12,
        )
        if r.status_code != 200:
            print("[chat_fun] voice Gemini", r.status_code, r.text[:200], flush=True)
            return None
        return _fix_name(r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()[:600])
    except Exception:
        return None


def _tts_gemini(text, user_id=None):
    import base64
    import io
    import wave
    key = os.environ.get("GEMINI_API_KEY", "")
    if not key:
        return None
    try:
        r = requests.post(
            "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-preview-tts:generateContent",
            headers={"x-goog-api-key": key, "Content-Type": "application/json"},
            json={"contents": [{"parts": [{"text": "Say in a friendly natural female " + (LANGUAGES[_user_language[user_id]][0] if user_id in _user_language else "voice in the same language as the text") + " voice, slightly slow and clear, pauses at punctuation, pronounce every word and vowel sign correctly: " + text}]}], "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": "Kore"}}}}},
            timeout=30,
        )
        if r.status_code != 200:
            print("[chat_fun] gemini tts", r.status_code, r.text[:200], flush=True)
            return None
        pcm = base64.b64decode(r.json()["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(24000)
            wav.writeframes(pcm)
        return buf.getvalue()
    except Exception as e:
        print("[chat_fun] gemini tts", e, flush=True)
        return None


async def _tts(text, user_id=None):
    clean = re.sub(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F]", " ", text)
    clean = _prepare_tts(clean, user_id)
    if not clean:
        return None
    try:
        import edge_tts
        chunks = []
        voice = LANGUAGES[_user_language[user_id]][2] if user_id in _user_language else "en-IN-NeerjaNeural"
        for lo, hi, v in ([] if user_id in _user_language else [(0x0D00, 0x0D7F, "ml-IN-SobhanaNeural"), (0x0900, 0x097F, "hi-IN-SwaraNeural"), (0x0B80, 0x0BFF, "ta-IN-PallaviNeural"), (0x0C00, 0x0C7F, "te-IN-ShrutiNeural"), (0x0C80, 0x0CFF, "kn-IN-SapnaNeural"), (0x0980, 0x09FF, "bn-IN-TanishaaNeural"), (0x0A80, 0x0AFF, "gu-IN-DhwaniNeural"), (0x0A00, 0x0A7F, "pa-IN-VaaniNeural"), (0x0B00, 0x0B7F, "or-IN-SubhasiniNeural"), (0x0600, 0x06FF, "ur-PK-UzmaNeural")]):
            if any(lo <= ord(ch) <= hi for ch in clean):
                voice = v
                break
        async for chunk in edge_tts.Communicate(clean, voice, rate="-15%").stream():
            if chunk["type"] == "audio":
                chunks.append(chunk["data"])
        if chunks:
            return b"".join(chunks)
    except Exception as e:
        print("[chat_fun] edge tts", e, flush=True)
    gem = await asyncio.to_thread(_tts_gemini, clean, user_id)
    if gem:
        return gem
    return await asyncio.to_thread(_tts_google, clean, user_id)


def _tts_google(clean, user_id=None):
    try:
        r = requests.get(
            "https://translate.google.com/translate_tts",
            params={"ie": "UTF-8", "q": clean, "tl": LANGUAGES[_user_language[user_id]][3] if user_id in _user_language else "ml", "client": "tw-ob"},
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=20,
        )
        if r.status_code == 200 and len(r.content) > 1000:
            return r.content
    except Exception:
        pass
    return None


# Voice chat removed (owner request 2026-12-19): text chat only.
# Silent guard so voice messages get no reply and do not fall through to search.
@Client.on_message((filters.group | filters.private) & filters.voice & filters.incoming, group=-1)
async def voice_chat_disabled(client: Client, message: Message):
    raise StopPropagation



# Per-user language setting: /language buttons; applies to AI text chat.
# Stored per user id in memory, mirrored to a JSON file when writable (free, no DB).
import json

LANGUAGES = {
    "ml": ("Malayalam", "മലയാളം", "ml-IN-SobhanaNeural", "ml"),
    "en": ("English", "English", "en-IN-NeerjaNeural", "en"),
    "hi": ("Hindi", "हिन्दी", "hi-IN-SwaraNeural", "hi"),
    "ta": ("Tamil", "தமிழ்", "ta-IN-PallaviNeural", "ta"),
    "te": ("Telugu", "తెలుగు", "te-IN-ShrutiNeural", "te"),
    "kn": ("Kannada", "ಕನ್ನಡ", "kn-IN-SapnaNeural", "kn"),
    "ar": ("Arabic", "العربية", "ar-SA-ZariyahNeural", "ar"),
    "ur": ("Urdu", "اردو", "ur-PK-UzmaNeural", "ur"),
    "bn": ("Bengali", "বাংলা", "bn-IN-TanishaaNeural", "bn"),
}
_LANG_CONFIRM = {
    "ml": "✅ ഭാഷ മലയാളം ആക്കി സുഹൃത്തേ! ഇനി chat മലയാളത്തിൽ തന്നെ 😎",
    "en": "✅ Language set to English! Chat replies will now be in English 😎",
    "hi": "✅ भाषा हिन्दी कर दी! अब chat जवाब हिन्दी में मिलेंगे 😎",
    "ta": "✅ மொழி தமிழ் ஆக்கப்பட்டது! இனி chat பதில்கள் தமிழில் 😎",
    "te": "✅ భాష తెలుగుగా మార్చాను! ఇక chat జవాబులు తెలుగులో 😎",
    "kn": "✅ ಭಾಷೆ ಕನ್ನಡಕ್ಕೆ ಬದಲಾಯಿಸಿದೆ! ಇನ್ನು chat ಉತ್ತರಗಳು ಕನ್ನಡದಲ್ಲಿ 😎",
    "ar": "✅ تم تعيين اللغة إلى العربية! ستكون ردود الدردشة بالعربية الآن 😎",
    "ur": "✅ زبان اردو مقرر کر دی! اب chat جواب اردو میں ملیں گے 😎",
    "bn": "✅ ভাষা বাংলা করা হলো! এখন chat উত্তর বাংলায় পাবেন 😎",
}
_LANG_FILE = os.environ.get("USER_LANGUAGES_FILE", "user_languages.json")


def _load_languages():
    try:
        with open(_LANG_FILE, encoding="utf-8") as fh:
            data = json.load(fh)
        return {int(k): v for k, v in data.items() if v in LANGUAGES}
    except Exception:
        return {}


_user_language = _load_languages()


def _save_languages():
    try:
        with open(_LANG_FILE, "w", encoding="utf-8") as fh:
            json.dump({str(k): v for k, v in _user_language.items()}, fh, ensure_ascii=False)
    except Exception:
        pass


def _lang_instruction(user_id):
    code = _user_language.get(user_id)
    if code in LANGUAGES:
        name, native = LANGUAGES[code][0], LANGUAGES[code][1]
        extra = ""
        if code == "ml":
            extra = "Use correct natural Malayalam in native Malayalam script only, never Manglish or romanisation; keep every vowel sign, chillu and conjunct intact and correctly spelled. Use simple easy everyday words only, never say koottukare or കൂട്ടുകാരേ, say സുഹൃത്തേ instead, avoid long or hard words. Use very short simple sentences with full stops and commas for pauses. No abbreviations, no English words, no usernames, no digits; spell numbers as Malayalam words. "
        return (f"IMPORTANT LANGUAGE RULE: Reply ONLY in {name} ({native}), in its usual native script, even if the user writes or speaks another language. Use short clear sentences, full stops and commas for pauses, no abbreviations, no usernames, no digits; spell numbers as words. " + extra)
    return ("Reply in the same language and script the user used, auto-detecting it (Malayalam script for Malayalam/Manglish, English for English, Hindi, Tamil, Telugu, Kannada, Arabic, Urdu, Bengali or any other language). If Malayalam, use correct natural Malayalam in native Malayalam script only, never Manglish; keep every vowel sign, chillu and conjunct intact. ")


@Client.on_message(filters.command(["language", "lang"]) & (filters.group | filters.private) & filters.incoming, group=-2)
async def language_command(client: Client, message: Message):
    if not message.from_user:
        return
    current = _user_language.get(message.from_user.id)
    items = list(LANGUAGES.items())
    rows = []
    for i in range(0, len(items), 3):
        rows.append([InlineKeyboardButton(("✅ " if code == current else "") + name, callback_data=f"setlang:{code}") for code, (name, *_rest) in items[i:i + 3]])
    current_name = LANGUAGES[current][0] if current in LANGUAGES else "Auto-detect"
    await message.reply_text(f"🌐 Choose your language\nCurrent: {current_name}\nChat replies will use the language you pick.", reply_markup=InlineKeyboardMarkup(rows))
    raise StopPropagation


@Client.on_callback_query(filters.regex(r"^setlang:(ml|en|hi|ta|te|kn|ar|ur|bn)$"), group=-2)
async def language_callback(client, query):
    code = query.data.split(":", 1)[1]
    _user_language[query.from_user.id] = code
    _save_languages()
    await query.answer(LANGUAGES[code][0])
    try:
        await query.edit_message_text(_LANG_CONFIRM[code])
    except Exception:
        pass
    raise StopPropagation



def _prepare_tts(text, user_id=None):
    # Short, clear voice text for every language: NFC, max 2 sentences,
    # punctuation pauses, no usernames/abbreviations/English in non-English.
    import unicodedata
    clean = unicodedata.normalize("NFC", re.sub(r"\s+", " ", text or "")).strip()
    clean = re.sub(r"@\w+", "", clean)
    code = _user_language.get(user_id)
    non_latin = sum(1 for ch in clean if ord(ch) > 0x024F)
    latin = sum(1 for ch in clean if ch.isascii() and ch.isalpha())
    if code == "ml" or any("\u0d00" <= ch <= "\u0d7f" for ch in clean):
        for en, ml in [("കൂട്ടുകാരേ", "സുഹൃത്തേ"), ("കൂട്ടുകാരൻ", "സുഹൃത്ത്"), ("കൂട്ടുകാരി", "സുഹൃത്ത്"), ("കൂട്ടുകാർ", "സുഹൃത്ത്"), ("koottukare", "സുഹൃത്തേ"), ("Koottukare", "സുഹൃത്തേ"), ("RRK Movies", "ആർആർകെ മൂവീസ്"), ("RRK", "ആർആർകെ"), ("Movies", "മൂവീസ്"), ("Movie", "സിനിമ"), ("movie", "സിനിമ"), ("OTT", "ഒടിടി"), ("HD", "എച്ച്ഡി"), ("Boss", "ബോസ്"), ("boss", "ബോസ്")]:
            clean = clean.replace(en, ml)
    if (code and code != "en") or non_latin > latin:
        clean = re.sub(r"[A-Za-z]+", "", clean)
    clean = re.sub(r"\s+([,.!?;:])", r"\1", clean)
    clean = re.sub(r"(?<=[^\s])\.(?=[^\s])", "", clean); clean = re.sub(r"([,.!?;:])\s*", r"\1 ", clean)
    clean = re.sub(r"\s+", " ", clean).strip()
    clean = re.sub(r"(?<=[^\s])\.(?=[^\s])", "", clean)
    clean = re.sub(r"\s+", " ", clean).strip()
    if clean and clean[-1] not in ".!?":
        clean += "."
    return unicodedata.normalize("NFC", clean)



# Friendly follow-up in the user's language (chat + voice).
_FOLLOWUP = {
    "ml": "വേറെ എന്തെങ്കിലും വേണോ സുഹൃത്തേ? 😊",
    "en": "Anything else you need, friend? 😊",
    "hi": "और कुछ चाहिए दोस्त? 😊",
    "ta": "வேறு ஏதாவது வேண்டுமா நண்பா? 😊",
    "te": "ఇంకేమైనా కావాలా స్నేహితుడా? 😊",
    "kn": "ಇನ್ನೇನಾದರೂ ಬೇಕಾ ಗೆಳೆಯ? 😊",
    "ar": "هل تحتاج إلى شيء آخر يا صديقي؟ 😊",
    "ur": "اور کچھ چاہیے دوست؟ 😊",
    "bn": "আর কিছু লাগবে বন্ধু? 😊",
}
_CHAT_HELLO = {
    "ml": "ഹലോ സുഹൃത്തേ! 😊 ഞാൻ ഇവിടെ തന്നെയുണ്ട്. എന്ത് വേണമെങ്കിലും type ചെയ്ത് ചോദിക്കൂ.",
    "en": "Hello friend! 😊 I am right here. Ask me anything by typing a message.",
    "hi": "हैलो दोस्त! 😊 मैं यहीं हूँ। कुछ भी type करके पूछो।",
    "ta": "வணக்கம் நண்பா! 😊 நான் இங்கேதான் இருக்கிறேன். எதையும் type செய்து கேளுங்கள்.",
    "te": "హలో స్నేహితుడా! 😊 నేను ఇక్కడే ఉన్నాను. ఏదైనా type చేసి అడగండి.",
    "kn": "ಹಲೋ ಗೆಳೆಯ! 😊 ನಾನು ಇಲ್ಲೇ ಇದ್ದೇನೆ. ಏನನ್ನಾದರೂ type ಮಾಡಿ ಕೇಳಿ.",
    "ar": "مرحباً يا صديقي! 😊 أنا هنا. اسألني أي شيء بكتابة رسالة.",
    "ur": "ہیلو دوست! 😊 میں یہیں ہوں۔ کچھ بھی type کرکے پوچھو۔",
    "bn": "হ্যালো বন্ধু! 😊 আমি এখানেই আছি। যেকোনো কিছু type করে জিজ্ঞেস করো।",
}


def _with_followup(text, user_id=None):
    text = (text or "").strip()
    if not text or text.endswith(("?", "؟")) or "?" in text[-80:]:
        return text
    code = _user_language.get(user_id)
    if code not in _FOLLOWUP:
        code = "ml" if any("\u0d00" <= ch <= "\u0d7f" for ch in text) else "en"
    if _FOLLOWUP[code] in text:
        return text
    return text + "\n" + _FOLLOWUP[code]


def _language_markup(user_id):
    current = _user_language.get(user_id)
    items = list(LANGUAGES.items())
    rows = []
    for i in range(0, len(items), 3):
        rows.append([InlineKeyboardButton(("✅ " if code == current else "") + name, callback_data=f"setlang:{code}") for code, (name, *_rest) in items[i:i + 3]])
    rows.append([InlineKeyboardButton("⬅️ Back", callback_data="start_back")])
    return InlineKeyboardMarkup(rows)


@Client.on_callback_query(filters.regex(r"^(show_language|chat_start)$"), group=-2)
async def start_language_chat_cb(client, query):
    if query.data == "chat_start": return
    await query.answer()
    if query.data == "show_language":
        current = _user_language.get(query.from_user.id)
        current_name = LANGUAGES[current][0] if current in LANGUAGES else "Auto-detect"
        text = f"🌐 Choose your language\nCurrent: {current_name}\nChat replies will use the language you pick."
        markup = _language_markup(query.from_user.id)
    else:
        code = _user_language.get(query.from_user.id) or "ml"
        text = _with_followup(_CHAT_HELLO.get(code, _CHAT_HELLO["ml"]), query.from_user.id)
        markup = InlineKeyboardMarkup([[InlineKeyboardButton("🌐 Language", callback_data="show_language"), InlineKeyboardButton("⬅️ Back", callback_data="start_back")]])
    try:
        if query.message.photo:
            await query.message.edit_caption(text, reply_markup=markup)
        else:
            await query.message.edit_text(text, reply_markup=markup)
    except Exception:
        await query.message.reply_text(text, reply_markup=markup)
    raise StopPropagation


# Remember language across restarts/redeploys in the existing free MongoDB.
_lang_col = None
try:
    from info import DATABASE_URI, DATABASE_NAME
    import pymongo
    _lang_col = pymongo.MongoClient(DATABASE_URI, serverSelectionTimeoutMS=3000)[DATABASE_NAME]["user_languages"]
    for _doc in _lang_col.find({}):
        if _doc.get("lang") in LANGUAGES:
            _user_language[int(_doc["_id"])] = _doc["lang"]
except Exception:
    _lang_col = None


def _save_languages():
    try:
        with open(_LANG_FILE, "w", encoding="utf-8") as fh:
            json.dump({str(k): v for k, v in _user_language.items()}, fh, ensure_ascii=False)
    except Exception:
        pass
    try:
        if _lang_col is not None:
            for _uid, _code in list(_user_language.items()):
                _lang_col.update_one({"_id": int(_uid)}, {"$set": {"lang": _code}}, upsert=True)
    except Exception:
        pass


# OTT list rule: answer yourself, never redirect to boss.
_OTT_RULE = (
    "OTT RELEASE RULE (most important, overrides other style rules): "
    "If the user asks which/what are new, latest, recent or upcoming OTT release movies "
    "(examples: 'OTT release etha', 'puthiya OTT padam etha', 'new OTT movies') WITHOUT naming a film, "
    "you must NOT invent or list movies from memory. You have no live OTT data. Say the latest OTT list will be updated by boss and ask boss at @RajeeshRaveendra for the correct list. Only list a movie if you are fully sure it is a real recent OTT release with correct platform and date; otherwise list none. "
    "Never present old films as new OTT releases. Never invent titles, sequels, platforms or dates. "
    "Today is December 2026: prefer December 2026 or late 2026 releases if you know them; "
    "otherwise give the latest known to you and clearly say 'latest known to me' at the start. "
    "Prefer Malayalam and Indian movies first. "
    "Start with one short line, then for EACH movie exactly this format: "
    "🎬 Movie: <name> | Language: <language> | OTT Platform: <platform> | Release Date: <date> | Genre: <genre> | Cast: <main cast> | Director: <director> "
    "Put each movie on its own line. "
    "ALWAYS write every Release Date with (unsure) at the end, even if you think you know it. If platform, cast or director is unsure, write 'unsure' for that field. Only name real movies you are sure exist; never invent a sequel or a fake title. "
    "If the user names one film, give that one film in the same format. "
)


# Deterministic guard: generic OTT list questions get no invented list.
# No live OTT data here, so boss updates the latest list; give boss link.
_orig_ai_sync = _ai_sync
def _ai_sync(text: str, user_id=None):
    t = (text or "").strip().lower()
    words = t.replace("?", " ").replace("!", " ").split()
    generic_ott = (
        "ott" in t and len(words) <= 8
        and words and words[0] in ("ott", "puthiya", "new", "latest", "recent", "upcoming", "പുതിയ")
        and any(w in t for w in ("etha", "thaa", "list", "new", "latest", "recent", "upcoming", "puthiya", "ഏതാ", "പുതിയ"))
    )
    if generic_ott:
        if _user_language.get(user_id) == "en":
            return "Friend, I have no live OTT data, so I will not invent a list. The latest OTT list will be updated by boss. Please ask boss here: @RajeeshRaveendra 😊"
        return "സുഹൃത്തേ, എനിക്ക് live OTT വിവരം ഇല്ല, അതുകൊണ്ട് തെറ്റായ list ഞാൻ ഉണ്ടാക്കി പറയില്ല കേട്ടോ 😊 ഏറ്റവും പുതിയ OTT release list ബോസ് update ചെയ്യും. കൃത്യമായ list-നു ബോസിനോട് ചോദിക്കൂ: @RajeeshRaveendra"
    return _orig_ai_sync(text, user_id)


# Verified film facts + recent-film accuracy guard.
_FILM_RULE = (
    "VERIFIED FILM FACT (use exactly, do not change): Mayan Chapter 1 is a new Malayalam film "
    "starring Jayasurya, director Jithin K Jose, theatre release 3 December 2026, "
    "OTT platform JioHotstar, OTT date TBA not announced yet. "
    "Do NOT confuse Mayan / Maayan with the old film Mayookham or any similar-sounding old title; "
    "they are different films. Distinguish similar titles carefully by year and cast. "
    "For recent films (2025-2026), if cast, director, theatre date or OTT platform/date is not fully sure, "
    "say you are unsure and ask boss @RajeeshRaveendra; never invent, never guess from a similar old film. "
)
_orig_ai_sync2 = _ai_sync
def _ai_sync(text: str, user_id=None):
    t = (text or "").strip().lower()
    if any(w in t for w in ("mayan", "maayan", "മായൻ")) and "mayookham" not in t:
        if _user_language.get(user_id) == "en":
            return "Friend, Mayan Chapter 1 is Jayasurya's new film 😊 Director: Jithin K Jose. Theatre release: 3 December 2026. OTT: JioHotstar, date TBA, not announced yet. This is not the old film Mayookham."
        return "സുഹൃത്തേ, Mayan Chapter 1 Jayasurya-യുടെ പുതിയ film ആണ് 😊 Director: Jithin K Jose. Theatre release: 3 December 2026. OTT: JioHotstar, date TBA, ഇതുവരെ announced അല്ല കേട്ടോ. ഇത് പഴയ Mayookham film അല്ല."
    return _orig_ai_sync2(text, user_id)


# Live OTT list from TMDB (free, same TMDB_API_KEY as ott_scraper), cached 6h.
_OTT_CACHE = {"at": 0, "rows": None}
_OTT_LANG_NAMES = {"ml": "Malayalam", "hi": "Hindi", "ta": "Tamil", "te": "Telugu", "kn": "Kannada", "en": "English", "bn": "Bengali", "mr": "Marathi", "pa": "Punjabi"}
def _ott_rows_sync():
    import time as _time
    from datetime import date as _date, timedelta as _td
    if _OTT_CACHE["rows"] and _time.time() - _OTT_CACHE["at"] < 21600:
        return _OTT_CACHE["rows"]
    key = os.environ.get("TMDB_API_KEY", "").strip()
    if not key:
        return None
    today = _date.today()
    params = {
        "api_key": key, "language": "en-IN", "region": "IN", "watch_region": "IN",
        "with_release_type": "4", "with_watch_monetization_types": "flatrate",
        "release_date.gte": (today - _td(days=60)).isoformat(),
        "release_date.lte": today.isoformat(),
        "sort_by": "primary_release_date.desc",
        "with_original_language": "ml|hi|ta|te|kn|en", "page": 1,
    }
    try:
        r = requests.get("https://api.themoviedb.org/3/discover/movie", params=params, timeout=15)
        results = (r.json() or {}).get("results") or []
    except Exception:
        return None
    rows, seen = [], set()
    for m in results[:14]:
        title = (m.get("title") or "").strip()
        if not title or title.lower() in seen:
            continue
        seen.add(title.lower())
        platform = None
        try:
            pr = requests.get(f"https://api.themoviedb.org/3/movie/{m.get('id')}/watch/providers", params={"api_key": key}, timeout=10)
            india = ((pr.json() or {}).get("results") or {}).get("IN") or {}
            flat = india.get("flatrate") or []
            if flat:
                platform = ", ".join(p.get("provider_name", "") for p in flat[:2] if p.get("provider_name"))
        except Exception:
            platform = None
        if not platform:
            continue
        lang = _OTT_LANG_NAMES.get(m.get("original_language") or "", (m.get("original_language") or "?").upper())
        rows.append((title, lang, platform, m.get("release_date") or "unsure"))
        if len(rows) >= 6:
            break
    if rows:
        _OTT_CACHE["at"] = _time.time()
        _OTT_CACHE["rows"] = rows
        return rows
    return None
def _ott_list_sync(user_id=None):
    rows = _ott_rows_sync()
    en = _user_language.get(user_id) == "en"
    if not rows:
        if en:
            return "Friend, the live OTT list is not loading right now, so I will not invent one. Please ask boss here: @RajeeshRaveendra 😊"
        return "സുഹൃത്തേ, live OTT list ഇപ്പോൾ load ആകുന്നില്ല, അതുകൊണ്ട് തെറ്റായ list ഞാൻ ഉണ്ടാക്കി പറയില്ല കേട്ടോ 😊 ബോസിനോട് ചോദിക്കൂ: @RajeeshRaveendra"
    head = "🎬 New OTT releases (live list from TMDB, India)" if en else "🎬 പുതിയ OTT releases സുഹൃത്തേ (TMDB live list, India)"
    lines = [head]
    for title, lang, platform, rdate in rows:
        lines.append(f"🎬 Movie: {title} | Language: {lang} | Platform: {platform} | Date: {rdate}")
    lines.append("Source: TMDB. Date is the release date shown by TMDB." if en else "Source: TMDB കേട്ടോ. Date TMDB കാണിക്കുന്ന release date ആണ്.")
    return "\n".join(lines)
_orig_ai_sync3 = _ai_sync
def _ai_sync(text: str, user_id=None):
    t = (text or "").strip().lower()
    words = t.replace("?", " ").replace("!", " ").split()
    generic_ott = (
        "ott" in t and len(words) <= 8
        and words and words[0] in ("ott", "puthiya", "new", "latest", "recent", "upcoming", "പുതിയ")
        and any(w in t for w in ("etha", "thaa", "list", "new", "latest", "recent", "upcoming", "puthiya", "ഏതാ", "പുതിയ"))
    )
    if generic_ott:
        return _ott_list_sync(user_id)
    return _orig_ai_sync3(text, user_id)
    


# OTT list v2: Malayalam first, TMDB rating, poster photo with caption.
_OTT_CACHE2 = {"at": 0, "rows": None}
def _ott_fetch_rows(key, langs, limit, seen):
    from datetime import date as _date, timedelta as _td
    today = _date.today()
    params = {
        "api_key": key, "language": "en-IN", "region": "IN", "watch_region": "IN",
        "with_release_type": "4", "with_watch_monetization_types": "flatrate",
        "release_date.gte": (today - _td(days=90)).isoformat(),
        "release_date.lte": today.isoformat(),
        "sort_by": "primary_release_date.desc",
        "with_original_language": langs, "page": 1,
    }
    try:
        r = requests.get("https://api.themoviedb.org/3/discover/movie", params=params, timeout=15)
        results = (r.json() or {}).get("results") or []
    except Exception:
        return []
    rows = []
    for m in results[:16]:
        title = (m.get("title") or "").strip()
        if not title or title.lower() in seen:
            continue
        platform = None
        try:
            pr = requests.get(f"https://api.themoviedb.org/3/movie/{m.get('id')}/watch/providers", params={"api_key": key}, timeout=10)
            india = ((pr.json() or {}).get("results") or {}).get("IN") or {}
            flat = india.get("flatrate") or []
            if flat:
                platform = ", ".join(p.get("provider_name", "") for p in flat[:2] if p.get("provider_name"))
        except Exception:
            platform = None
        if not platform:
            continue
        seen.add(title.lower())
        vote = m.get("vote_average") or 0
        rating = f"{vote:.1f}/10" if vote else "N/A"
        poster = ("https://image.tmdb.org/t/p/w500" + m["poster_path"]) if m.get("poster_path") else None
        lang = _OTT_LANG_NAMES.get(m.get("original_language") or "", (m.get("original_language") or "?").upper())
        rows.append({"title": title, "lang": lang, "platform": platform, "date": m.get("release_date") or "unsure", "rating": rating, "poster": poster})
        if len(rows) >= limit:
            break
    return rows
def _ott_rows2_sync():
    if _OTT_CACHE2["rows"] and time.time() - _OTT_CACHE2["at"] < 21600:
        return _OTT_CACHE2["rows"]
    key = os.environ.get("TMDB_API_KEY", "").strip()
    if not key:
        return None
    seen = set()
    rows = _ott_fetch_rows(key, "ml", 4, seen)
    if len(rows) < 6:
        rows += _ott_fetch_rows(key, "hi|ta|te|kn|en", 6 - len(rows), seen)
    if rows:
        _OTT_CACHE2["at"] = time.time()
        _OTT_CACHE2["rows"] = rows
        return rows
    return None
def _ott_caption(rows, user_id=None):
    en = _user_language.get(user_id) == "en"
    head = "🎬 New OTT releases (TMDB live, India, Malayalam first)" if en else "🎬 പുതിയ OTT releases സുഹൃത്തേ (TMDB live, India, Malayalam first)"
    lines = [head]
    for r in rows:
        lines.append(f"🎬 Movie: {r['title']} | Language: {r['lang']} | Platform: {r['platform']} | Date: {r['date']} | ⭐ Rating: {r['rating']}")
    lines.append("Source: TMDB. Rating is TMDB rating." if en else "Source: TMDB കേട്ടോ. Rating TMDB rating ആണ്.")
    return "\n".join(lines)[:1024]
def _ott_list_sync(user_id=None):
    rows = _ott_rows2_sync()
    if not rows:
        if _user_language.get(user_id) == "en":
            return "Friend, the live OTT list is not loading right now, so I will not invent one. Please ask boss here: @RajeeshRaveendra 😊"
        return "സുഹൃത്തേ, live OTT list ഇപ്പോൾ load ആകുന്നില്ല, അതുകൊണ്ട് തെറ്റായ list ഞാൻ ഉണ്ടാക്കി പറയില്ല കേട്ടോ 😊 ബോസിനോട് ചോദിക്കൂ: @RajeeshRaveendra"
    return _ott_caption(rows, user_id)
@Client.on_message(filters.regex(r"(?i)^\s*(new|latest|recent|upcoming|puthiya|ott)\b[^?]{0,40}\bott\b[^?]{0,30}(list|etha|thaa|release|movies)?\s*\??$") & ~filters.bot, group=-3)
async def ott_list_photo(client, message):
    user_id = message.from_user.id if message.from_user else None
    rows = await asyncio.to_thread(_ott_rows2_sync)
    if not rows:
        return
    caption = _ott_caption(rows, user_id)
    poster = next((r["poster"] for r in rows if r.get("poster")), None)
    try:
        if poster:
            await message.reply_photo(poster, caption=caption)
        else:
            await message.reply_text(caption)
    except Exception:
        try:
            await message.reply_text(caption)
        except Exception:
            pass
    raise StopPropagation


# No truncated replies: canned admin/entha, complete sentences, spelling fixes.
_ML_FIXES = [
    ("രാജീഷ്", "രജീഷ്"), ("രജേഷ്", "രജീഷ്"), ("രവീന്ദ്രൻ", "രവീന്ദ്ര"),
    ("കമ്പലൂർ", "കമ്പല്ലൂർ"), ("കമ്പല്ലൂര", "കമ്പല്ലൂർ"),
    ("രജീഷ് രവീന്ദ്ര കമ്പല്ലൂർ", "രജീഷ് രവീന്ദ്ര കമ്പല്ലൂർ"),
    ("കൂട്ടുകാരേ", "സുഹൃത്തേ"), ("കൂട്ടുകാരൻ", "സുഹൃത്ത്"), ("കൂട്ടുകാരി", "സുഹൃത്ത്"),
]
def _complete_reply(reply):
    if not reply or "Movie:" in reply:
        return reply
    for wrong, right in _ML_FIXES:
        reply = reply.replace(wrong, right)
    reply = reply.strip()
    if reply and reply[-1] not in ".!?…😊🎬⭐":
        cut = max(reply.rfind("."), reply.rfind("!"), reply.rfind("?"))
        if cut >= 20:
            reply = reply[:cut + 1].strip()
        else:
            reply = reply.rstrip(",;:-") + "."
    return reply
_orig_ai_sync4 = _ai_sync
def _ai_sync(text: str, user_id=None):
    t = (text or "").strip().lower().strip("?!. ")
    en = _user_language.get(user_id) == "en"
    if any(w in t for w in ("admin", "owner", "boss", "ഉടമസ്ഥൻ", "അഡ്മിൻ")) and any(w in t for w in ("aara", "aaraani", "aaranu", "who", "ആരാ", "ആരാണ്", "name", "account", "para")):
        if en:
            return "Friend, my boss and admin is Rajeesh Raveendra Kamballur (രജീഷ് രവീന്ദ്ര കമ്പല്ലൂർ). You can reach boss here: @RajeeshRaveendra 😊"
        return "സുഹൃത്തേ, എന്റെ ബോസും അഡ്മിനും രജീഷ് രവീന്ദ്ര കമ്പല്ലൂർ ആണ് 😊 ബോസിനെ ഇവിടെ കിട്ടും: @RajeeshRaveendra"
    if t in ("entha", "enthaanu", "എന്താ", "എന്താണ്", "entha vishesham"):
        if en:
            return "All good here, friend 😊 Tell me, which movie are you looking for today?"
        return "എല്ലാം സുഖം തന്നെ സുഹൃത്തേ 😊 പറയൂ, ഇന്ന് ഏത് സിനിമയാണ് വേണ്ടത്?"
    return _complete_reply(_orig_ai_sync4(text, user_id))


# Birthday wishes: /birthday DD-MM set date, bot wishes on the day in user language.
_birthdays = {}
_bday_client = None
_bday_task_started = False
_BDAY_WISH = {
    "ml": "🎂 ജന്മദിനാശംസകൾ സുഹൃത്തേ! 🎉 ഇന്ന് നിന്റെ പ്രത്യേക ദിവസമാണ്. സന്തോഷവും ആരോഗ്യവും നിറഞ്ഞ ഒരു വർഷം ആശംസിക്കുന്നു. RRK Movies-ന്റെ സ്നേഹം എപ്പോഴും കൂടെയുണ്ട്! ❤️",
    "en": "🎂 Happy Birthday, friend! 🎉 Today is your special day. Wishing you a year full of happiness and health. Lots of love from RRK Movies! ❤️",
    "hi": "🎂 जन्मदिन मुबारक हो दोस्त! 🎉 आज आपका खास दिन है। खुशियों और सेहत भरा साल हो। RRK Movies की तरफ से ढेर सारा प्यार! ❤️",
    "ta": "🎂 பிறந்தநாள் வாழ்த்துகள் நண்பா! 🎉 இன்று உன் சிறப்பு நாள். மகிழ்ச்சியும் ஆரோக்கியமும் நிறைந்த ஆண்டு அமையட்டும். RRK Movies அன்புடன்! ❤️",
    "te": "🎂 పుట్టినరోజు శుభాకాంక్షలు స్నేహితుడా! 🎉 ఈరోజు నీ ప్రత్యేక రోజు. సంతోషం, ఆరోగ్యంతో నిండిన సంవత్సరం కావాలి. RRK Movies ప్రేమతో! ❤️",
    "kn": "🎂 ಹುಟ್ಟುಹಬ್ಬದ ಶುಭಾಶಯಗಳು ಗೆಳೆಯಾ! 🎉 ಇಂದು ನಿನ್ನ ವಿಶೇಷ ದಿನ. ಸಂತೋಷ ಮತ್ತು ಆರೋಗ್ಯ ತುಂಬಿದ ವರ್ಷವಾಗಲಿ. RRK Movies ಪ್ರೀತಿಯಿಂದ! ❤️",
    "ar": "🎂 عيد ميلاد سعيد يا صديقي! 🎉 اليوم يومك المميز. أتمنى لك عاماً مليئاً بالسعادة والصحة. مع حب RRK Movies! ❤️",
    "ur": "🎂 سالگرہ مبارک ہو دوست! 🎉 آج آپ کا خاص دن ہے۔ خوشیوں اور صحت بھرا سال ہو۔ RRK Movies کی طرف سے بہت سارا پیار! ❤️",
    "bn": "🎂 শুভ জন্মদিন বন্ধু! 🎉 আজ তোমার বিশেষ দিন। আনন্দ আর সুস্থতায় ভরা বছর হোক। RRK Movies-এর ভালোবাসা রইল! ❤️",
}
def _bday_col():
    try:
        if _lang_col is not None:
            return _lang_col.database["user_birthdays"]
    except Exception:
        pass
    return None
def _bday_load():
    col = _bday_col()
    if col is None:
        return
    try:
        for doc in col.find({}):
            _birthdays[int(doc["_id"])] = doc
    except Exception:
        pass
_bday_load()
def _bday_save(user_id, doc):
    _birthdays[user_id] = doc
    col = _bday_col()
    if col is not None:
        try:
            col.update_one({"_id": user_id}, {"$set": doc}, upsert=True)
        except Exception:
            pass
def _parse_birthday(arg):
    import re as _re
    from datetime import date as _d
    arg = (arg or "").strip().lower()
    months = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6, "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12}
    m = _re.match(r"^(\d{1,2})\s+([a-z]{3,9})(?:\s+(\d{4}))?$", arg)
    if m and m.group(2)[:3] in months:
        day, month = int(m.group(1)), months[m.group(2)[:3]]
    else:
        nums = [int(x) for x in _re.findall(r"\d+", arg)]
        if len(nums) == 2:
            day, month = nums
        elif len(nums) == 3 and nums[0] > 31:
            month, day = nums[1], nums[2]
        elif len(nums) == 3:
            day, month = nums[0], nums[1]
        else:
            return None
    try:
        _d(2024, month, day)
    except Exception:
        return None
    return day, month
async def _bday_wish_now(client, user_id, force=False):
    from datetime import date as _d
    doc = _birthdays.get(user_id)
    if not doc:
        return False
    from datetime import datetime as _dt, timezone as _tz, timedelta as _td2; today = _dt.now(_tz(_td2(hours=4))).date()
    if not force and (doc.get("day") != today.day or doc.get("month") != today.month):
        return False
    if not force and doc.get("wished_year") == today.year:
        return False
    lang = _user_language.get(user_id) or "ml"
    try:
        await client.send_message(user_id, _BDAY_WISH.get(lang, _BDAY_WISH["ml"]))
    except Exception:
        return False
    doc = dict(doc)
    doc["wished_year"] = today.year
    _bday_save(user_id, doc)
    return True
async def _bday_loop():
    while True:
        try:
            if _bday_client is not None:
                for uid in list(_birthdays.keys()):
                    await _bday_wish_now(_bday_client, uid)
        except Exception:
            pass
        await asyncio.sleep(3600)
def _bday_ensure_task(client):
    global _bday_client, _bday_task_started
    _bday_client = client
    if not _bday_task_started:
        _bday_task_started = True
        try:
            asyncio.get_event_loop().create_task(_bday_loop())
        except Exception:
            _bday_task_started = False
@Client.on_message(filters.command(["birthday", "bday"]) & ~filters.bot, group=-2)
async def birthday_cmd(client, message):
    _bday_ensure_task(client)
    user_id = message.from_user.id if message.from_user else None
    lang = _user_language.get(user_id) or "ml"
    parts = (message.text or "").split(None, 1)
    arg = parts[1].strip() if len(parts) > 1 else ""
    if arg.lower() in ("remove", "delete", "off", "clear"):
        _birthdays.pop(user_id, None)
        col = _bday_col()
        if col is not None:
            try:
                col.delete_one({"_id": user_id})
            except Exception:
                pass
        await message.reply_text("Birthday removed സുഹൃത്തേ 😊" if lang == "ml" else "Birthday removed, friend 😊")
        raise StopPropagation
    if not arg:
        doc = _birthdays.get(user_id)
        if doc:
            txt = f"🎂 നിന്റെ birthday: {doc['day']:02d}-{doc['month']:02d} സുഹൃത്തേ. അന്ന് ഞാൻ wish ചെയ്യും കേട്ടോ! മാറ്റാൻ /birthday DD-MM എന്ന് അയക്കൂ." if lang == "ml" else f"🎂 Your birthday: {doc['day']:02d}-{doc['month']:02d}, friend. I will wish you on that day! To change it, send /birthday DD-MM."
        else:
            txt = "🎂 സുഹൃത്തേ, നിന്റെ birthday set ചെയ്യാൻ /birthday DD-MM എന്ന് അയക്കൂ. ഉദാഹരണം: /birthday 16-12. അന്ന് നിന്റെ language-ൽ ഞാൻ wish ചെയ്യും!" if lang == "ml" else "🎂 Friend, set your birthday with /birthday DD-MM. Example: /birthday 16-12. I will wish you on that day in your language!"
        await message.reply_text(txt)
        raise StopPropagation
    parsed = _parse_birthday(arg)
    if not parsed:
        await message.reply_text("സുഹൃത്തേ, date മനസ്സിലായില്ല. /birthday DD-MM എന്ന് അയക്കൂ, ഉദാഹരണം /birthday 16-12 😊" if lang == "ml" else "Friend, I could not understand that date. Send /birthday DD-MM, example /birthday 16-12 😊")
        raise StopPropagation
    day, month = parsed
    _bday_save(user_id, {"day": day, "month": month, "wished_year": 0})
    await message.reply_text(f"🎂 Birthday set സുഹൃത്തേ: {day:02d}-{month:02d}. അന്ന് നിന്റെ language-ൽ ഞാൻ wish ചെയ്യും കേട്ടോ! ❤️" if lang == "ml" else f"🎂 Birthday set, friend: {day:02d}-{month:02d}. I will wish you on that day in your language! ❤️")
    await _bday_wish_now(client, user_id)
    raise StopPropagation


# Mark wished before sending so handler + hourly loop cannot wish twice.
async def _bday_wish_now(client, user_id, force=False):
    from datetime import datetime as _dt, timezone as _tz, timedelta as _td2
    doc = _birthdays.get(user_id)
    if not doc:
        return False
    today = _dt.now(_tz(_td2(hours=4))).date()
    if not force and (doc.get("day") != today.day or doc.get("month") != today.month):
        return False
    if not force and doc.get("wished_year") == today.year:
        return False
    doc = dict(doc)
    doc["wished_year"] = today.year
    _bday_save(user_id, doc)
    lang = _user_language.get(user_id) or "ml"
    try:
        await client.send_message(user_id, _BDAY_WISH.get(lang, _BDAY_WISH["ml"]))
    except Exception:
        doc["wished_year"] = 0
        _bday_save(user_id, doc)
        return False
    return True


# Never use the removed pet name in any reply; friendly neutral instead.
_ML_FIXES += [("ചക്കരേ", "സുഹൃത്തേ"), ("ചക്കര", "സുഹൃത്ത്"), ("chakkare", "friend"), ("Chakkare", "Friend")]
_orig_prepare_tts = _prepare_tts
def _prepare_tts(text, user_id=None):
    text = (text or "").replace("ചക്കരേ", "സുഹൃത്തേ").replace("ചക്കര", "സുഹൃത്ത്")
    return _orig_prepare_tts(text, user_id)
_orig_fix_name = _fix_name
def _fix_name(text):
    return _orig_fix_name(text).replace("ചക്കരേ", "സുഹൃത്തേ").replace("ചക്കര", "സുഹൃത്ത്").replace("Chakkare", "Friend")


# ---- RRK film quiz competition (/quiz, /score) ----
# One active question per chat; first correct tap wins 1 point.
_QUIZ = [
    ('"പോ മോനേ ദിനേശാ" എന്ന dialogue ഏത് സിനിമയിലേതാണ്?', ['നരസിംഹം', 'ആറാം തമ്പുരാൻ', 'ദേവാസുരം', 'സ്ഫടികം']),
    ('"അങ്ങനെ പവനായി ശവമായി" എന്ന dialogue ഏത് സിനിമയിലേതാണ്?', ['നാടോടിക്കാറ്റ്', 'പട്ടണപ്രവേശം', 'അക്കരെ അക്കരെ അക്കരെ', 'വരവേൽപ്പ്']),
    ('മണിച്ചിത്രത്താഴ് സംവിധാനം ചെയ്തത് ആരാണ്?', ['ഫാസിൽ', 'പ്രിയദർശൻ', 'സിബി മലയിൽ', 'ലോഹിതദാസ്']),
    ('പ്രേമം എന്ന സിനിമയിൽ ജോർജ് ആയി അഭിനയിച്ചത് ആരാണ്?', ['നിവിൻ പോളി', 'ദുൽഖർ സൽമാൻ', 'ടൊവിനോ തോമസ്', 'ഫഹദ് ഫാസിൽ']),
    ('"സവാരി ഗിരി ഗിരി" എന്ന dialogue ഏത് സിനിമയിലേതാണ്?', ['യോദ്ധ', 'മിഥുനം', 'കിലുക്കം', 'ചിത്രം']),
    ('സ്ഫടികം സംവിധാനം ചെയ്തത് ആരാണ്?', ['ഭദ്രൻ', 'ഫാസിൽ', 'പ്രിയദർശൻ', 'സിബി മലയിൽ']),
    ('കിരീടം സംവിധാനം ചെയ്തത് ആരാണ്?', ['സിബി മലയിൽ', 'ഭരതൻ', 'പത്മരാജൻ', 'ഹരിഹരൻ']),
    ('ദേവാസുരം സംവിധാനം ചെയ്തത് ആരാണ്?', ['ഐ.വി. ശശി', 'ഷാജി കൈലാസ്', 'ജോഷി', 'ഭദ്രൻ']),
    ('ആറാം തമ്പുരാൻ സംവിധാനം ചെയ്തത് ആരാണ്?', ['ഷാജി കൈലാസ്', 'ഐ.വി. ശശി', 'ജോഷി', 'ഫാസിൽ']),
    ('ചിത്രം സംവിധാനം ചെയ്തത് ആരാണ്?', ['പ്രിയദർശൻ', 'സത്യൻ അന്തിക്കാട്', 'കമൽ', 'ഫാസിൽ']),
    ('മലയാളത്തിലെ ആദ്യ ശബ്ദചിത്രം ഏതാണ്?', ['ബാലൻ', 'വിഗതകുമാരൻ', 'മാർത്താണ്ഡവർമ്മ', 'നീലക്കുയിൽ']),
    ('ചെമ്മീൻ പുറത്തിറങ്ങിയ വർഷം ഏതാണ്?', ['1965', '1955', '1975', '1985']),
    ('മണിച്ചിത്രത്താഴ് പുറത്തിറങ്ങിയ വർഷം ഏതാണ്?', ['1993', '1989', '1997', '2001']),
    ('പ്രേമം പുറത്തിറങ്ങിയ വർഷം ഏതാണ്?', ['2015', '2013', '2017', '2019']),
    ('ദൃശ്യം സംവിധാനം ചെയ്തത് ആരാണ്?', ['ജീത്തു ജോസഫ്', 'ദിലീഷ് പോത്തൻ', 'അൻവർ റഷീദ്', 'ആഷിക് അബു']),
    ('ദൃശ്യം എന്ന സിനിമയിൽ ജോർജ്കുട്ടി ആയി അഭിനയിച്ചത് ആരാണ്?', ['മോഹൻലാൽ', 'മമ്മൂട്ടി', 'സുരേഷ് ഗോപി', 'ജയറാം']),
    ('ബാംഗ്ലൂർ ഡേയ്സ് സംവിധാനം ചെയ്തത് ആരാണ്?', ['അഞ്ജലി മേനോൻ', 'അൻവർ റഷീദ്', 'സമീർ താഹിർ', 'അൽഫോൺസ് പുത്രൻ']),
    ('ഉസ്താദ് ഹോട്ടൽ സംവിധാനം ചെയ്തത് ആരാണ്?', ['അൻവർ റഷീദ്', 'അഞ്ജലി മേനോൻ', 'ലാൽ ജോസ്', 'കമൽ']),
    ('തട്ടത്തിൻ മറയത്ത് സംവിധാനം ചെയ്തത് ആരാണ്?', ['വിനീത് ശ്രീനിവാസൻ', 'ധ്യാൻ ശ്രീനിവാസൻ', 'ബേസിൽ ജോസഫ്', 'ഗിരീഷ് എ.ഡി.']),
    ('ഒരു വടക്കൻ വീരഗാഥ സംവിധാനം ചെയ്തത് ആരാണ്?', ['ഹരിഹരൻ', 'ഭരതൻ', 'പത്മരാജൻ', 'ഐ.വി. ശശി']),
    ('ഒരു വടക്കൻ വീരഗാഥയിൽ ചന്തു ആയി അഭിനയിച്ചത് ആരാണ്?', ['മമ്മൂട്ടി', 'മോഹൻലാൽ', 'സുരേഷ് ഗോപി', 'ജയറാം']),
    ('താഴ്വാരം സംവിധാനം ചെയ്തത് ആരാണ്?', ['ഭരതൻ', 'പത്മരാജൻ', 'ഹരിഹരൻ', 'കെ.ജി. ജോർജ്']),
    ('തൂവാനത്തുമ്പികൾ സംവിധാനം ചെയ്തത് ആരാണ്?', ['പത്മരാജൻ', 'ഭരതൻ', 'കെ.ജി. ജോർജ്', 'അരവിന്ദൻ']),
    ('മിഥുനം സംവിധാനം ചെയ്തത് ആരാണ്?', ['പ്രിയദർശൻ', 'സത്യൻ അന്തിക്കാട്', 'കമൽ', 'സിബി മലയിൽ']),
    ('ഹിസ് ഹൈനസ് അബ്ദുള്ള സംവിധാനം ചെയ്തത് ആരാണ്?', ['സിബി മലയിൽ', 'ഫാസിൽ', 'കമൽ', 'ലോഹിതദാസ്']),
    ('ഗോഡ്ഫാദർ സംവിധാനം ചെയ്തത് ആരാണ്?', ['സിദ്ദീഖ്-ലാൽ', 'റാഫി-മെക്കാർട്ടിൻ', 'പ്രിയദർശൻ', 'തുളസീദാസ്']),
    ('ഇൻ ഹരിഹർ നഗറിൽ മഹാദേവൻ ആയി അഭിനയിച്ചത് ആരാണ്?', ['മുകേഷ്', 'സിദ്ദിഖ്', 'ജഗദീഷ്', 'അശോകൻ']),
    ('പഞ്ചാബി ഹൗസ് സംവിധാനം ചെയ്തത് ആരാണ്?', ['റാഫി-മെക്കാർട്ടിൻ', 'സിദ്ദീഖ്-ലാൽ', 'തുളസീദാസ്', 'ഷാഫി']),
    ('മീശമാധവൻ സംവിധാനം ചെയ്തത് ആരാണ്?', ['ലാൽ ജോസ്', 'കമൽ', 'സത്യൻ അന്തിക്കാട്', 'റോഷൻ ആൻഡ്രൂസ്']),
    ('ഉദയനാണ് താരം സംവിധാനം ചെയ്തത് ആരാണ്?', ['റോഷൻ ആൻഡ്രൂസ്', 'ലാൽ ജോസ്', 'അൻവർ റഷീദ്', 'ബ്ലെസ്സി']),
    ('ട്രാഫിക് സംവിധാനം ചെയ്തത് ആരാണ്?', ['രാജേഷ് പിള്ള', 'ആഷിക് അബു', 'സമീർ താഹിർ', 'അൻവർ റഷീദ്']),
    ('ആമേൻ സംവിധാനം ചെയ്തത് ആരാണ്?', ['ലിജോ ജോസ് പെല്ലിശ്ശേരി', 'ദിലീഷ് പോത്തൻ', 'മധു സി. നാരായണൻ', 'ഗിരീഷ് എ.ഡി.']),
    ('മഹേഷിന്റെ പ്രതികാരം സംവിധാനം ചെയ്തത് ആരാണ്?', ['ദിലീഷ് പോത്തൻ', 'ലിജോ ജോസ് പെല്ലിശ്ശേരി', 'സക്കറിയ', 'ബേസിൽ ജോസഫ്']),
    ('കുമ്പളങ്ങി നൈറ്റ്സ് സംവിധാനം ചെയ്തത് ആരാണ്?', ['മധു സി. നാരായണൻ', 'ദിലീഷ് പോത്തൻ', 'ആഷിക് അബു', 'ഗിരീഷ് എ.ഡി.']),
    ('വൈറസ് സംവിധാനം ചെയ്തത് ആരാണ്?', ['ആഷിക് അബു', 'അൻവർ റഷീദ്', 'രാജീവ് രവി', 'ദിലീഷ് പോത്തൻ']),
    ('ജോസഫ് സംവിധാനം ചെയ്തത് ആരാണ്?', ['എം. പദ്മകുമാർ', 'ജീത്തു ജോസഫ്', 'മിഥുൻ മാനുവൽ തോമസ്', 'ദിനേശ് പള്ളത്ത്']),
]
_quiz_active = {}
_quiz_last = {}
_quiz_mem = {}
def _quiz_col():
    try:
        return _lang_col.database['quiz_scores'] if _lang_col is not None else None
    except Exception:
        return None


def _quiz_name(user):
    name = (getattr(user, 'first_name', None) or 'സുഹൃത്തേ').strip()
    return name.replace('<', '').replace('>', '').replace('&', '') or 'സുഹൃത്തേ'


def _quiz_add_point(uid, name):
    cur = _quiz_mem.get(uid, [name, 0])
    cur[0] = name or cur[0]
    cur[1] += 1
    _quiz_mem[uid] = cur
    col = _quiz_col()
    if col is not None:
        try:
            col.update_one({'_id': uid}, {'$inc': {'points': 1}, '$set': {'name': cur[0]}}, upsert=True)
            print('[quiz] score storage: mongodb')
            return
        except Exception:
            pass
    print('[quiz] score storage: memory fallback')


def _quiz_top():
    col = _quiz_col()
    if col is not None:
        try:
            rows = [(d.get('name') or 'സുഹൃത്തേ', int(d.get('points') or 0)) for d in col.find().sort('points', -1).limit(10)]
            if rows:
                return rows
        except Exception:
            pass
    return sorted([(v[0], v[1]) for v in _quiz_mem.values()], key=lambda x: -x[1])[:10]


async def _quiz_expire(client, chat_id, msg_id):
    await asyncio.sleep(120)
    st = _quiz_active.get(chat_id)
    if not st or st.get('msg_id') != msg_id:
        return
    _quiz_active.pop(chat_id, None)
    try:
        pass  # timeout: reveal answer and STOP, Film Quiz button restarts
        await client.edit_message_text(chat_id, msg_id, '⏰ സമയം കഴിഞ്ഞു സുഹൃത്തേ! 😅 "കാത്തിരിക്കൂ, കാണാം" — അടുത്ത ചോദ്യത്തിൽ നോക്കാം.\n✅ ശരിയുത്തരം: ' + st['answer'] + '\n🎬 വീണ്ടും കളിക്കാൻ Film Quiz button അമർത്തൂ!', reply_markup=_quiz_start_markup())
    except Exception:
        pass
@Client.on_message(filters.command('quiz') & (filters.group | filters.private) & filters.incoming, group=-2)
async def quiz_cmd(client, message):
    if message.chat.id < 0:  # quiz private chat only: silently ignore groups
        raise StopPropagation
    chat_id = message.chat.id
    # /quiz while active: skip straight to the next question (no waiting).
    idx = _quiz_pick(chat_id)  # daily rotation, no repeats same day
    question, opts = _QUIZ[idx]
    options = list(opts)
    random.shuffle(options)
    buttons = [[InlineKeyboardButton(options[i], callback_data='quiz:' + str(i)), InlineKeyboardButton(options[i + 1], callback_data='quiz:' + str(i + 1))] for i in (0, 2)]
    sent = await message.reply_text('🎬 RRK Film Quiz സുഹൃത്തേ! 😎\n\n❓ ' + question + '\n\n👇 ശരിയുത്തരം തിരഞ്ഞെടുക്കൂ — ആദ്യം ശരി പറയുന്നയാൾക്ക് 1 point! 🏆 (2 മിനിറ്റ് സമയം)', quote=True, reply_markup=InlineKeyboardMarkup(buttons))
    _quiz_active[chat_id] = {'question': question, 'options': options, 'answer': opts[0], 'tried': set(), 'expires': time.time() + 120, 'msg_id': sent.id}
    asyncio.create_task(_quiz_expire(client, chat_id, sent.id))
    raise StopPropagation


@Client.on_callback_query(filters.regex('^quiz:'), group=-2)
async def quiz_cb(client, query):
    chat_id = query.message.chat.id if query.message else None
    if chat_id is not None and chat_id < 0:  # quiz private chat only
        await query.answer()
        raise StopPropagation
    st = _quiz_active.get(chat_id)
    if not st or not query.message or st.get('msg_id') != query.message.id or time.time() >= st['expires']:
        await query.answer('സുഹൃത്തേ, ഈ ചോദ്യം കഴിഞ്ഞു 😅 പുതിയതിന് /quiz അയക്കൂ!', show_alert=True)
        raise StopPropagation
    uid = query.from_user.id if query.from_user else 0
    if uid in st['tried']:
        await query.answer('സുഹൃത്തേ, ഈ ചോദ്യത്തിൽ നിങ്ങൾ ഇതിനകം ഉത്തരം പറഞ്ഞു 😅 അടുത്തതിൽ നോക്കാം!', show_alert=True)
        raise StopPropagation
    try:
        choice = st['options'][int(query.data.split(':')[1])]
    except Exception:
        _wname = _quiz_name(query.from_user)
        await query.answer('പ്രിയ ' + _wname + ', സാരമില്ല, ഉത്തരം തെറ്റിപ്പോയി 😊\nഅടുത്ത ചോദ്യത്തിൽ നന്നായി ചെയ്യാം.', show_alert=True)
        raise StopPropagation
    if choice != st['answer']:
        _quiz_active.pop(chat_id, None)
        _wname = _quiz_name(query.from_user)
        await query.answer('പ്രിയ ' + _wname + ', സാരമില്ല, ഉത്തരം തെറ്റിപ്പോയി 😊\nഅടുത്ത ചോദ്യത്തിൽ നന്നായി ചെയ്യാം.', show_alert=True)
        await _quiz_wrong_next(client, query, st)
        raise StopPropagation
    _quiz_active.pop(chat_id, None)
    name = _quiz_name(query.from_user)
    _quiz_add_point(uid, name)
    await _quiz_next(client, query.message)
    await query.answer('പ്രിയ ' + name + ', വളരെ നന്നായി! ഉത്തരം ശരിയാണ് ✅\nഒരു point കൂടി കിട്ടി, അഭിനന്ദനങ്ങൾ!')
    try:
        await query.message.edit_text('🎬 RRK Film Quiz\n\n❓ ' + st['question'] + '\n\nപ്രിയ ' + name + ', വളരെ നന്നായി! ഉത്തരം ശരിയാണ് ✅\nഒരു point കൂടി കിട്ടി, അഭിനന്ദനങ്ങൾ!\n✅ ശരിയുത്തരം: ' + st['answer'])
    except Exception:
        pass
    raise StopPropagation


@Client.on_message(filters.command('score') & (filters.group | filters.private) & filters.incoming, group=-2)
async def quiz_score_cmd(client, message):
    if message.chat.id < 0:  # quiz private chat only: silently ignore groups
        raise StopPropagation
    rows = await asyncio.to_thread(_quiz_top)
    if not rows:
        await message.reply_text('🏆 സുഹൃത്തേ, ഇതുവരെ ആരും point നേടിയിട്ടില്ല 😄 "എന്താ കഥ" — /quiz തുടങ്ങി ആദ്യത്തെ point നിങ്ങൾ എടുക്കൂ! 🎬', quote=True)
        raise StopPropagation
    medals = ['🥇', '🥈', '🥉']
    lines = ['🏆 RRK Quiz Scoreboard സുഹൃത്തേ! 😎 "അമ്പട കേമാ" എന്ന് പറയേണ്ടവർ ഇവരാണ്:']
    for i, (name, points) in enumerate(rows, 1):
        lines.append((medals[i - 1] if i <= 3 else '⭐') + ' ' + str(i) + '. ' + name + ' — ' + str(points) + ' point')
    lines.append('🎬 അടുത്ത ചോദ്യത്തിന് /quiz അയക്കൂ സുഹൃത്തേ!')
    await message.reply_text('\n'.join(lines), quote=True)
    raise StopPropagation



@Client.on_callback_query(filters.regex(r"^quiz_start$"), group=-2)
async def quiz_start_cb(client, query):
    # Film Quiz button in the private /start menu; quiz is private only.
    await query.answer()
    if not query.message or query.message.chat.id < 0:
        raise StopPropagation
    try:
        await quiz_cmd(client, query.message)
    except StopPropagation:
        pass
    raise StopPropagation


async def _quiz_next(client, message):
    # Send the next quiz question immediately (no waiting).
    try:
        await quiz_cmd(client, message)
    except StopPropagation:
        pass


async def _quiz_wrong_next(client, query, st):
    # Wrong answer: reveal the correct answer, then next question at once.
    _wname = _quiz_name(query.from_user)
    try:
        await query.message.edit_text('🎬 RRK Film Quiz\n\n❓ ' + st['question'] + '\n\nപ്രിയ ' + _wname + ', സാരമില്ല, ഉത്തരം തെറ്റിപ്പോയി 😊\nഅടുത്ത ചോദ്യത്തിൽ നന്നായി ചെയ്യാം.\n✅ ശരിയുത്തരം: ' + st['answer'] + '\n🎬 അടുത്ത ചോദ്യം ഇതാ!')
    except Exception:
        pass
    await _quiz_next(client, query.message)


async def _quiz_timeout_next(client, chat_id, msg_id):
    # Timeout: send the next question immediately.
    try:
        msg = await client.get_messages(chat_id, msg_id)
        await _quiz_next(client, msg)
    except Exception:
        pass


def _quiz_start_markup():
    return InlineKeyboardMarkup([[InlineKeyboardButton('🎬 Film Quiz', callback_data='quiz_start')]])


_quiz_deck = {}


def _quiz_pick(chat_id):
    # Daily rotation: a fresh shuffled deck each day (Asia/Dubai date),
    # no repeats the same day until the whole bank is exhausted.
    # The remaining deck is saved in Mongo so restarts do not repeat either.
    from datetime import datetime, timezone, timedelta
    today = datetime.now(timezone(timedelta(hours=4))).date().isoformat()
    for key in list(_quiz_deck):
        if key[1] != today:
            del _quiz_deck[key]
    key = (chat_id, today)
    deck = _quiz_deck.get(key)
    col = None
    try:
        col = _lang_col.database['quiz_decks'] if _lang_col is not None else None
    except Exception:
        col = None
    if deck is None and col is not None:
        try:
            doc = col.find_one({'_id': str(chat_id) + ':' + today})
            if doc and isinstance(doc.get('deck'), list):
                deck = [i for i in doc['deck'] if isinstance(i, int) and 0 <= i < len(_QUIZ)]
        except Exception:
            deck = None
    if deck is None:
        deck = list(range(len(_QUIZ)))
        random.Random(today + ':' + str(chat_id)).shuffle(deck)
    if not deck:
        deck = list(range(len(_QUIZ)))
        random.shuffle(deck)
    if len(deck) > 1 and deck[-1] == _quiz_last.get(chat_id):
        deck[-1], deck[-2] = deck[-2], deck[-1]
    idx = deck.pop()
    _quiz_last[chat_id] = idx
    _quiz_deck[key] = deck
    if col is not None:
        try:
            col.update_one({'_id': str(chat_id) + ':' + today}, {'$set': {'deck': deck, 'date': today}}, upsert=True)
        except Exception:
            pass
    return idx


# Expanded question bank (daily rotation in _quiz_pick; first option is correct).
_QUIZ += [
    ('കിലുക്കം സംവിധാനം ചെയ്തത് ആര്?', ['പ്രിയദർശൻ', 'സത്യൻ അന്തിക്കാട്', 'കമൽ', 'ഫാസിൽ']),
    ('നാടോടിക്കാറ്റ് സംവിധാനം ചെയ്തത് ആര്?', ['സത്യൻ അന്തിക്കാട്', 'പ്രിയദർശൻ', 'കമൽ', 'സിബി മലയിൽ']),
    ('പട്ടണപ്രവേശം സംവിധാനം ചെയ്തത് ആര്?', ['സത്യൻ അന്തിക്കാട്', 'പ്രിയദർശൻ', 'ജോഷി', 'ഭരതൻ']),
    ('വെള്ളാനകളുടെ നാട് സംവിധാനം ചെയ്തത് ആര്?', ['പ്രിയദർശൻ', 'സത്യൻ അന്തിക്കാട്', 'കമൽ', 'ഐ.വി. ശശി']),
    ('ആര്യൻ സംവിധാനം ചെയ്തത് ആര്?', ['പ്രിയദർശൻ', 'ജോഷി', 'ഷാജി കൈലാസ്', 'രഞ്ജിത്ത്']),
    ('കളിയാട്ടം സംവിധാനം ചെയ്തത് ആര്?', ['ജയരാജ്', 'ഭരതൻ', 'കമൽ', 'ലാൽ ജോസ്']),
    ('ദേശാടനം സംവിധാനം ചെയ്തത് ആര്?', ['ജയരാജ്', 'ഷാജി എൻ. കരുണ്', 'അടൂർ ഗോപാലകൃഷ്ണൻ', 'ജി. അരവിന്ദൻ']),
    ('വാനപ്രസ്ഥം സംവിധാനം ചെയ്തത് ആര്?', ['ഷാജി എൻ. കരുണ്', 'ജയരാജ്', 'ഭരതൻ', 'കെ.ജി. ജോർജ്']),
    ('പിറവി സംവിധാനം ചെയ്തത് ആര്?', ['ഷാജി എൻ. കരുണ്', 'അടൂർ ഗോപാലകൃഷ്ണൻ', 'ജി. അരവിന്ദൻ', 'ടി.വി. ചന്ദ്രൻ']),
    ('എലിപ്പത്തായം സംവിധാനം ചെയ്തത് ആര്?', ['അടൂർ ഗോപാലകൃഷ്ണൻ', 'ജി. അരവിന്ദൻ', 'ഷാജി എൻ. കരുണ്', 'കെ.ജി. ജോർജ്']),
    ('കൊടിയേറ്റം സംവിധാനം ചെയ്തത് ആര്?', ['അടൂർ ഗോപാലകൃഷ്ണൻ', 'ഭരതൻ', 'പത്മരാജൻ', 'ജി. അരവിന്ദൻ']),
    ('മതിലുകൾ സംവിധാനം ചെയ്തത് ആര്?', ['അടൂർ ഗോപാലകൃഷ്ണൻ', 'ഷാജി എൻ. കരുണ്', 'ജയരാജ്', 'കമൽ']),
    ('ചിദംബരം സംവിധാനം ചെയ്തത് ആര്?', ['ജി. അരവിന്ദൻ', 'അടൂർ ഗോപാലകൃഷ്ണൻ', 'ഭരതൻ', 'കെ.ജി. ജോർജ്']),
    ('പോക്കുവെയിൽ സംവിധാനം ചെയ്തത് ആര്?', ['ജി. അരവിന്ദൻ', 'ഷാജി എൻ. കരുണ്', 'ടി.വി. ചന്ദ്രൻ', 'ജയരാജ്']),
    ('അമരം സംവിധാനം ചെയ്തത് ആര്?', ['ഭരതൻ', 'കമൽ', 'സിബി മലയിൽ', 'ലോഹിതദാസ്']),
    ('വൈശാലി സംവിധാനം ചെയ്തത് ആര്?', ['ഭരതൻ', 'പത്മരാജൻ', 'കെ.ജി. ജോർജ്', 'ഐ.വി. ശശി']),
    ('നമുക്ക് പാർക്കാൻ മുന്തിരിത്തോപ്പുകൾ സംവിധാനം ചെയ്തത് ആര്?', ['പത്മരാജൻ', 'ഭരതൻ', 'കെ.ജി. ജോർജ്', 'സത്യൻ അന്തിക്കാട്']),
    ('ഇന്നലെ സംവിധാനം ചെയ്തത് ആര്?', ['പത്മരാജൻ', 'കമൽ', 'സിബി മലയിൽ', 'ഫാസിൽ']),
    ('മൂന്നാം പക്കം സംവിധാനം ചെയ്തത് ആര്?', ['പത്മരാജൻ', 'ഭരതൻ', 'സത്യൻ അന്തിക്കാട്', 'കമൽ']),
    ('അടിമകൾ ഉടമകൾ സംവിധാനം ചെയ്തത് ആര്?', ['ഐ.വി. ശശി', 'ജോഷി', 'ഷാജി കൈലാസ്', 'പ്രിയദർശൻ']),
    ('ആവനാഴി സംവിധാനം ചെയ്തത് ആര്?', ['ഐ.വി. ശശി', 'ജോഷി', 'കെ. മധു', 'ഷാജി കൈലാസ്']),
    ('ഇൻസ്പെക്ടർ ബൽറാം സംവിധാനം ചെയ്തത് ആര്?', ['ഐ.വി. ശശി', 'ജോഷി', 'കെ. മധു', 'രഞ്ജിത്ത്']),
    ('ലേലം സംവിധാനം ചെയ്തത് ആര്?', ['ജോഷി', 'ഷാജി കൈലാസ്', 'രഞ്ജിത്ത്', 'ഐ.വി. ശശി']),
    ('പത്രം സംവിധാനം ചെയ്തത് ആര്?', ['ജോഷി', 'ഷാജി കൈലാസ്', 'കെ. മധു', 'ലാൽ ജോസ്']),
    ('ന്യൂ ഡൽഹി സംവിധാനം ചെയ്തത് ആര്?', ['ജോഷി', 'ഐ.വി. ശശി', 'പ്രിയദർശൻ', 'ഷാജി കൈലാസ്']),
    ('കമ്മീഷണർ സംവിധാനം ചെയ്തത് ആര്?', ['ഷാജി കൈലാസ്', 'ജോഷി', 'രഞ്ജിത്ത്', 'കെ. മധു']),
    ('ഏകലവ്യൻ സംവിധാനം ചെയ്തത് ആര്?', ['ഷാജി കൈലാസ്', 'ജോഷി', 'ഐ.വി. ശശി', 'രഞ്ജിത്ത്']),
    ('വല്യേട്ടൻ സംവിധാനം ചെയ്തത് ആര്?', ['ഷാജി കൈലാസ്', 'രഞ്ജിത്ത്', 'ജോഷി', 'ലാൽ ജോസ്']),
    ('നരസിംഹം സംവിധാനം ചെയ്തത് ആര്?', ['ഷാജി കൈലാസ്', 'രഞ്ജിത്ത്', 'ജോഷി', 'പ്രിയദർശൻ']),
    ('രാവണപ്രഭു സംവിധാനം ചെയ്തത് ആര്?', ['രഞ്ജിത്ത്', 'ഷാജി കൈലാസ്', 'ജോഷി', 'ലാൽ ജോസ്']),
    ('ക്ലാസ്മേറ്റ്സ് സംവിധാനം ചെയ്തത് ആര്?', ['ലാൽ ജോസ്', 'കമൽ', 'സത്യൻ അന്തിക്കാട്', 'അൻവർ റഷീദ്']),
    ('അറബിക്കഥ സംവിധാനം ചെയ്തത് ആര്?', ['ലാൽ ജോസ്', 'കമൽ', 'രഞ്ജിത്ത്', 'സലിം അഹമ്മദ്']),
    ('ഡയമണ്ട് നെക്ലേസ് സംവിധാനം ചെയ്തത് ആര്?', ['ലാൽ ജോസ്', 'അൻവർ റഷീദ്', 'ആഷിഖ് അബു', 'സമീർ താഹിർ']),
    ('ചാപ്പാ കുരിശ് സംവിധാനം ചെയ്തത് ആര്?', ['സമീർ താഹിർ', 'ആഷിഖ് അബു', 'അൻവർ റഷീദ്', 'ദിലീഷ് പോത്തൻ']),
    ('സുഡാനി ഫ്രം നൈജീരിയ സംവിധാനം ചെയ്തത് ആര്?', ['സക്കറിയ', 'മുഹ്സിൻ പരാരി', 'ഗിരീഷ് എ.ഡി.', 'ഖാലിദ് റഹ്മാൻ']),
    ('ഹോം സംവിധാനം ചെയ്തത് ആര്?', ['റോജിൻ തോമസ്', 'ഗിരീഷ് എ.ഡി.', 'ദിലീഷ് പോത്തൻ', 'സച്ചി']),
    ('മിന്നൽ മുരളി സംവിധാനം ചെയ്തത് ആര്?', ['ബേസിൽ ജോസഫ്', 'ഗിരീഷ് എ.ഡി.', 'ദിലീഷ് പോത്തൻ', 'അമൽ നീരദ്']),
    ('നായാട്ട് സംവിധാനം ചെയ്തത് ആര്?', ['മാർട്ടിൻ പ്രക്കാട്ട്', 'ദിലീഷ് പോത്തൻ', 'സച്ചി', 'ലിജോ ജോസ് പെല്ലിശ്ശേരി']),
    ('അയ്യപ്പനും കോശിയും സംവിധാനം ചെയ്തത് ആര്?', ['സച്ചി', 'മാർട്ടിൻ പ്രക്കാട്ട്', 'രഞ്ജിത്ത്', 'ഷാജി കൈലാസ്']),
    ('ഡ്രൈവിങ് ലൈസൻസ് സംവിധാനം ചെയ്തത് ആര്?', ['ലാൽ ജൂനിയർ', 'സച്ചി', 'മിഥുൻ മാനുവൽ തോമസ്', 'ജീൻ പോൾ ലാൽ']),
    ('കുറുപ്പ് സംവിധാനം ചെയ്തത് ആര്?', ['ശ്രീനാഥ് രാജേന്ദ്രൻ', 'അമൽ നീരദ്', 'രാഹുൽ സദാശിവൻ', 'ദിലീഷ് പോത്തൻ']),
    ('ഭീഷ്മപർവ്വം സംവിധാനം ചെയ്തത് ആര്?', ['അമൽ നീരദ്', 'രഞ്ജിത്ത്', 'ഷാജി കൈലാസ്', 'ജോഷി']),
    ('ബിഗ് ബി സംവിധാനം ചെയ്തത് ആര്?', ['അമൽ നീരദ്', 'അൻവർ റഷീദ്', 'ആഷിഖ് അബു', 'ലാൽ ജോസ്']),
    ('ഇയ്യോബിന്റെ പുസ്തകം സംവിധാനം ചെയ്തത് ആര്?', ['അമൽ നീരദ്', 'ലിജോ ജോസ് പെല്ലിശ്ശേരി', 'ദിലീഷ് പോത്തൻ', 'സമീർ താഹിർ']),
    ('2018 എന്ന ചിത്രം സംവിധാനം ചെയ്തത് ആര്?', ['ജൂഡ് ആന്തണി ജോസഫ്', 'മിഥുൻ മാനുവൽ തോമസ്', 'ജിത്തു മാധവൻ', 'ചിദംബരം']),
    ('ആവേശം സംവിധാനം ചെയ്തത് ആര്?', ['ജിത്തു മാധവൻ', 'ഗിരീഷ് എ.ഡി.', 'ഖാലിദ് റഹ്മാൻ', 'ബേസിൽ ജോസഫ്']),
    ('മഞ്ഞുമ്മൽ ബോയ്സ് സംവിധാനം ചെയ്തത് ആര്?', ['ചിദംബരം', 'ജിത്തു മാധവൻ', 'ഗിരീഷ് എ.ഡി.', 'രാഹുൽ സദാശിവൻ']),
    ('പ്രേമലു സംവിധാനം ചെയ്തത് ആര്?', ['ഗിരീഷ് എ.ഡി.', 'ബേസിൽ ജോസഫ്', 'വിനീത് ശ്രീനിവാസൻ', 'ജിത്തു മാധവൻ']),
    ('കിഷ്കിന്ധാ കാണ്ഡം സംവിധാനം ചെയ്തത് ആര്?', ['ദിൻജിത്ത് അയ്യത്താൻ', 'രാഹുൽ സദാശിവൻ', 'ചിദംബരം', 'ജിതിൻ ലാൽ']),
    ('കളിയാട്ടത്തിൽ പെരുമലയനായി അഭിനയിച്ചത് ആര്?', ['സുരേഷ് ഗോപി', 'മമ്മൂട്ടി', 'മോഹൻലാൽ', 'മുരളി']),
    ('അമരത്തിൽ അച്ചൂട്ടിയായി അഭിനയിച്ചത് ആര്?', ['മമ്മൂട്ടി', 'മോഹൻലാൽ', 'സുരേഷ് ഗോപി', 'മുരളി']),
    ('കിരീടത്തിൽ സേതുമാധവനായി അഭിനയിച്ചത് ആര്?', ['മോഹൻലാൽ', 'മമ്മൂട്ടി', 'സുരേഷ് ഗോപി', 'ജയറാം']),
    ('ചിത്രത്തിൽ വിഷ്ണുവായി അഭിനയിച്ചത് ആര്?', ['മോഹൻലാൽ', 'ജയറാം', 'മുകേഷ്', 'സിദ്ദിഖ്']),
    ('സ്ഫടികത്തിൽ തോമാച്ചനായി അഭിനയിച്ചത് ആര്?', ['മോഹൻലാൽ', 'മമ്മൂട്ടി', 'സുരേഷ് ഗോപി', 'തിലകൻ']),
    ('ആറാം തമ്പുരാനിൽ ജഗന്നാഥനായി അഭിനയിച്ചത് ആര്?', ['മോഹൻലാൽ', 'മമ്മൂട്ടി', 'സുരേഷ് ഗോപി', 'മനോജ് കെ. ജയൻ']),
    ('നരസിംഹത്തിൽ ഇന്ദുചൂഡനായി അഭിനയിച്ചത് ആര്?', ['മോഹൻലാൽ', 'മമ്മൂട്ടി', 'സുരേഷ് ഗോപി', 'ജഗതി ശ്രീകുമാർ']),
    ('വല്യേട്ടനിൽ അറയ്ക്കൽ മാധവനുണ്ണിയായി അഭിനയിച്ചത് ആര്?', ['മമ്മൂട്ടി', 'മോഹൻലാൽ', 'സുരേഷ് ഗോപി', 'സായി കുമാർ']),
    ('കമ്മീഷണറിൽ ഭരത്ചന്ദ്രനായി അഭിനയിച്ചത് ആര്?', ['സുരേഷ് ഗോപി', 'മമ്മൂട്ടി', 'മോഹൻലാൽ', 'രതീഷ്']),
    ('ലേലത്തിൽ ആനക്കാട്ടിൽ ഈപ്പച്ചനായി അഭിനയിച്ചത് ആര്?', ['സുരേഷ് ഗോപി', 'മമ്മൂട്ടി', 'മോഹൻലാൽ', 'എൻ.എഫ്. വർഗീസ്']),
    ('ന്യൂ ഡൽഹിയിൽ ജി.കെ. ആയി അഭിനയിച്ചത് ആര്?', ['മമ്മൂട്ടി', 'മോഹൻലാൽ', 'സുരേഷ് ഗോപി', 'രതീഷ്']),
    ('ആവനാഴിയിൽ ബൽറാമായി അഭിനയിച്ചത് ആര്?', ['മമ്മൂട്ടി', 'മോഹൻലാൽ', 'സുരേഷ് ഗോപി', 'കെപ്റ്റൻ രാജു']),
    ('മതിലുകളിൽ ബഷീറായി അഭിനയിച്ചത് ആര്?', ['മമ്മൂട്ടി', 'മോഹൻലാൽ', 'മുരളി', 'തിലകൻ']),
    ('പ്രാഞ്ചിയേട്ടനിൽ പ്രാഞ്ചിയായി അഭിനയിച്ചത് ആര്?', ['മമ്മൂട്ടി', 'മോഹൻലാൽ', 'ജയറാം', 'സിദ്ദിഖ്']),
    ('ഉസ്താദ് ഹോട്ടലിൽ ഫൈസിയായി അഭിനയിച്ചത് ആര്?', ['ദുൽഖർ സൽമാൻ', 'നിവിൻ പോളി', 'ഫഹദ് ഫാസിൽ', 'ടൊവിനോ തോമസ്']),
    ('ചാർളിയിൽ ചാർളിയായി അഭിനയിച്ചത് ആര്?', ['ദുൽഖർ സൽമാൻ', 'നിവിൻ പോളി', 'ഫഹദ് ഫാസിൽ', 'ആസിഫ് അലി']),
    ('പ്രേമത്തിൽ മലറായി അഭിനയിച്ചത് ആര്?', ['സായി പല്ലവി', 'അനുപമ പരമേശ്വരൻ', 'മഡോണ സെബാസ്റ്റ്യൻ', 'മമിത ബൈജു']),
    ('കിലുക്കം ഇറങ്ങിയ വർഷം ഏത്?', ['1991', '1989', '1993', '1995']),
    ('നാടോടിക്കാറ്റ് ഇറങ്ങിയ വർഷം ഏത്?', ['1987', '1985', '1989', '1991']),
    ('ചിത്രം ഇറങ്ങിയ വർഷം ഏത്?', ['1988', '1986', '1990', '1992']),
    ('കിരീടം ഇറങ്ങിയ വർഷം ഏത്?', ['1989', '1987', '1991', '1993']),
    ('സ്ഫടികം ഇറങ്ങിയ വർഷം ഏത്?', ['1995', '1993', '1997', '1999']),
    ('നരസിംഹം ഇറങ്ങിയ വർഷം ഏത്?', ['2000', '1998', '2002', '2004']),
    ('മീശമാധവൻ ഇറങ്ങിയ വർഷം ഏത്?', ['2002', '2000', '2004', '2006']),
    ('ക്ലാസ്മേറ്റ്സ് ഇറങ്ങിയ വർഷം ഏത്?', ['2006', '2004', '2008', '2010']),
    ('ബിഗ് ബി ഇറങ്ങിയ വർഷം ഏത്?', ['2007', '2005', '2009', '2011']),
    ('ട്രാഫിക് ഇറങ്ങിയ വർഷം ഏത്?', ['2011', '2009', '2013', '2015']),
    ('ഉസ്താദ് ഹോട്ടൽ ഇറങ്ങിയ വർഷം ഏത്?', ['2012', '2010', '2014', '2016']),
    ('ബാംഗ്ലൂർ ഡേയ്സ് ഇറങ്ങിയ വർഷം ഏത്?', ['2014', '2012', '2016', '2018']),
    ('മഹേഷിന്റെ പ്രതികാരം ഇറങ്ങിയ വർഷം ഏത്?', ['2016', '2014', '2018', '2020']),
    ('കുമ്പളങ്ങി നൈറ്റ്സ് ഇറങ്ങിയ വർഷം ഏത്?', ['2019', '2017', '2021', '2023']),
    ('അയ്യപ്പനും കോശിയും ഇറങ്ങിയ വർഷം ഏത്?', ['2020', '2018', '2022', '2024']),
    ('ഭീഷ്മപർവ്വം ഇറങ്ങിയ വർഷം ഏത്?', ['2022', '2020', '2024', '2019']),
]
