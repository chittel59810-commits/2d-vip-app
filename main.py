import os
import threading
import requests
import telebot
from flask import Flask, send_file
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
from datetime import datetime
import pytz

# ================= CONFIG =================
BOT_TOKEN = "9106373620:AAHZXX6zRxfh5WrSqQ2xQlXilkpuC3wf50Y"
ADMIN_ID = 7102568821
FIREBASE_DB_URL = "https://d-admin-65099-default-rtdb.firebaseio.com"

RATE_2D = 80
RATE_3D = 550
# ==========================================

bot = telebot.TeleBot(BOT_TOKEN)
app = Flask(__name__)
mm_tz = pytz.timezone('Asia/Yangon')

# ---------------- FIREBASE HELPERS ----------------
def fb_get(path):
    try:
        res = requests.get(f"{FIREBASE_DB_URL}/{path}.json", timeout=10)
        return res.json()
    except:
        return None

def fb_patch(path, data):
    try:
        res = requests.patch(f"{FIREBASE_DB_URL}/{path}.json", json=data, timeout=10)
        return res.status_code == 200
    except:
        return False

def fb_put(path, data):
    try:
        res = requests.put(f"{FIREBASE_DB_URL}/{path}.json", json=data, timeout=10)
        return res.status_code == 200
    except:
        return False
        
def fb_post(path, data):
    try:
        res = requests.post(f"{FIREBASE_DB_URL}/{path}.json", json=data, timeout=10)
        return res.status_code == 200
    except:
        return False

def add_history(phone, h_type, amount, desc):
    now = datetime.now(mm_tz).strftime("%Y-%m-%d %I:%M %p")
    data = {"type": h_type, "amount": amount, "desc": desc, "time": now}
    fb_post(f"users/{phone}/history", data)

# ---------------- WEB SERVER ----------------
@app.route('/')
def serve_webapp():
    return send_file('index.html')

@app.route('/ping')
def ping():
    return "OK", 200

# ---------------- TELEGRAM ADMIN BOT ----------------
@bot.message_handler(commands=['start', 'admin'])
def send_admin_panel(message):
    if message.from_user.id != ADMIN_ID:
        bot.reply_to(message, "👑 **2D Htet Gyi VIP** မှ ကြိုဆိုပါသည်။", parse_mode="Markdown")
        return

    settings = fb_get("settings") or {}
    is_open = settings.get("is_open", True)
    status_str = "🟢 ဖွင့်ထားသည်" if is_open else "🔴 ပိတ်ထားသည်"

    markup = InlineKeyboardMarkup(row_width=2)
    markup.add(
        InlineKeyboardButton("📊 2D စာရင်းချုပ်", callback_data="sum_2d"),
        InlineKeyboardButton("🎲 3D စာရင်းချုပ်", callback_data="sum_3d"),
        InlineKeyboardButton("🔄 အဖွင့်/အပိတ် ပြောင်းရန်", callback_data="toggle_market"),
        InlineKeyboardButton("🚫 ပိတ်ဂဏန်း (Hot)", callback_data="set_hot"),
        InlineKeyboardButton("🏆 2D ပေါက်ဂဏန်း", callback_data="win_2d"),
        InlineKeyboardButton("🏆 3D ပေါက်ဂဏန်း", callback_data="win_3d")
    )
    bot.send_message(
        ADMIN_ID,
        f"👑 **2D Htet Gyi - Admin Control Panel**\nလက်ရှိအခြေအနေ: {status_str}",
        parse_mode="Markdown",
        reply_markup=markup
    )

