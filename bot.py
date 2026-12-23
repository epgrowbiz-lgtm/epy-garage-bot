import os
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    MessageHandler, ConversationHandler, filters, ContextTypes
)

BOT_TOKEN = "8850915901:AAFKyViSBn_rVmKuet08Wfc0kyVm9HvRb-4"
ADMIN_ID = 1737677266

CARS = {
    "myvi": "Myvi",
    "wira": "Wira",
    "ae86": "AE86",
    "honda_fd": "Honda FD",
    "ek9": "EK9"
}

SPECS = {
    "800": {"label": "800+ km/h", "price": "RM20 TNG"},
    "700": {"label": "700+ km/h", "price": "RM15 TNG"},
    "500": {"label": "500+ km/h", "price": "RM10 TNG"},
}

# Simpan order customer: {user_id: {"car":..., "spec":..., "price":...}}
user_orders = {}

# Simpan admin tengah reply customer mana: {admin_id: customer_id}
admin_replying = {}

WAITING_REPLY = 1

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [[InlineKeyboardButton(name, callback_data=f"car_{key}")] for key, name in CARS.items()]
    await update.message.reply_text(
        "🏎️ *EPY GARAGE SPEC*\n\nSila pilih kereta yang kau nak buat spec:",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="Markdown"
    )

async def car_selected(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    car_key = query.data.replace("car_", "")
    car_name = CARS[car_key]
    user_id = query.from_user.id
    user_orders[user_id] = {"car": car_name}

    keyboard = [[InlineKeyboardButton(f"{s['label']} - {s['price']}", callback_data=f"spec_{k}")] for k, s in SPECS.items()]
    keyboard.append([InlineKeyboardButton("🔙 Kembali", callback_data="back")])

    await query.edit_message_text(
        f"🚗 Kereta dipilih: *{car_name}*\n\nSila pilih spec kelajuan:",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="Markdown"
    )

async def spec_selected(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    spec_key = query.data.replace("spec_", "")
    spec = SPECS[spec_key]
    user_id = query.from_user.id

    if user_id not in user_orders:
        await query.edit_message_text("Sila tekan /start dulu.")
        return

    user_orders[user_id].update({"spec": spec["label"], "price": spec["price"]})
    car_name = user_orders[user_id]["car"]

    await query.edit_message_text(
        f"✅ *Ringkasan Order:*\n"
        f"🚗 Kereta: *{car_name}*\n"
        f"⚡ Spec: *{spec['label']}*\n"
        f"💰 Harga: *{spec['price']}*\n\n"
        f"⏳ Sila tunggu sebentar. Admin kami sedang semak pesanan kau dan akan reply dengan QR pembayaran secepat mungkin.\n"
        f"Terima kasih kerana bersabar 🙏",
        parse_mode="Markdown"
    )

    # Notify admin dengan butang Reply
    admin_kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("💬 Reply Customer", callback_data=f"reply_{user_id}")]
    ])
    await context.bot.send_message(
        chat_id=ADMIN_ID,
        text=(
            f"🔔 *ORDER BARU MASUK!*\n\n"
            f"👤 Nama: {query.from_user.full_name}\n"
            f"🔗 Username: @{query.from_user.username or '-'}\n"
            f"🆔 ID: `{user_id}`\n"
            f"🚗 Kereta: *{car_name}*\n"
            f"⚡ Spec: *{spec['label']}*\n"
            f"💰 Harga: *{spec['price']}*"
        ),
        reply_markup=admin_kb,
        parse_mode="Markdown"
    )

async def back(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await start(update, context)

async def admin_reply_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    customer_id = int(query.data.replace("reply_", ""))
    admin_replying[ADMIN_ID] = customer_id
    await query.message.reply_text(
        f"✍️ Taip mesej atau hantar gambar (QR/resit) untuk customer ID `{customer_id}`.\n"
        f"Tekan /cancel untuk batal.",
        parse_mode="Markdown"
    )
    return WAITING_REPLY

async def admin_send_to_customer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    customer_id = admin_replying.get(ADMIN_ID)
    if not customer_id:
        return

    try:
        if update.message.photo:
            await context.bot.send_photo(chat_id=customer_id, photo=update.message.photo[-1].file_id, caption=update.message.caption or "")
        elif update.message.document:
            await context.bot.send_document(chat_id=customer_id, document=update.message.document.file_id, caption=update.message.caption or "")
        elif update.message.text:
            await context.bot.send_message(chat_id=customer_id, text=update.message.text)
        await update.message.reply_text("✅ Mesej dihantar ke customer.")
    except Exception as e:
        await update.message.reply_text(f"❌ Gagal hantar: {e}")

    del admin_replying[ADMIN_ID]
    return ConversationHandler.END

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    admin_replying.pop(ADMIN_ID, None)
    await update.message.reply_text("Dibatalkan.")
    return ConversationHandler.END

async def customer_reply_to_admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # Bila customer reply balik, forward ke admin
    user = update.message.from_user
    await context.bot.send_message(
        chat_id=ADMIN_ID,
        text=(
            f"💬 *Mesej dari customer:*\n"
            f"👤 {user.full_name} (@{user.username or '-'})\n"
            f"🆔 `{user.id}`\n\n"
            f"{update.message.text or '[media]'}"
        ),
        parse_mode="Markdown"
    )

def main():
    app = Application.builder().token(BOT_TOKEN).build()

    conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(admin_reply_button, pattern="^reply_")],
        states={
            WAITING_REPLY: [
                MessageHandler(filters.TEXT | filters.PHOTO | filters.Document.ALL, admin_send_to_customer)
            ]
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(car_selected, pattern="^car_"))
    app.add_handler(CallbackQueryHandler(spec_selected, pattern="^spec_"))
    app.add_handler(CallbackQueryHandler(back, pattern="^back$"))
    app.add_handler(conv)

    # Reply dari customer ke admin
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, customer_reply_to_admin))

    print("Bot berjalan...")
    app.run_polling()

if __name__ == "__main__":
    main()
