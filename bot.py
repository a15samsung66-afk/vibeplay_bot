import io
import json
import os
import random
import telebot
from telebot import types

try:
    from PIL import Image, ImageDraw
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False

# ==========================================
# 1. CONFIGURATION
# ==========================================
TOKEN = os.environ.get("BOT_TOKEN", "").strip()
CHANNEL_URL = "https://t.me/your_vibeplay_channel"  # Optional

bot = telebot.TeleBot(TOKEN)
DATA_FILE = "vibeplay_data.json"

DECORATIONS = {
    "star": ("⭐", "Golden Star"),
    "lights": ("💡", "Fairy Lights"),
    "bauble": ("🔴", "Red Bauble"),
    "gold": ("🟡", "Gold Ornament"),
    "cane": ("🍬", "Candy Cane"),
    "gift": ("🎁", "Gift Box"),
    "flake": ("❄️", "Snowflake"),
    "bell": ("🔔", "Festive Bell"),
}

# In-memory active Tic-Tac-Toe games: {chat_id: {"board": [...], "level": "normal"}}
ttt_games = {}
# In-memory Friend Quiz session: {uid: {"step": int, "answers": list}}
friend_quiz = {}


# ==========================================
# 2. STORAGE HELPERS
# ==========================================
def load_data():
    if not os.path.exists(DATA_FILE):
        return {"users": {}, "trees": {}}
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            data.setdefault("users", {})
            data.setdefault("trees", {})
            return data
    except Exception:
        return {"users": {}, "trees": {}}


def save_data(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def get_bot_username():
    return bot.get_me().username


def ensure_user(user):
    data = load_data()
    uid = str(user.id)
    if uid not in data["users"]:
        data["users"][uid] = {
            "name": user.first_name or "Player",
            "username": user.username or "",
            "plays": 0,
            "invites": 0,
        }
    if uid not in data["trees"]:
        data["trees"][uid] = {
            "items": [],          # list of decoration keys added
            "pending_item": None, # decoration key waiting for a friend invite
            "helpers": [],        # list of helper names/ids
        }
    save_data(data)
    return data


def add_play(uid):
    data = load_data()
    s_uid = str(uid)
    if s_uid in data["users"]:
        data["users"][s_uid]["plays"] = data["users"][s_uid].get("plays", 0) + 1
        save_data(data)


def render_tree_text(tree_items):
    count = len(tree_items)
    icons = " ".join(DECORATIONS[k][0] for k in tree_items if k in DECORATIONS)
    if not icons:
        icons = "(Empty — invite a friend to add your 1st decoration!)"
    return (
        f"🎄 *VibePlay Tree* (*{count}/8* decorations)\n"
        "        ⭐\n"
        "       /  \\\n"
        "      /    \\\n"
        "     /  🎄  \\\n"
        "    /________\\\n"
        "       |  |\n"
        f"Added items: {icons}"
    )


def render_tree_image_bytes(tree_items):
    """Generates a clean PNG showing the tree and exact added decorations count."""
    if not PIL_AVAILABLE:
        return None
    w, h = 600, 600
    img = Image.new("RGB", (w, h), (16, 18, 38))
    draw = ImageDraw.Draw(img)

    # Outer frame
    draw.rectangle([20, 20, w - 20, h - 20], outline=(0, 229, 255), width=4)

    # Trunk
    draw.rectangle([270, 430, 330, 515], fill=(120, 72, 40))

    # Three evergreen tiers
    tiers = [
        [(300, 110), (190, 240), (410, 240)],
        [(300, 190), (155, 340), (445, 340)],
        [(300, 275), (120, 440), (480, 440)],
    ]
    for poly in tiers:
        draw.polygon(poly, fill=(24, 150, 82), outline=(70, 230, 130))

    # Place visual markers based on how many decorations were added (up to 8)
    slots = [
        (300, 100),  # 1 - top
        (240, 220),  # 2
        (360, 220),  # 3
        (205, 315),  # 4
        (395, 315),  # 5
        (175, 410),  # 6
        (300, 380),  # 7
        (425, 410),  # 8
    ]
    palette = [
        (255, 215, 0),
        (255, 240, 120),
        (255, 70, 90),
        (255, 195, 40),
        (255, 120, 180),
        (0, 220, 255),
        (180, 245, 255),
        (255, 230, 100),
    ]
    for idx in range(min(len(tree_items), 8)):
        cx, cy = slots[idx]
        col = palette[idx]
        draw.ellipse([cx - 16, cy - 16, cx + 16, cy + 16], fill=col, outline=(255, 255, 255), width=2)

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf


# ==========================================
# 3. KEYBOARDS
# ==========================================
def main_menu_kb():
    kb = types.InlineKeyboardMarkup(row_width=1)
    kb.add(
        types.InlineKeyboardButton("🎄 Tree Decoration", callback_data="menu_tree"),
        types.InlineKeyboardButton("⚔️ Duel & Strategy (2 Games)", callback_data="menu_duel"),
        types.InlineKeyboardButton("🤝 Friends & Social (2 Games)", callback_data="menu_friends"),
        types.InlineKeyboardButton("🧠 Quick & Logic (2 Games)", callback_data="menu_quick"),
        types.InlineKeyboardButton("👥 Invite & Community Stats", callback_data="menu_community"),
    )
    return kb


def back_main_kb():
    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("⬅️ Back to Main Menu", callback_data="menu_main"))
    return kb


