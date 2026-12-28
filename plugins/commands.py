import os
import logging
import random
import asyncio
import re
import json
import base64
import html
from Script import script
from pyrogram import Client, filters, enums
from pyrogram.errors import ChatAdminRequired, FloodWait, UserIsBlocked, InputUserDeactivated
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from database.ia_filterdb import Media, get_file_details, get_search_results, unpack_new_file_id
from database.users_chats_db import db
from info import CHANNELS, ADMINS, AUTH_CHANNEL, LOG_CHANNEL, PICS, BATCH_FILE_CAPTION, CUSTOM_FILE_CAPTION, PROTECT_CONTENT
from utils import get_settings, get_size, is_subscribed, save_group_settings, temp
from database.connections_mdb import active_connection


def clean_name(name):
    """[MS] പോലുള്ള മറ്റു ഗ്രൂപ്പ് ടാഗുകൾ, @handles (@RRK_Movies ഒഴികെ), വെബ്സൈറ്റ് പേരുകൾ എന്നിവ മാറ്റുന്നു"""
    if not name:
        return name
    n = re.sub(r'\[[^\]]*\]', ' ', name)
    n = re.sub(r'(?i)@(?!rrk_movies\b)\w+', ' ', n)
    n = re.sub(r'(?i)\b(?:www\.)\S+|\b\w+\.(?:com|net|org|xyz|lol|cc|co)\b', ' ', n)
    n = re.sub(r'\s+', ' ', n).strip(' -_.')
    return n or name


logger = logging.getLogger(__name__)

BATCH_FILES = {}
TARGET_LOG_CHANNEL = -1003799495012


async def delete_group_request_after_pm(client, user_id, delay=10):
    """Member PM-il file kitti kazhinjal group-ile avarude message 10 sec-il delete cheyyunnu"""
    try:
        from plugins.filters import USER_GRP_MSGS
        msg_data = USER_GRP_MSGS.pop(user_id, None)
        if msg_data:
            await asyncio.sleep(delay)
            try:
                await client.delete_messages(chat_id=msg_data["chat_id"], message_ids=msg_data["user_msg_id"])
            except Exception:
                pass
            try:
                await client.delete_messages(chat_id=msg_data["chat_id"], message_ids=msg_data["bot_msg_id"])
            except Exception:
                pass
    except Exception as e:
        logger.error(f"Error deleting group msg after PM: {e}")


from plugins.invite import share_row


async def send_completion_message(client, user_id, audio=False):
    """File ayachu kazhinjal thazhe attractive thank you msg ayakkunnu"""
    success_txt = (
        ("🎵 <b>പാട്ട് അയച്ചിട്ടുണ്ട് സുഹൃത്തേ!</b> 🎧 Happy Listening!\n" if audio else
         "🍿 <b>ഫയലുകൾ അയച്ചിട്ടുണ്ട് സുഹൃത്തേ!</b> 🎬 Happy Watching!\n") +
        "❤️ RRK Movies AutoBot തിരഞ്ഞെടുത്തതിന് നന്ദി!\n"
        "💬 അഭിപ്രായം Admin-നെ അറിയിക്കൂ, പുതിയ സിനിമകൾക്ക് channel-ൽ join ചെയ്യൂ 📢\n"
        "🎬 Film Quiz കളിക്കാൻ താഴെയുള്ള button അമർത്തൂ സുഹൃത്തേ!"
    )

    buttons = [
        [
            InlineKeyboardButton("📢 Main Channel", url="https://t.me/+NoL3OkqPwBtiZjY0"),
            InlineKeyboardButton("💬 Admin RRK", url="https://t.me/RajeeshRaveendra")
        ],
        [
            InlineKeyboardButton("🔍 Search More Movies", url="https://t.me/+Z_FD__rQ7bc3NDQ8"),
            InlineKeyboardButton("🎬 Film Quiz", callback_data="quiz_start")
        ],
        share_row()
    ]

    try:
        await client.send_message(
            chat_id=user_id,
            text=success_txt,
            reply_markup=InlineKeyboardMarkup(buttons),
            parse_mode=enums.ParseMode.HTML,
            disable_web_page_preview=True
        )
    except Exception as e:
        logger.error(f"Completion Message Error: {e}")