@bot.callback_query_handler(func=lambda call: True)
def handle_callbacks(call):
    if call.from_user.id != ADMIN_ID:
        return

    if call.data.startswith("dep_"):
        _, decision, phone, amt_str = call.data.split("_")
        amt = int(amt_str)

        if decision == "ok":
            user_data = fb_get(f"users/{phone}")
            if not user_data:
                bot.answer_callback_query(call.id, "အကောင့်ရှာမတွေ့ပါ။")
                return
            new_bal = (user_data.get("balance", 0)) + amt
            fb_patch(f"users/{phone}", {"balance": new_bal})
            add_history(phone, "Deposit", amt, "ငွေသွင်း အောင်မြင်သည်")
            tag = f"\n\n✅ **APPROVED** (လက်ကျန်ငွေ: {new_bal:,} Ks)"
            bot.answer_callback_query(call.id, "✅ ငွေသွင်းမှု အတည်ပြုပြီးပါပြီ။")
        else:
            add_history(phone, "Deposit", amt, "ငွေသွင်း ပယ်ချခံရသည်")
            tag = "\n\n❌ **REJECTED**"
            bot.answer_callback_query(call.id, "❌ ပယ်ဖျက်လိုက်ပါပြီ။")

        try:
            if call.message.photo:
                bot.edit_message_caption(call.message.caption + tag, ADMIN_ID, call.message.message_id, parse_mode="Markdown")
            else:
                bot.edit_message_text(call.message.text + tag, ADMIN_ID, call.message.message_id, parse_mode="Markdown")
        except Exception as e:
            print("Edit Error:", e)

    elif call.data.startswith("wd_"):
        _, decision, phone, amt_str = call.data.split("_")
        amt = int(amt_str)
        if decision == "ok":
            add_history(phone, "Withdraw", amt, "ငွေထုတ် အောင်မြင်သည်")
            bot.answer_callback_query(call.id, "✅ ငွေထုတ်မှု အတည်ပြုပြီးပါပြီ။")
            tag = "\n\n✅ **APPROVED**"
        else:
            user_data = fb_get(f"users/{phone}")
            if user_data:
                new_bal = user_data.get("balance", 0) + amt
                fb_patch(f"users/{phone}", {"balance": new_bal})
            add_history(phone, "Withdraw", amt, "ငွေထုတ် ပယ်ချခံရသည် (ငွေပြန်အမ်းပါသည်)")
            bot.answer_callback_query(call.id, "❌ ငွေထုတ်မှု ပယ်ချလိုက်ပါပြီ။")
            tag = "\n\n❌ **REJECTED** (Refunded)"
            
        try:
            bot.edit_message_text(call.message.text + tag, ADMIN_ID, call.message.message_id, parse_mode="Markdown")
        except:
            pass

    elif call.data in ["sum_2d", "sum_3d"]:
        db_node = "bets_2d" if call.data == "sum_2d" else "bets_3d"
        title = "2D" if call.data == "sum_2d" else "3D"
        bets = fb_get(db_node) or {}
        grouped = {}
        total = 0
        for _, b in bets.items():
            if b.get("status") == "ACTIVE":
                for num, amt in b.get("items", {}).items():
                    grouped[num] = grouped.get(num, 0) + amt
                    total += amt

        if not grouped:
            bot.answer_callback_query(call.id, f"{title} စာရင်းမရှိသေးပါ။")
            return

        lines = "\n".join([f"{n} - {grouped[n]}" for n in sorted(grouped.keys())])
        bot.send_message(ADMIN_ID, f"📊 **အပေါ်ဒိုင်တင်ရန် {title} စာရင်းချုပ်**\n\n```\n{lines}\n```\nစုစုပေါင်း: **{total:,} ကျပ်**", parse_mode="Markdown")

    elif call.data == "toggle_market":
        settings = fb_get("settings") or {}
        new_state = not settings.get("is_open", True)
        fb_patch("settings", {"is_open": new_state})
        msg = "🟢 စာရင်းလက်ခံမှု **ဖွင့်လိုက်ပါပြီ**။" if new_state else "🔴 စာရင်းလက်ခံမှု **ပိတ်လိုက်ပါပြီ**။"
        bot.send_message(ADMIN_ID, msg, parse_mode="Markdown")

    elif call.data == "set_hot":
        msg = bot.send_message(ADMIN_ID, "🚫 ပိတ်ဂဏန်းများကို ကော်မာခံပြီး ရိုက်ထည့်ပါ (ဥပမာ- `12,45,89` သို့မဟုတ် အားလုံးပြန်ဖွင့်ရန် `none`):", parse_mode="Markdown")
        bot.register_next_step_handler(msg, save_hot_numbers)

    elif call.data in ["win_2d", "win_3d"]:
        mode = "2D" if call.data == "win_2d" else "3D"
        msg = bot.send_message(ADMIN_ID, f"🏆 ထွက်ရှိသော **{mode} ပေါက်ဂဏန်း** ကို ရိုက်ထည့်ပါ:", parse_mode="Markdown")
        bot.register_next_step_handler(msg, lambda m: settle_winners(m, mode))


def save_hot_numbers(message):
    if message.from_user.id != ADMIN_ID: return
    txt = "" if message.text.strip().lower() == "none" else message.text.replace(" ", "")
    fb_patch("settings", {"hot_numbers": txt})
    bot.send_message(ADMIN_ID, f"✅ ပိတ်ဂဏန်းများ သတ်မှတ်ပြီးပါပြီ: `{txt or 'မရှိပါ'}`", parse_mode="Markdown")

def settle_winners(message, mode):
    if message.from_user.id != ADMIN_ID: return
    win_num = message.text.strip()
    req_len = 2 if mode == "2D" else 3
    if len(win_num) != req_len or not win_num.isdigit():
        bot.send_message(ADMIN_ID, f"❌ {mode} ဂဏန်း {req_len} လုံး မှန်ကန်စွာ ရိုက်ထည့်ပါ။")
        return

    db_node = "bets_2d" if mode == "2D" else "bets_3d"
    rate = RATE_2D if mode == "2D" else RATE_3D
    bets = fb_get(db_node) or {}
    winners_map = {}
    
    for key, b in bets.items():
        if b.get("status") == "ACTIVE":
            items = b.get("items", {})
            if win_num in items:
                phone = b.get("user_phone")
                amt = items[win_num]
                winners_map[phone] = winners_map.get(phone, 0) + amt
            # Set to SETTLED so it disappears from user active bets
            fb_patch(f"{db_node}/{key}", {"status": "SETTLED"})

    report = f"🏆 **{mode} ပေါက်ဂဏန်း ({win_num}) စာရင်းရှင်းတမ်း**\n\n"
    if not winners_map:
        report += "ယခုပွဲစဉ်တွင် ပေါက်သူ မရှိပါ။"
    else:
        for phone, win_amt in winners_map.items():
            payout = win_amt * rate
            u = fb_get(f"users/{phone}")
            if u:
                new_bal = u.get("balance", 0) + payout
                fb_patch(f"users/{phone}", {"balance": new_bal})
                add_history(phone, "Win", payout, f"{mode} ({win_num}) ပေါက်ငွေ")
                report += f"• **{u.get('name')}** (`{phone}`): {win_amt:,} Ks ပေါက် -> လျော်ကြေး **{payout:,} Ks** ထည့်ပေးပြီး\n"

    bot.send_message(ADMIN_ID, report, parse_mode="Markdown")

def run_bot():
    bot.infinity_polling(skip_pending=True)

if __name__ == "__main__":
    threading.Thread(target=run_bot, daemon=True).start()
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