def tree_menu_kb():
    kb = types.InlineKeyboardMarkup(row_width=2)
    keys = list(DECORATIONS.keys())
    buttons = [
        types.InlineKeyboardButton(f"{DECORATIONS[k][0]} {DECORATIONS[k][1]}", callback_data=f"dec_pick_{k}")
        for k in keys
    ]
    for i in range(0, len(buttons), 2):
        kb.add(buttons[i], buttons[i + 1])
    kb.add(types.InlineKeyboardButton("🖼️ Get Tree Image", callback_data="tree_image"))
    kb.add(types.InlineKeyboardButton("⬅️ Back to Main Menu", callback_data="menu_main"))
    return kb


def duel_menu_kb():
    kb = types.InlineKeyboardMarkup(row_width=1)
    kb.add(
        types.InlineKeyboardButton("✊✋✌️ Rock Paper Scissors", callback_data="game_rps_levels"),
        types.InlineKeyboardButton("❌⭕ Tic-Tac-Toe (X O)", callback_data="game_ttt_levels"),
        types.InlineKeyboardButton("⬅️ Back to Main Menu", callback_data="menu_main"),
    )
    return kb


def friends_menu_kb():
    kb = types.InlineKeyboardMarkup(row_width=1)
    kb.add(
        types.InlineKeyboardButton("🕵️ About My Friend", callback_data="game_about_friend"),
        types.InlineKeyboardButton("💞 Friend Vibe Match", callback_data="game_vibe_match"),
        types.InlineKeyboardButton("⬅️ Back to Main Menu", callback_data="menu_main"),
    )
    return kb


def quick_menu_kb():
    kb = types.InlineKeyboardMarkup(row_width=1)
    kb.add(
        types.InlineKeyboardButton("🎯 Number Guess (1–5)", callback_data="game_guess"),
        types.InlineKeyboardButton("🧩 Logic Riddle", callback_data="game_riddle"),
        types.InlineKeyboardButton("⬅️ Back to Main Menu", callback_data="menu_main"),
    )
    return kb