def start_buttons():
    return [
        [InlineKeyboardButton('🔍 Search Movies', switch_inline_query_current_chat='')],
        [InlineKeyboardButton('🎬 Movies Group', url='https://t.me/+Z_FD__rQ7bc3NDQ8'),
         InlineKeyboardButton('📢 Updates', url='https://t.me/+NoL3OkqPwBtiZjY0')],
        [InlineKeyboardButton('🔥 Trending', callback_data='trending'),
         InlineKeyboardButton('📋 My Requests', url=f'https://t.me/{temp.U_NAME}?start=myreq')],
        [InlineKeyboardButton('🎲 Surprise Me', callback_data='surprise'),
         InlineKeyboardButton('🎁 Invite Friends', callback_data='invite')],
        [InlineKeyboardButton('ℹ️ Help', callback_data='help'),
         InlineKeyboardButton('😊 About', callback_data='about')],
        [InlineKeyboardButton('🌐 Language', callback_data='show_language'),
         InlineKeyboardButton('🎬 Film Quiz', callback_data='quiz_start')],
        [InlineKeyboardButton('➕ Add Me To Your Group ➕', url=f'http://t.me/{temp.U_NAME}?startgroup=true')],
        [InlineKeyboardButton('💬 Contact Admin', url='https://t.me/RajeeshRaveendra')],
    ]


async def send_start_menu(message):
    from plugins.filters import colorize
    btn = start_buttons()
    _first = (getattr(message.from_user, 'first_name', None) or '').strip()
    _name = html.escape(_first) if _first else 'സുഹൃത്തേ'
    caption = (
        f"പ്രിയ {_name}, RRK Movies Bot-ലേക്ക് ഹൃദയം നിറഞ്ഞ സ്വാഗതം! 🎬\n"
        "നിങ്ങൾ വന്നതിൽ വലിയ സന്തോഷം.\n"
        "Film quiz കളിക്കാൻ /quiz അമർത്തൂ."
    )
    m = await message.reply_photo(
        photo=random.choice(PICS),
        caption=caption,
        reply_markup=InlineKeyboardMarkup(btn),
        parse_mode=enums.ParseMode.HTML
    )
    await colorize(m, btn)


def _priya_name(user):
    _first = (getattr(user, 'first_name', None) or '').strip()
    return html.escape(_first) if _first else 'സുഹൃത്തേ'


@Client.on_callback_query(filters.regex(r'^(help|about|start_back)$'))
async def help_about_back_cb(client, query):
    from plugins.filters import colorize
    await query.answer()
    if not query.message:
        return
    _name = _priya_name(query.from_user)
    if query.data == 'help':
        text = (
            f"പ്രിയ {_name}, RRK Movies Bot സഹായം 🤗\n\n"
            "🎬 Film Quiz കളിക്കാൻ /quiz അമർത്തൂ\n"
            "🏆 Score കാണാൻ /score\n"
            "🌐 Language മാറ്റാൻ താഴെയുള്ള Language button\n"
            "🔥 Trending കാണാൻ Trending button\n"
            "🎁 സുഹൃത്തുക്കളെ ക്ഷണിക്കാൻ Invite Friends button"
        )
        btn = [[InlineKeyboardButton('🎬 Film Quiz', callback_data='quiz_start'),
                InlineKeyboardButton('⬅️ Back', callback_data='start_back')]]
    elif query.data == 'about':
        text = (
            f"പ്രിയ {_name}, ഇത് RRK Movies Bot ആണ് 🎬\n\n"
            "നിങ്ങൾ വന്നതിൽ വലിയ സന്തോഷം 🤗\n"
            "Film quiz-ഉം movie വിവരങ്ങളും ഇവിടെ കിട്ടും."
        )
        btn = [[InlineKeyboardButton('🎬 Film Quiz', callback_data='quiz_start'),
                InlineKeyboardButton('⬅️ Back', callback_data='start_back')]]
    else:
        text = (
            f"പ്രിയ {_name}, RRK Movies Bot-ലേക്ക് ഹൃദയം നിറഞ്ഞ സ്വാഗതം! 🎬\n"
            "നിങ്ങൾ വന്നതിൽ വലിയ സന്തോഷം.\n"
            "Film quiz കളിക്കാൻ /quiz അമർത്തൂ."
        )
        btn = start_buttons()
    markup = InlineKeyboardMarkup(btn)
    try:
        if query.message.photo:
            m = await query.message.edit_caption(text, reply_markup=markup, parse_mode=enums.ParseMode.HTML)
        else:
            m = await query.message.edit_text(text, reply_markup=markup, parse_mode=enums.ParseMode.HTML)
    except Exception:
        m = await query.message.reply_text(text, reply_markup=markup, parse_mode=enums.ParseMode.HTML)
    await colorize(m, btn)


