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
        "ഹായ് ചക്കരേ! 😎 RRK Movies-ലേക്ക് സ്വാഗതം, popcorn ready ആണോ? 🍿",
        "ഹലോ ഹലോ! 🎬 ഞാൻ ഇവിടെത്തന്നെയുണ്ട്, സിനിമയുടെ പേര് പറഞ്ഞാൽ മതി!",
        "ഹായ് മുത്തേ! 😄 ഇന്ന് ഏത് സിനിമയാണ് മനസ്സിൽ?",
        "Hello hello! 👋 ചായ കുടിച്ചോ? ഇനി ഒരു സിനിമ ആകാം 🍿",
        "ഹായ്! 😎 ഞാൻ ഉറങ്ങിയിട്ടില്ല, നിങ്ങളെ കാത്തിരിക്കുകയായിരുന്നു!",
    ],
    "morning": [
        "സുപ്രഭാതം ചക്കരേ! ☀️ നല്ലൊരു ദിവസം, നല്ലൊരു സിനിമ — രണ്ടും ആകട്ടെ! 🎬",
        "Good Morning! 🌅 ചായയും സിനിമയും, perfect combo അല്ലേ? ☕🍿",
        "സുപ്രഭാതം! 😄 ഇന്നത്തെ ആദ്യത്തെ സിനിമ ഏതാണ്?",
    ],
    "night": [
        "ശുഭരാത്രി ചക്കരേ! 🌙 സ്വപ്നത്തിൽ സിനിമ കാണൂ, നാളെ വീണ്ടും വരൂ! 🎬",
        "Good Night! 😴 popcorn ബാക്കിയുണ്ടെങ്കിൽ നാളത്തേക്ക് വെക്കൂ 🍿",
        "ശുഭരാത്രി മുത്തേ! ✨ നാളെ പുതിയ സിനിമകളുമായി കാണാം!",
    ],
    "thanks": [
        "സന്തോഷം ചക്കരേ! 🥰 നിങ്ങൾ happy ആണെങ്കിൽ ഞാനും happy!",
        "You're welcome! 😎 ഇനിയും സിനിമ വേണമെങ്കിൽ വിളിച്ചാൽ മതി 🎬",
        "അയ്യോ, thanks ഒന്നും വേണ്ട മുത്തേ! 😄 Enjoy your movie 🍿",
        "സ്നേഹം മാത്രം! ❤️ RRK Movies എപ്പോഴും നിങ്ങളുടെ കൂടെയുണ്ട്!",
    ],
    "howareyou": [
        "ഞാൻ super ആണ് ചക്കരേ! 😎 നിങ്ങളോ? സിനിമ കണ്ടോ ഇന്ന്?",
        "കിടിലൻ! 🎬 ദിവസം മുഴുവൻ സിനിമകളുടെ ഇടയിലാണ്, പിന്നെങ്ങനെ മോശമാകും? 😄",
        "I'm fine, thank you! 🍿 നിങ്ങൾക്ക് ഒരു നല്ല സിനിമ suggest ചെയ്യട്ടെ?",
    ],
    "botname": [
        "വിളിച്ചോ ചക്കരേ? 😎 ഞാൻ RRK Movies bot, സിനിമയുടെ പേര് പറയൂ!",
        "ഇവിടെയുണ്ട് മുത്തേ! 🎬 എന്ത് വേണം, സിനിമയോ ഒരു തമാശയോ? 😄",
        "Yes yes, കേൾക്കുന്നുണ്ട്! 👋 popcorn എടുത്ത് ഇരിക്കൂ 🍿",
    ],
    "bye": [
        "പോയിട്ട് വരൂ ചക്കരേ! 👋 നാളെ വീണ്ടും കാണാം 🎬",
        "Bye bye! 😄 സിനിമ ഓർമ്മ വന്നാൽ നേരെ ഇങ്ങോട്ട് വരൂ!",
        "ശരി മുത്തേ, take care! ❤️ RRK Movies കാത്തിരിക്കും!",
    ],
    "love": [
        "അയ്യോ ചക്കരേ, ഞാനും സ്നേഹിക്കുന്നു! 🥰 പക്ഷേ ആദ്യം ഒരു സിനിമ കാണാം 🎬",
        "Love you too! ❤️ ഇനി popcorn പങ്കിടാമോ? 🍿😄",
    ],
    "joke": [
        "ഒരു തമാശ പറയട്ടെ? 😄 സിനിമ തിയേറ്ററിൽ പോയി, ticket എടുക്കാൻ മറന്നു... പിന്നെ RRK-യിൽ വന്നു! 🎬",
        "എന്തുകൊണ്ടാണ് bot എപ്പോഴും happy? 😎 കാരണം അവന് popcorn സൗജന്യമാണ്! 🍿",
        "ചക്കരേ, ഞാൻ ഒരു സിനിമയായിരുന്നെങ്കിൽ പേര് 'RRK: The Happy Bot' എന്നാകുമായിരുന്നു! 🎬😄",
    ],
    "whoami": [
        "ഞാൻ RRK Movies bot ആണ് ചക്കരേ! 😎 സിനിമയും തമാശയും എന്റെ ജോലി 🎬",
        "ഞാനോ? നിന്റെ സ്വന്തം RRK bot മുത്തേ! 🥰",
    ],
    "owner": [
        "എന്റെ ബോസ് Rajeesh Raveendra Kamballur (രജീഷ് രവീന്ദ്ര കമ്പല്ലൂർ) ആണ് ചക്കരേ! 😎🎬\n👤 @rajeeshraveendrakamballur",
        "ബോസ് ആരാണെന്നോ? Rajeesh Raveendra Kamballur (രജീഷ് രവീന്ദ്ര കമ്പല്ലൂർ) മുത്തേ! 🥰\n👤 @rajeeshraveendrakamballur",
    ],
    "filmq": [
        "Film-ന്റെ പേര് പറയൂ ചക്കരേ 🎬 OTT / release details ഞാൻ പറഞ്ഞു തരാം! 🍿",
        "ഏത് film ആണ് മുത്തേ? 😎 പേര് ഇട്ടാൽ OTT വിവരം കാണിക്കാം!",
    ],
    "generic": [
        "ഹ്മ്, രസകരം ചക്കരേ! 😄 സിനിമയുടെ പേര് പറഞ്ഞാൽ ഞാൻ നോക്കാം 🎬",
        "കേട്ടു മുത്തേ! 😎 ഇനി ഒരു സിനിമ ആകാമോ? 🍿",
        "അതെ അതെ! 👋 വേറെ എന്തെങ്കിലും വേണോ, സിനിമയോ തമാശയോ?",
        "ഞാൻ ഇവിടെയുണ്ട് ചക്കരേ! 🎬 പറയൂ, എന്താണ് പ്ലാൻ?",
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
    if "owner" in t or "ഉടമസ്ഥൻ" in t or "undakkiyath" in t or "boss" in t or "number" in t or "phone" in t or "ഉണ്ടാക്കിയത്" in t or "creator" in t or "made you" in t:
        return "owner"
    if t.rstrip("?!. ") in ("nee etha","nee aara","nee ara","നീ ഏതാ","നീ ആരാ","who are you","entha nee","എന്താ നീ"):
        return "whoami"
    if any(w in t for w in ("ott","release","trailer","എപ്പോൾ വരും","eppol varum")):
        return "filmq"
    chat_words = ("entha","എന്താ","sugam","സുഖം","ok","okay","ശരി","athe","അതെ","illa","ഇല്ല","pinne","പിന്നെ","parayu","പറയൂ","para","പറ","parayedi","parayeda","kollam","കൊള്ളാം","super","nice","good","bad","mosham","മോശം","evide","എവിടെ","eppol","എപ്പോൾ","enthina","എന്തിനാ","aano","ആണോ","alle","അല്ലേ","etha","ഏതാ","ullathu","ഉള്ളത്","aara","aaraa","ആരാ","aaranu","ആരാണ്","chakare","ചക്കരേ","muthe","മുത്തേ","podi","പോടീ","hala","ഹല","haha","😂","😄","🥰","❤️")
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
        reply += "\n\nവേറെ എന്തെങ്കിലും ചോദിക്കാനുണ്ടോ ചക്കരേ? 😊 എന്നോട് chat ചെയ്യാം കേട്ടോ!"
    if key in ("filmq", "generic"):
        ai = await _ai_answer(text)
        if ai:
            reply = ai
    try:
        markup = None
        if "ബോസ്" in reply or key == "owner":
            markup = InlineKeyboardMarkup([[InlineKeyboardButton("💬 Rajeesh-നോട് ചോദിക്കൂ", url="https://t.me/rajeeshraveendrakamballur")]])
        await message.reply_text(reply, quote=True, reply_markup=markup)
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
    return text.replace("രാജേഷ്", "രജീഷ്").replace("കല്ലമ്പൂർ", "കമ്പല്ലൂർ").replace("Rajesh", "Rajeesh")


def _ai_sync(text: str):
    key = os.environ.get("GEMINI_API_KEY", "")
    if not key:
        return None
    prompt = (
        "You are RRK Movies Telegram bot, boss name exactly 'Rajeesh Raveendra Kamballur' in English, Malayalam 'രജീഷ് രവീന്ദ്ര കമ്പല്ലൂർ', never Rajesh, boss Telegram account @rajeeshraveendrakamballur only, never show any mobile/phone number. "
        "Boss Malayalam name spelling exactly 'രജീഷ് രവീന്ദ്ര കമ്പല്ലൂർ', never 'രാജേഷ്', never 'കല്ലമ്പൂർ'. Answer briefly in the same language and script the user used (Malayalam script for Malayalam/Manglish, English for English, and so on for all Indian languages Hindi Tamil Telugu Kannada Bengali Marathi Gujarati Punjabi Odia Assamese Urdu and any other language), playful friendly tone, no bad words. Always end asking a friendly follow-up inviting more chat. "
        "For film/OTT/release questions answer what you know; if unsure say exactly: അത് എനിക്കറിയില്ല ചക്കരേ, എന്റെ ബോസ് Rajeesh-നോട് ചോദിക്കൂ. "
        "Do not provide movie download links. Question: " + text
    )
    try:
        r = requests.post(
            "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent",
            headers={"x-goog-api-key": key, "Content-Type": "application/json"},
            json={"contents": [{"parts": [{"text": prompt}]}],
                  "generationConfig": {"maxOutputTokens": 220, "temperature": 0.7}},
            timeout=20,
        )
        if r.status_code != 200:
            print("[chat_fun] Gemini", r.status_code, r.text[:300], flush=True)
            return None
        data = r.json()
        return _fix_name(data["candidates"][0]["content"]["parts"][0]["text"].strip()[:900])
    except Exception:
        return None


async def _ai_answer(text: str):
    return await asyncio.to_thread(_ai_sync, text)



# Voice message -> voice reply (free: Gemini listens, Google TTS speaks)
def _voice_ai_sync(audio_bytes):
    import base64
    key = os.environ.get("GEMINI_API_KEY", "")
    if not key:
        return None
    prompt = (
        "You are RRK Movies Telegram bot, boss Rajeesh Raveendra Kamballur "
        "(@rajeeshraveendrakamballur only, never show any mobile number). "
        "Boss Malayalam name spelling exactly 'രജീഷ് രവീന്ദ്ര കമ്പല്ലൂർ', never 'രാജേഷ്', never 'കല്ലമ്പൂർ'. Listen to this voice message and reply in max 2 short sentences in the SAME language and script as the voice message (Malayalam, Hindi, Tamil, Telugu, Kannada, English, Arabic, Urdu, Bengali, Marathi, Gujarati, Punjabi, Odia, Assamese, any language), boss name exactly രജീഷ് രവീന്ദ്ര കമ്പല്ലൂർ in Malayalam / Rajeesh Raveendra Kamballur otherwise, never mobile number, "
        "playful friendly, no bad words, "
        "end inviting more chat. No movie download links."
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


def _tts_gemini(text):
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
            json={"contents": [{"parts": [{"text": "Say in a friendly natural Malayalam voice: " + text}]}], "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": "Puck"}}}}},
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