def level_select_kb(game_prefix):
    kb = types.InlineKeyboardMarkup(row_width=3)
    kb.add(
        types.InlineKeyboardButton("🟢 Easy", callback_data=f"{game_prefix}_lvl_easy"),
        types.InlineKeyboardButton("🟡 Normal", callback_data=f"{game_prefix}_lvl_normal"),
        types.InlineKeyboardButton("🔴 Expert", callback_data=f"{game_prefix}_lvl_expert"),
    )
    kb.add(types.InlineKeyboardButton("👥 Invite Friend to Play", callback_data=f"{game_prefix}_invite_friend"))
    kb.add(types.InlineKeyboardButton("⬅️ Back to Duel Games", callback_data="menu_duel"))
    return kb


def ttt_board_kb(board, level):
    kb = types.InlineKeyboardMarkup(row_width=3)
    row_btns = []
    for idx, cell in enumerate(board):
        label = cell if cell != " " else "⬜"
        row_btns.append(types.InlineKeyboardButton(label, callback_data=f"ttt_move_{level}_{idx}"))
        if len(row_btns) == 3:
            kb.add(*row_btns)
            row_btns = []
    kb.add(
        types.InlineKeyboardButton("🔁 Restart", callback_data=f"ttt_lvl_{level}"),
        types.InlineKeyboardButton("⬅️ Duel Menu", callback_data="menu_duel"),
    )
    return kb


# ==========================================
# 4. START & DEEP LINKS (TREE HELP & DUEL)
# ==========================================
@bot.message_handler(commands=["start"])
def cmd_start(message):
    ensure_user(message.from_user)
    helper_user = message.from_user
    helper_id = str(helper_user.id)
    helper_name = helper_user.first_name or "Your friend"

    parts = message.text.split(maxsplit=1)
    if len(parts) > 1:
        payload = parts[1].strip()

        # Tree decoration helper link: dec_<owner_id>_<item_key>
        if payload.startswith("dec_"):
            chunks = payload.split("_")
            if len(chunks) >= 3:
                owner_id = chunks[1]
                item_key = "_".join(chunks[2:])
                data = load_data()
                if owner_id in data["trees"] and item_key in DECORATIONS:
                    tree = data["trees"][owner_id]
                    if len(tree["items"]) < 8:
                        tree["items"].append(item_key)
                        tree["pending_item"] = None
                        tree.setdefault("helpers", []).append(helper_name)
                        data["users"].setdefault(owner_id, {})
                        data["users"][owner_id]["invites"] = data["users"][owner_id].get("invites", 0) + 1
                        save_data(data)

                        owner_name = data["users"].get(owner_id, {}).get("name", "your friend")
                        emoji, item_label = DECORATIONS[item_key]
                        bot.send_message(
                            message.chat.id,
                            f"🎄 You helped *{owner_name}* add *{emoji} {item_label}* to their VibePlay tree!\n"
                            f"Total decorations on their tree: *{len(tree['items'])}/8*.",
                            parse_mode="Markdown"
                        )
                        try:
                            bot.send_message(
                                int(owner_id),
                                f"🎉 *{helper_name}* joined via your invite and added *{emoji} {item_label}* to your VibePlay tree (*{len(tree['items'])}/8*)!",
                                parse_mode="Markdown"
                            )
                        except Exception:
                            pass

        # Friend duel invite link: duel_<inviter_id>
        elif payload.startswith("duel_"):
            inviter_id = payload.replace("duel_", "").strip()
            data = load_data()
            inviter_name = data["users"].get(inviter_id, {}).get("name", "Your friend")
            bot.send_message(
                message.chat.id,
                f"⚔️ *{inviter_name}* invited you to a *VibePlay* duel!\n"
                "Play against AI levels or start your own game below.",
                parse_mode="Markdown"
            )

    bot.send_message(
        message.chat.id,
        "🎮 Welcome to *VibePlay*!\n"
        "Play diverse English mini-games, decorate your tree with friends, and compete across modes.",
        parse_mode="Markdown",
        reply_markup=main_menu_kb()
    )