@Client.on_message(filters.command("start") & filters.incoming)
async def start(client, message):
    if message.chat.type in [enums.ChatType.GROUP, enums.ChatType.SUPERGROUP]:
        buttons = [
            [
                InlineKeyboardButton('🤖 𝚄𝚙𝚍𝚊𝚝𝚎𝚜', url='https://t.me/+NoL3OkqPwBtiZjY0')
            ],
            [
                InlineKeyboardButton('ℹ️ 𝙷𝚎𝚕𝚙', url=f"https://t.me/{temp.U_NAME}?start=help"),
            ]
        ]
        reply_markup = InlineKeyboardMarkup(buttons)
        await message.reply(
            script.START_TXT.format(
                message.from_user.mention if message.from_user else message.chat.title,
                temp.U_NAME,
                temp.B_NAME
            ),
            reply_markup=reply_markup,
            parse_mode=enums.ParseMode.HTML
        )
        await asyncio.sleep(2)
        if not await db.get_chat(message.chat.id):
            total = await client.get_chat_members_count(message.chat.id)
            if LOG_CHANNEL:
                try:
                    await client.send_message(
                        LOG_CHANNEL,
                        script.LOG_TEXT_G.format(message.chat.title, message.chat.id, total, "Unknown")
                    )
                except Exception as e:
                    logger.error(f"LOG_CHANNEL Error: {e}")
            await db.add_chat(message.chat.id, message.chat.title)
        return

    if not await db.is_user_exist(message.from_user.id):
        await db.add_user(message.from_user.id, message.from_user.first_name)
        if len(message.command) == 2 and message.command[1].startswith("ref_"):
            from plugins.invite import credit_referral
            await credit_referral(client, message.from_user.id, message.command[1])
        if LOG_CHANNEL:
            try:
                await client.send_message(
                    LOG_CHANNEL,
                    script.LOG_TEXT_P.format(message.from_user.id, message.from_user.mention)
                )
            except Exception as e:
                logger.error(f"LOG_CHANNEL Error: {e}")

    # ചാനൽ സബ്സ്ക്രിപ്ഷൻ പരിശോധന
    _param = message.command[1] if len(message.command) == 2 else ""
    if (AUTH_CHANNEL and _param and not _param.startswith("ref_")
            and _param not in ("subscribe", "error", "okay", "help", "myreq")
            and not await is_subscribed(client, message)):
        from utils import join_markup, JOIN_TXT
        await client.send_message(
            chat_id=message.from_user.id,
            text=JOIN_TXT,
            reply_markup=join_markup(_param, temp.U_NAME),
            parse_mode=enums.ParseMode.HTML
        )
        return

    # സാധാരണ /start
    if len(message.command) != 2:
        await send_start_menu(message)
        return

    if message.command[1] == "myreq":
        from plugins.requests_notify import my_requests
        return await my_requests(client, message)

    if message.command[1] in ["subscribe", "error", "okay", "help"] or message.command[1].startswith("ref_"):
        await send_start_menu(message)
        return

    data = message.command[1]

    # ============================================================
    # 1. SEARCH BUTTON HANDLER (Click to Search Files വഴി വരുമ്പോൾ)
    # ============================================================
    if data.startswith("search_"):
        raw_token = data.replace("search_", "")
        padding = "=" * (-len(raw_token) % 4)
        try:
            search_query = base64.urlsafe_b64decode(raw_token + padding).decode().strip()
        except Exception:
            search_query = raw_token.replace("_", " ").strip()

        q0 = re.sub(r"\s+", " ", search_query).strip()
        no_year = re.sub(r"\b(19\d{2}|20\d{2})\b", "", q0).strip()
        tries = []
        for q in [q0, q0.replace("&", "and"), no_year, no_year.replace("&", "and"),
                  re.sub(r"[^\w\s]", " ", no_year), (re.sub(r"[^\w\s]", " ", no_year).split() or [""])[0]]:
            q = re.sub(r"\s+", " ", q).strip()
            if len(q) >= 3 and q not in tries:
                tries.append(q)
        files = []
        offset = ""
        total_results = 0
        for q in tries:
            res = await get_search_results(re.escape(q).replace("\\ ", " "), max_results=10)
            if res and res[0]:
                files, offset, total_results = res
                search_query = q
                break

        if not files:
            return await message.reply_text(
                f"❌ <b>Files Kandethaan Kazhinjilla!</b>\n\n"
                f"🔍 <b>Query:</b> <code>{search_query}</code>\n\n"
                f"💡 <i>Spelling correct aano ennu parishodhikuka, allenkil cinemayude peru direct ivide message aayi ayakkuka.</i>",
                parse_mode=enums.ParseMode.HTML
            )

        from plugins.filters import build_file_buttons, send_result, filter_row, cbd
        pat = re.escape(search_query).replace("\\ ", " ")
        btn = await build_file_buttons(files)
        if offset != "":
            total_pages = (total_results + 9) // 10
            btn.append([
                InlineKeyboardButton(f"📚 Page 1/{total_pages}", callback_data="pages_info"),
                InlineKeyboardButton("Next ⏩", callback_data=cbd("next_", pat, f"_{offset}_1"))
            ])
        if total_results > 1:
            btn.append([InlineKeyboardButton("📤 Send All Files", callback_data=cbd("sendall#", pat))])
            btn.append(filter_row(pat))
        return await send_result(message, search_query, files, total_results, btn)

    # ============================================================
    # 2. BATCH & DSTORE HANDLERS
    # ============================================================
    if data.split("-", 1)[0] == "BATCH":
        sts = await message.reply("Please wait")
        file_id = data.split("-", 1)[1]
        msgs = BATCH_FILES.get(file_id)
        if not msgs:
            file = await client.download_media(file_id)
            try:
                with open(file) as file_data:
                    msgs = json.loads(file_data.read())
            except Exception:
                await sts.edit("FAILED")
                if LOG_CHANNEL:
                    try:
                        await client.send_message(LOG_CHANNEL, "UNABLE TO OPEN FILE.")
                    except Exception:
                        pass
                return
            os.remove(file)
            BATCH_FILES[file_id] = msgs

        for msg in msgs:
            title = clean_name(msg.get("title"))
            size = get_size(int(msg.get("size", 0)))
            f_caption = msg.get("caption", "")
            if BATCH_FILE_CAPTION:
                try:
                    f_caption = BATCH_FILE_CAPTION.format(
                        file_name='' if title is None else html.escape(title),
                        file_size='' if size is None else size,
                        file_caption='' if f_caption is None else f_caption
                    )
                except Exception as e:
                    logger.exception(e)
            if f_caption is None:
                f_caption = f"{title}"
            try:
                await client.send_cached_media(
                    chat_id=message.from_user.id,
                    file_id=msg.get("file_id"),
                    caption=f_caption,
                    parse_mode=enums.ParseMode.HTML,
                    protect_content=msg.get('protect', False),
                )
            except FloodWait as e:
                await asyncio.sleep(e.value)
                await client.send_cached_media(
                    chat_id=message.from_user.id,
                    file_id=msg.get("file_id"),
                    caption=f_caption,
                    parse_mode=enums.ParseMode.HTML,
                    protect_content=msg.get('protect', False),
                )
            except Exception as e:
                logger.warning(e, exc_info=True)
                continue
            await asyncio.sleep(1)

        try:
            u_info = f"<a href='tg://user?id={message.from_user.id}'>{message.from_user.first_name}</a>"
            log_text = (
                f"📁 <b>#FileSentToPM</b>\n\n"
                f"👥 <b>Requested In:</b> PM\n"
                f"👤 <b>User:</b> {u_info}\n"
                f"({message.from_user.id})\n"
                f"🔍 <b>Query:</b> <code>Batch Files</code>\n"
                f"📦 <b>Files Sent:</b> {len(msgs)}"
            )
            await client.send_message(
                chat_id=TARGET_LOG_CHANNEL,
                text=log_text,
                parse_mode=enums.ParseMode.HTML,
                disable_web_page_preview=True
            )
        except Exception as e:
            logger.error(f"Batch Log Error: {e}")

        await send_completion_message(client, message.from_user.id)
        asyncio.create_task(delete_group_request_after_pm(client, message.from_user.id, delay=10))
        await sts.delete()
        return

    elif data.split("-", 1)[0] == "DSTORE":
        sts = await message.reply("Please wait")
        b_string = data.split("-", 1)[1]
        decoded = (base64.urlsafe_b64decode(b_string + "=" * (-len(b_string) % 4))).decode("ascii")
        try:
            f_msg_id, l_msg_id, f_chat_id, protect = decoded.split("_", 3)
        except Exception:
            f_msg_id, l_msg_id, f_chat_id = decoded.split("_", 2)
            protect = "/pbatch" if PROTECT_CONTENT else "batch"

        dstore_count = 0
        async for msg in client.iter_messages(int(f_chat_id), int(l_msg_id), int(f_msg_id)):
            if msg.media:
                media = getattr(msg, msg.media.value)
                if BATCH_FILE_CAPTION:
                    try:
                        f_caption = BATCH_FILE_CAPTION.format(
                            file_name=getattr(media, 'file_name', ''),
                            file_size=getattr(media, 'file_size', ''),
                            file_caption=getattr(msg, 'caption', '')
                        )
                    except Exception as e:
                        logger.exception(e)
                        f_caption = getattr(msg, 'caption', '')
                else:
                    file_name = getattr(media, 'file_name', '')
                    f_caption = getattr(msg, 'caption', file_name)
                try:
                    await msg.copy(message.chat.id, caption=f_caption, protect_content=True if protect == "/pbatch" else False)
                    dstore_count += 1
                except FloodWait as e:
                    await asyncio.sleep(e.value)
                    await msg.copy(message.chat.id, caption=f_caption, protect_content=True if protect == "/pbatch" else False)
                    dstore_count += 1
                except Exception as e:
                    logger.exception(e)
                    continue
            elif msg.empty:
                continue
            else:
                try:
                    await msg.copy(message.chat.id, protect_content=True if protect == "/pbatch" else False)
                    dstore_count += 1
                except FloodWait as e:
                    await asyncio.sleep(e.value)
                    await msg.copy(message.chat.id, protect_content=True if protect == "/pbatch" else False)
                    dstore_count += 1
                except Exception as e:
                    logger.exception(e)
                    continue
            await asyncio.sleep(1)

        try:
            u_info = f"<a href='tg://user?id={message.from_user.id}'>{message.from_user.first_name}</a>"
            log_text = (
                f"📁 <b>#FileSentToPM</b>\n\n"
                f"👥 <b>Requested In:</b> PM\n"
                f"👤 <b>User:</b> {u_info}\n"
                f"({message.from_user.id})\n"
                f"🔍 <b>Query:</b> <code>Store Link</code>\n"
                f"📦 <b>Files Sent:</b> {dstore_count}"
            )
            await client.send_message(
                chat_id=TARGET_LOG_CHANNEL,
                text=log_text,
                parse_mode=enums.ParseMode.HTML,
                disable_web_page_preview=True
            )
        except Exception as e:
            logger.error(f"Dstore Log Error: {e}")

        await send_completion_message(client, message.from_user.id)
        asyncio.create_task(delete_group_request_after_pm(client, message.from_user.id, delay=10))
        return await sts.delete()

    # ============================================================
    # 3. DIRECT FILE RETRIEVAL (file_ / filep_ / f_)
    # ============================================================
    if data.startswith("f_"):
        from database.ia_filterdb import db as ia_db
        doc = await ia_db["file_links"].find_one({"_id": data[2:]})
        if not doc:
            return await message.reply("No such file exist.")
        file_id = doc["file_id"]
        pre = "file"
    else:
        try:
            pre, file_id = data.split('_', 1)
        except Exception:
            file_id = data
            pre = ""

    files_ = await get_file_details(file_id)
    if not files_:
        try:
            pre, file_id = ((base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))).decode("ascii")).split("_", 1)
            msg = await client.send_cached_media(
                chat_id=message.from_user.id,
                file_id=file_id,
                protect_content=True if pre == 'filep' else False,
            )
            filetype = msg.media
            file = getattr(msg, filetype.value)
            title = clean_name(file.file_name)
            f_caption = f"<code>{title}</code>"
            if CUSTOM_FILE_CAPTION:
                try:
                    f_caption = CUSTOM_FILE_CAPTION.format(
                        file_name=html.escape(title or ''),
                        file_size='',
                        file_caption=''
                    )
                except Exception:
                    pass
            await msg.edit_caption(f_caption, parse_mode=enums.ParseMode.HTML)

            try:
                u_info = f"<a href='tg://user?id={message.from_user.id}'>{message.from_user.first_name}</a>"
                log_text = (
                    f"📁 <b>#FileSentToPM</b>\n\n"
                    f"👥 <b>Requested In:</b> PM\n"
                    f"👤 <b>User:</b> {u_info}\n"
                    f"({message.from_user.id})\n"
                    f"🔍 <b>Query:</b> <code>{title}</code>\n"
                    f"📦 <b>Files Sent:</b> 1"
                )
                await client.send_message(
                    chat_id=TARGET_LOG_CHANNEL,
                    text=log_text,
                    parse_mode=enums.ParseMode.HTML,
                    disable_web_page_preview=True
                )
            except Exception as e:
                logger.error(f"Log Error: {e}")

            await send_completion_message(client, message.from_user.id, audio=(filetype.value == "audio"))
            asyncio.create_task(delete_group_request_after_pm(client, message.from_user.id, delay=10))
            return
        except Exception:
            return await message.reply('No such file exist.')

    files = files_[0]
    title = clean_name(files.file_name)
    size = get_size(files.file_size)
    f_caption = files.caption
    if CUSTOM_FILE_CAPTION:
        try:
            f_caption = CUSTOM_FILE_CAPTION.format(
                file_name='' if title is None else html.escape(title),
                file_size='' if size is None else size,
                file_caption='' if f_caption is None else f_caption
            )
        except Exception as e:
            logger.exception(e)
    if f_caption is None:
        f_caption = f"{title}"

    try:
        await client.send_cached_media(
            chat_id=message.from_user.id,
            file_id=file_id,
            caption=f_caption,
            parse_mode=enums.ParseMode.HTML,
            protect_content=True if pre == 'filep' else False,
        )
    except (UserIsBlocked, InputUserDeactivated):
        return
    except Exception as e:
        logger.error(f"send_cached_media failed for {file_id}: {e}")
        return await message.reply("File send cheyyaan pattiyilla. Kurachu kazhinju try cheyyuka.")

    try:
        u_info = f"<a href='tg://user?id={message.from_user.id}'>{message.from_user.first_name}</a>"
        log_text = (
            f"📁 <b>#FileSentToPM</b>\n\n"
            f"👥 <b>Requested In:</b> PM\n"
            f"👤 <b>User:</b> {u_info}\n"
            f"({message.from_user.id})\n"
            f"🔍 <b>Query:</b> <code>{title}</code>\n"
            f"📦 <b>Files Sent:</b> 1"
        )
        await client.send_message(
            chat_id=TARGET_LOG_CHANNEL,
            text=log_text,
            parse_mode=enums.ParseMode.HTML,
            disable_web_page_preview=True
        )
    except Exception as e:
        logger.error(f"Log Error: {e}")

    _is_audio = (getattr(files, "file_type", "") == "audio") or str(files.file_name or "").lower().endswith(
        (".mp3", ".m4a", ".aac", ".flac", ".wav", ".ogg")
    )
    await send_completion_message(client, message.from_user.id, audio=_is_audio)
    asyncio.create_task(delete_group_request_after_pm(client, message.from_user.id, delay=10))