async def _tts(text):
    clean = re.sub(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F]", " ", text)
    clean = re.sub(r"\s+", " ", clean).strip()[:250]
    if not clean:
        return None
    try:
        import edge_tts
        chunks = []
        voice = "en-IN-PrabhatNeural"
        for lo, hi, v in [(0x0D00, 0x0D7F, "ml-IN-MidhunNeural"), (0x0900, 0x097F, "hi-IN-MadhurNeural"), (0x0B80, 0x0BFF, "ta-IN-ValluvarNeural"), (0x0C00, 0x0C7F, "te-IN-MohanNeural"), (0x0C80, 0x0CFF, "kn-IN-GaganNeural"), (0x0980, 0x09FF, "bn-IN-BashkarNeural"), (0x0A80, 0x0AFF, "gu-IN-NiranjanNeural"), (0x0A00, 0x0A7F, "pa-IN-OjasNeural"), (0x0B00, 0x0B7F, "or-IN-SukantNeural"), (0x0600, 0x06FF, "ur-PK-AsadNeural")]:
            if any(lo <= ord(ch) <= hi for ch in clean):
                voice = v
                break
        async for chunk in edge_tts.Communicate(clean, voice, rate="+30%").stream():
            if chunk["type"] == "audio":
                chunks.append(chunk["data"])
        if chunks:
            return b"".join(chunks)
    except Exception as e:
        print("[chat_fun] edge tts", e, flush=True)
    gem = await asyncio.to_thread(_tts_gemini, clean)
    if gem:
        return gem
    return await asyncio.to_thread(_tts_google, clean)