# ==========================================
# 5. CALLBACK HANDLER
# ==========================================
@bot.callback_query_handler(func=lambda call: True)
def on_callback(call):
    user = call.from_user
    uid = user.id
    s_uid = str(uid)
    chat_id = call.message.chat.id
    msg_id = call.message.message_id
    data_str = call.data
    ensure_user(user)

    try:
        # --- MAIN & SUBMENUS ---
        if data_str == "menu_main":
            bot.edit_message_text(
                "🏠 *VibePlay — Main Menu*\nSelect a mode to play:",
                chat_id=chat_id,
                message_id=msg_id,
                parse_mode="Markdown",
                reply_markup=main_menu_kb()
            )

        elif data_str == "menu_tree":
            db = load_data()
            items = db["trees"].get(s_uid, {}).get("items", [])
            text = (
                "🎄 *Tree Decoration*\n"
                "Create & decorate your tree with *8* possible items.\n"
                "Tap a decoration below, invite *1 friend* to place it on your tree, or tap *Get Tree Image*!\n\n"
                + render_tree_text(items)
            )
            bot.edit_message_text(
                text,
                chat_id=chat_id,
                message_id=msg_id,
                parse_mode="Markdown",
                reply_markup=tree_menu_kb()
            )

        elif data_str.startswith("dec_pick_"):
            item_key = data_str.replace("dec_pick_", "")
            if item_key not in DECORATIONS:
                bot.answer_callback_query(call.id, "Unknown decoration.")
                return
            db = load_data()
            tree = db["trees"][s_uid]
            if len(tree["items"]) >= 8:
                bot.answer_callback_query(call.id, "Your tree already has all 8/8 decorations!", show_alert=True)
                return
            tree["pending_item"] = item_key
            save_data(db)

            emoji, label = DECORATIONS[item_key]
            bot_user = get_bot_username()
            invite_url = f"https://t.me/{bot_user}?start=dec_{uid}_{item_key}"

            text = (
                f"🎄 *Add {emoji} {label} to Your Tree*\n\n"
                "Invite *1 friend* using your link below so they can add this decoration to your tree:\n\n"
                f"`{invite_url}`\n\n"
                f"Current decorations: *{len(tree['items'])}/8*"
            )
            kb = types.InlineKeyboardMarkup(row_width=1)
            kb.add(
                types.InlineKeyboardButton("🖼️ Get Tree Image", callback_data="tree_image"),
                types.InlineKeyboardButton("⬅️ Back to Decorations", callback_data="menu_tree"),
            )
            bot.edit_message_text(
                text,
                chat_id=chat_id,
                message_id=msg_id,
                parse_mode="Markdown",
                reply_markup=kb
            )

        elif data_str == "tree_image":
            db = load_data()
            items = db["trees"].get(s_uid, {}).get("items", [])
            img_bytes = render_tree_image_bytes(items)
            caption = f"🎄 *Your VibePlay Tree* — *{len(items)}/8* decorations added."
            if img_bytes:
                bot.send_photo(chat_id, photo=img_bytes, caption=caption, parse_mode="Markdown")
            else:
                bot.send_message(chat_id, render_tree_text(items), parse_mode="Markdown")
            bot.answer_callback_query(call.id, "Tree image generated!")

        # --- DUEL & STRATEGY (2 GAMES) ---
        elif data_str == "menu_duel":
            bot.edit_message_text(
                "⚔️ *Duel & Strategy*\nChoose a game, pick *Easy / Normal / Expert* AI, or invite a friend:",
                chat_id=chat_id,
                message_id=msg_id,
                parse_mode="Markdown",
                reply_markup=duel_menu_kb()
            )

        elif data_str == "game_rps_levels":
            bot.edit_message_text(
                "✊✋✌️ *Rock Paper Scissors*\nSelect difficulty level or invite a friend:",
                chat_id=chat_id,
                message_id=msg_id,
                parse_mode="Markdown",
                reply_markup=level_select_kb("rps")
            )

        elif data_str.startswith("rps_lvl_"):
            level = data_str.replace("rps_lvl_", "")
            kb = types.InlineKeyboardMarkup(row_width=3)
            kb.add(
                types.InlineKeyboardButton("✊ Rock", callback_data=f"rps_go_{level}_rock"),
                types.InlineKeyboardButton("✋ Paper", callback_data=f"rps_go_{level}_paper"),
                types.InlineKeyboardButton("✌️ Scissors", callback_data=f"rps_go_{level}_scissors"),
            )
            kb.add(types.InlineKeyboardButton("⬅️ Back", callback_data="game_rps_levels"))
            bot.edit_message_text(
                f"✊✋✌️ *Rock Paper Scissors* (*{level.upper()}*)\nMake your move:",
                chat_id=chat_id,
                message_id=msg_id,
                parse_mode="Markdown",
                reply_markup=kb
            )

        elif data_str.startswith("rps_go_"):
            add_play(uid)
            _, _, level, p_move = data_str.split("_")
            beats = {"rock": "scissors", "paper": "rock", "scissors": "paper"}
            loses_to = {"rock": "paper", "paper": "scissors", "scissors": "rock"}

            if level == "easy":
                b_move = random.choice([beats[p_move], p_move])
            elif level == "expert":
                b_move = loses_to[p_move] if random.random() < 0.7 else random.choice(["rock", "paper", "scissors"])
            else:
                b_move = random.choice(["rock", "paper", "scissors"])

            if p_move == b_move:
                outcome = "🤝 *Draw!*"
            elif beats[p_move] == b_move:
                outcome = "🏆 *You Win!*"
            else:
                outcome = "🤖 *VibePlay Bot Wins!*"

            kb = types.InlineKeyboardMarkup(row_width=1)
            kb.add(
                types.InlineKeyboardButton("🔁 Play Again", callback_data=f"rps_lvl_{level}"),
                types.InlineKeyboardButton("⬅️ Back to Duel Games", callback_data="menu_duel"),
            )
            bot.edit_message_text(
                f"✊✋✌️ *Rock Paper Scissors* (*{level.upper()}*)\n\n"
                f"• You: *{p_move.capitalize()}*\n"
                f"• Bot: *{b_move.capitalize()}*\n\n"
                f"{outcome}",
                chat_id=chat_id,
                message_id=msg_id,
                parse_mode="Markdown",
                reply_markup=kb
            )

        elif data_str == "game_ttt_levels":
            bot.edit_message_text(
                "❌⭕ *Tic-Tac-Toe (X O)*\nSelect AI difficulty or invite a friend:",
                chat_id=chat_id,
                message_id=msg_id,
                parse_mode="Markdown",
                reply_markup=level_select_kb("ttt")
            )

        elif data_str.startswith("ttt_lvl_"):
            level = data_str.replace("ttt_lvl_", "")
            board = [" "] * 9
            ttt_games[chat_id] = {"board": board, "level": level}
            bot.edit_message_text(
                f"❌⭕ *Tic-Tac-Toe* (*{level.upper()}*)\nYou are *❌*, Bot is *⭕*. Tap a square:",
                chat_id=chat_id,
                message_id=msg_id,
                parse_mode="Markdown",
                reply_markup=ttt_board_kb(board, level)
            )

        elif data_str.startswith("ttt_move_"):
            _, _, level, idx_s = data_str.split("_")
            idx = int(idx_s)
            game = ttt_games.get(chat_id)
            if not game:
                game = {"board": [" "] * 9, "level": level}
                ttt_games[chat_id] = game
            board = game["board"]
            if board[idx] != " ":
                bot.answer_callback_query(call.id, "Square already taken!")
                return

            add_play(uid)
            board[idx] = "❌"

            def check_winner(b):
                wins = [
                    (0, 1, 2), (3, 4, 5), (6, 7, 8),
                    (0, 3, 6), (1, 4, 7), (2, 5, 8),
                    (0, 4, 8), (2, 4, 6),
                ]
                for a, c, d in wins:
                    if b[a] != " " and b[a] == b[c] == b[d]:
                        return b[a]
                if " " not in b:
                    return "DRAW"
                return None

            res = check_winner(board)
            if not res:
                empty_spots = [i for i, v in enumerate(board) if v == " "]
                if empty_spots:
                    if level == "expert" and 4 in empty_spots:
                        b_idx = 4
                    elif level == "normal" and len(empty_spots) > 1:
                        b_idx = random.choice(empty_spots)
                    else:
                        b_idx = random.choice(empty_spots)
                    board[b_idx] = "⭕"
                res = check_winner(board)

            status_line = "Tap a square:"
            if res == "❌":
                status_line = "🏆 *You (❌) won the match!*"
            elif res == "⭕":
                status_line = "🤖 *Bot (⭕) won the match!*"
            elif res == "DRAW":
                status_line = "🤝 *It's a draw!*"

            bot.edit_message_text(
                f"❌⭕ *Tic-Tac-Toe* (*{level.upper()}*)\n{status_line}",
                chat_id=chat_id,
                message_id=msg_id,
                parse_mode="Markdown",
                reply_markup=ttt_board_kb(board, level)
            )

        elif data_str.endswith("_invite_friend"):
            bot_user = get_bot_username()
            link = f"https://t.me/{bot_user}?start=duel_{uid}"
            bot.edit_message_text(
                "👥 *Invite a Friend to Duel*\n\n"
                "Send this link to your friend to join *VibePlay*:\n"
                f"`{link}`",
                chat_id=chat_id,
                message_id=msg_id,
                parse_mode="Markdown",
                reply_markup=back_main_kb()
            )

        # --- FRIENDS & SOCIAL (2 GAMES) ---
        elif data_str == "menu_friends":
            bot.edit_message_text(
                "🤝 *Friends & Social*\nTwo fun games about friends and compatibility:",
                chat_id=chat_id,
                message_id=msg_id,
                parse_mode="Markdown",
                reply_markup=friends_menu_kb()
            )

        elif data_str == "game_about_friend":
            add_play(uid)
            prompts = [
                ("What is your friend's go-to weekend activity?", "Gaming & Chill 🎮"),
                ("If your friend picked a superpower, what would it be?", "Teleportation ⚡"),
                ("What kind of games does your friend enjoy most?", "Fast Strategy & Puzzles 🧩"),
            ]
            q, sample = random.choice(prompts)
            bot_user = get_bot_username()
            share_link = f"https://t.me/{bot_user}?start=duel_{uid}"
            kb = types.InlineKeyboardMarkup(row_width=1)
            kb.add(
                types.InlineKeyboardButton("🔁 Next Friend Prompt", callback_data="game_about_friend"),
                types.InlineKeyboardButton("⬅️ Back to Friends Games", callback_data="menu_friends"),
            )
            bot.edit_message_text(
                f"🕵️ *About My Friend*\n\n"
                f"*Prompt:* {q}\n"
                f"*Suggested Answer:* _{sample}_\n\n"
                f"Challenge your friend via: `{share_link}`",
                chat_id=chat_id,
                message_id=msg_id,
                parse_mode="Markdown",
                reply_markup=kb
            )

        elif data_str == "game_vibe_match":
            add_play(uid)
            score = random.randint(68, 99)
            vibes = ["Dynamic Duo 🔥", "True Strategists 🧠", "Unstoppable Squad 🚀"]
            kb = types.InlineKeyboardMarkup(row_width=1)
            kb.add(
                types.InlineKeyboardButton("🔁 Check Another Vibe", callback_data="game_vibe_match"),
                types.InlineKeyboardButton("⬅️ Back to Friends Games", callback_data="menu_friends"),
            )
            bot.edit_message_text(
                f"💞 *Friend Vibe Match*\n\n"
                f"• Friendship Synergy: *{score}%*\n"
                f"• Team Title: *{random.choice(vibes)}*",
                chat_id=chat_id,
                message_id=msg_id,
                parse_mode="Markdown",
                reply_markup=kb
            )

        # --- QUICK & LOGIC (2 GAMES) ---
        elif data_str == "menu_quick":
            bot.edit_message_text(
                "🧠 *Quick & Logic*\nFast solo English mini-games:",
                chat_id=chat_id,
                message_id=msg_id,
                parse_mode="Markdown",
                reply_markup=quick_menu_kb()
            )

        elif data_str == "game_guess":
            add_play(uid)
            target = random.randint(1, 5)
            guess = random.randint(1, 5)
            outcome = "🎉 *Spot on! You guessed it!*" if target == guess else f"🎲 Your guess: *{guess}* | Secret number: *{target}*"
            kb = types.InlineKeyboardMarkup(row_width=1)
            kb.add(
                types.InlineKeyboardButton("🔁 Play Again", callback_data="game_guess"),
                types.InlineKeyboardButton("⬅️ Back to Quick Games", callback_data="menu_quick"),
            )
            bot.edit_message_text(
                f"🎯 *Number Guess (1–5)*\n\n{outcome}",
                chat_id=chat_id,
                message_id=msg_id,
                parse_mode="Markdown",
                reply_markup=kb
            )

        elif data_str == "game_riddle":
            add_play(uid)
            riddles = [
                ("What has keys that open no locks, and space but no room?", "A keyboard! ⌨️"),
                ("What gets wet while drying?", "A towel! 🧺"),
                ("What has hands and a face, but can't hold anything or smile?", "A clock! ⏰"),
            ]
            q, ans = random.choice(riddles)
            kb = types.InlineKeyboardMarkup(row_width=1)
            kb.add(
                types.InlineKeyboardButton("🔁 Next Riddle", callback_data="game_riddle"),
                types.InlineKeyboardButton("⬅️ Back to Quick Games", callback_data="menu_quick"),
            )
            bot.edit_message_text(
                f"🧩 *Logic Riddle*\n\n*Riddle:* {q}\n*Answer:* ||{ans}||",
                chat_id=chat_id,
                message_id=msg_id,
                parse_mode="Markdown",
                reply_markup=kb
            )

        # --- INVITE & COMMUNITY STATS ---
        elif data_str == "menu_community":
            db = load_data()
            users = db["users"]
            u_stat = users.get(s_uid, {})
            bot_user = get_bot_username()
            ref_link = f"https://t.me/{bot_user}?start=duel_{uid}"

            kb = types.InlineKeyboardMarkup(row_width=1)
            if CHANNEL_URL.startswith("https://t.me/") and "your_vibeplay_channel" not in CHANNEL_URL:
                kb.add(types.InlineKeyboardButton("📢 Join VibePlay Channel", url=CHANNEL_URL))
            kb.add(types.InlineKeyboardButton("⬅️ Back to Main Menu", callback_data="menu_main"))

            bot.edit_message_text(
                "👥 *VibePlay Invite & Stats*\n\n"
                f"• Total Players: *{len(users)}*\n"
                f"• Your Games Played: *{u_stat.get('plays', 0)}*\n"
                f"• Your Invites: *{u_stat.get('invites', 0)}*\n\n"
                f"Your invite link:\n`{ref_link}`",
                chat_id=chat_id,
                message_id=msg_id,
                parse_mode="Markdown",
                reply_markup=kb
            )

        bot.answer_callback_query(call.id)

    except Exception as e:
        print(f"Callback error: {e}")


# ==========================================
# 6. RUN BOT
# ==========================================
if __name__ == "__main__":
    print("VibePlay bot is running...")
    bot.infinity_polling(skip_pending=True)