@Client.on_message(filters.command('channel') & filters.user(ADMINS))
async def channel_info(bot, message):
    if isinstance(CHANNELS, (int, str)):
        channels = [CHANNELS]
    elif isinstance(CHANNELS, list):
        channels = CHANNELS
    else:
        raise ValueError("Unexpected type of CHANNELS")

    text = '📑 **Indexed channels/groups**\n'
    for channel in channels:
        chat = await bot.get_chat(channel)
        if chat.username:
            text += '\n@' + chat.username
        else:
            text += '\n' + (chat.title or chat.first_name)

    text += f'\n\n**Total:** {len(CHANNELS)}'

    if len(text) < 4096:
        await message.reply(text)
    else:
        file = 'Indexed channels.txt'
        with open(file, 'w') as f:
            f.write(text)
        await message.reply_document(file)
        os.remove(file)


@Client.on_message(filters.command('logs') & filters.user(ADMINS))
async def log_file(bot, message):
    try:
        await message.reply_document('TelegramBot.log')
    except Exception as e:
        await message.reply(str(e))


@Client.on_message(filters.command('delete') & filters.user(ADMINS))
async def delete(bot, message):
    reply = message.reply_to_message
    if reply and reply.media:
        msg = await message.reply("Processing...⏳", quote=True)
    else:
        await message.reply('Reply to file with /delete which you want to delete', quote=True)
        return

    for file_type in ("document", "video", "audio"):
        media = getattr(reply, file_type, None)
        if media is not None:
            break
    else:
        await msg.edit('This is not supported file format')
        return

    file_id, file_ref = unpack_new_file_id(media.file_id)

    result = await Media.collection.delete_one({'_id': file_id})
    if result.deleted_count:
        await msg.edit('File is successfully deleted from database')
    else:
        file_name = re.sub(r"(_|\-|\.|\+)", " ", str(media.file_name))
        result = await Media.collection.delete_many({
            'file_name': file_name,
            'file_size': media.file_size,
            'mime_type': media.mime_type
        })
        if result.deleted_count:
            await msg.edit('File is successfully deleted from database')
        else:
            result = await Media.collection.delete_many({
                'file_name': media.file_name,
                'file_size': media.file_size,
                'mime_type': media.mime_type
            })
            if result.deleted_count:
                await msg.edit('File is successfully deleted from database')
            else:
                await msg.edit('File not found in database')