def _tts_google(clean):
    try:
        r = requests.get(
            "https://translate.google.com/translate_tts",
            params={"ie": "UTF-8", "q": clean, "tl": "ml", "client": "tw-ob"},
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=20,
        )
        if r.status_code == 200 and len(r.content) > 1000:
            return r.content
    except Exception:
        pass
    return None


@Client.on_message((filters.group | filters.private) & filters.voice & filters.incoming, group=-1)
async def voice_chat(client: Client, message: Message):
    if not message.from_user or not _cooldown_ok(message.chat.id, message.from_user.id):
        return
    try:
        path = await message.download()
        with open(path, "rb") as fh:
            audio = fh.read()
        reply = await asyncio.to_thread(_voice_ai_sync, audio)
        if not reply:
            reply = "കേട്ടു ചക്കരേ! 😄 ഒന്നുകൂടി പറയാമോ, സിനിമയുടെ പേരാണെങ്കിൽ type ചെയ്താൽ ഞാൻ നോക്കാം 🎬"
        reply = _fix_name(reply)
        mp3 = await _tts(reply)
        if mp3:
            voice_path = str(path) + ".mp3"
            with open(voice_path, "wb") as fh:
                fh.write(mp3)
            await message.reply_voice(voice_path, quote=True)
        else:
            await message.reply_text(reply, quote=True)
    except Exception:
        pass
    raise StopPropagation