@Client.on_message(filters.command('deleteall') & filters.user(ADMINS))
async def delete_all_index(bot, message):
    await message.reply_text(
        'This will delete all indexed files.\nDo you want to continue??',
        reply_markup=InlineKeyboardMarkup(
            [
                [InlineKeyboardButton(text="YES", callback_data="autofilter_delete")],
                [InlineKeyboardButton(text="CANCEL", callback_data="close_data")],
            ]
        ),
        quote=True,
    )


@Client.on_callback_query(filters.regex(r'^autofilter_delete'))
async def delete_all_index_confirm(bot, message):
    await Media.collection.drop()
    await message.answer('Piracy Is Crime')
    await message.message.edit('Succesfully Deleted All The Indexed Files.')


@Client.on_message(filters.command('settings'))
async def settings(client, message):
    userid = message.from_user.id if message.from_user else None
    if not userid:
        return await message.reply(f"You are anonymous admin. Use /connect {message.chat.id} in PM")
    chat_type = message.chat.type

    if chat_type == enums.ChatType.PRIVATE:
        grpid = await active_connection(str(userid))
        if grpid is not None:
            grp_id = grpid
            try:
                chat = await client.get_chat(grpid)
                title = chat.title
            except Exception:
                await message.reply_text("Make sure I'm present in your group!!", quote=True)
                return
        else:
            await message.reply_text("I'm not connected to any groups!", quote=True)
            return

    elif chat_type in [enums.ChatType.GROUP, enums.ChatType.SUPERGROUP]:
        grp_id = message.chat.id
        title = message.chat.title
    else:
        return

    st = await client.get_chat_member(grp_id, userid)
    if (
        st.status != enums.ChatMemberStatus.ADMINISTRATOR
        and st.status != enums.ChatMemberStatus.OWNER
        and str(userid) not in ADMINS
    ):
        return

    settings = await get_settings(grp_id)

    if settings is not None:
        buttons = [
            [
                InlineKeyboardButton('Filter Button', callback_data=f'setgs#button#{settings["button"]}#{grp_id}'),
                InlineKeyboardButton('Single' if settings["button"] else 'Double', callback_data=f'setgs#button#{settings["button"]}#{grp_id}'),
            ],
            [
                InlineKeyboardButton('Bot PM', callback_data=f'setgs#botpm#{settings["botpm"]}#{grp_id}'),
                InlineKeyboardButton('✅ Yes' if settings["botpm"] else '❌ No', callback_data=f'setgs#botpm#{settings["botpm"]}#{grp_id}'),
            ],
            [
                InlineKeyboardButton('File Secure', callback_data=f'setgs#file_secure#{settings["file_secure"]}#{grp_id}'),
                InlineKeyboardButton('✅ Yes' if settings["file_secure"] else '❌ No', callback_data=f'setgs#file_secure#{settings["file_secure"]}#{grp_id}'),
            ],
            [
                InlineKeyboardButton('IMDB', callback_data=f'setgs#imdb#{settings["imdb"]}#{grp_id}'),
                InlineKeyboardButton('✅ Yes' if settings["imdb"] else '❌ No', callback_data=f'setgs#imdb#{settings["imdb"]}#{grp_id}'),
            ],
            [
                InlineKeyboardButton('Spell Check', callback_data=f'setgs#spell_check#{settings["spell_check"]}#{grp_id}'),
                InlineKeyboardButton('✅ Yes' if settings["spell_check"] else '❌ No', callback_data=f'setgs#spell_check#{settings["spell_check"]}#{grp_id}'),
            ],
            [
                InlineKeyboardButton('Welcome', callback_data=f'setgs#welcome#{settings["welcome"]}#{grp_id}'),
                InlineKeyboardButton('✅ Yes' if settings["welcome"] else '❌ No', callback_data=f'setgs#welcome#{settings["welcome"]}#{grp_id}'),
            ],
        ]

        reply_markup = InlineKeyboardMarkup(buttons)
        await message.reply_text(
            text=f"<b>Change Your Settings for {title} As Your Wish ⚙</b>",
            reply_markup=reply_markup,
            disable_web_page_preview=True,
            parse_mode=enums.ParseMode.HTML,
            reply_to_message_id=message.id
        )


@Client.on_message(filters.command('set_template'))
async def save_template(client, message):
    sts = await message.reply("Checking template")
    userid = message.from_user.id if message.from_user else None
    if not userid:
        return await sts.edit(f"You are anonymous admin. Use /connect {message.chat.id} in PM")
    chat_type = message.chat.type

    if chat_type == enums.ChatType.PRIVATE:
        grpid = await active_connection(str(userid))
        if grpid is not None:
            grp_id = grpid
            try:
                chat = await client.get_chat(grpid)
                title = chat.title
            except Exception:
                await sts.edit("Make sure I'm present in your group!!", quote=True)
                return
        else:
            await sts.edit("I'm not connected to any groups!", quote=True)
            return

    elif chat_type in [enums.ChatType.GROUP, enums.ChatType.SUPERGROUP]:
        grp_id = message.chat.id
        title = message.chat.title
    else:
        return await sts.edit("Unsupported chat type.")

    st = await client.get_chat_member(grp_id, userid)
    if (
        st.status != enums.ChatMemberStatus.ADMINISTRATOR
        and st.status != enums.ChatMemberStatus.OWNER
        and str(userid) not in ADMINS
    ):
        return await sts.edit("Only admins can set template.")

    if len(message.command) < 2:
        return await sts.edit("Command Incomplete! Usage: `/set_template <template>`")

    template = message.text.split(" ", 1)[1]
    await save_group_settings(grp_id, 'template', template)
    await sts.edit(f"Successfully changed template for **{title}** to\n\n{template}")
