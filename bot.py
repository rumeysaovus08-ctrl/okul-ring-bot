import logging
from telegram import Update, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
import qrcode
from io import BytesIO

# Loglama ayarları
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)

# BOT TOKEN (GÜVENLİK İÇİN ÜRETİM ORTAMINDA .env DOSYASINDA SAKLAYIN!)
TOKEN = "8368935264:AAEEIE5m-aQALCOEJSZmw2CQXD7ogjv3uKk"

# Durak bilgileri (örnek)
DURAKLAR = {
    "D1": {"ad": "Ana Kapı", "esik": 10, "bekleyenler": []},
    "D2": {"ad": "Mühendislik Fakültesi", "esik": 8, "bekleyenler": []},
    "D3": {"ad": "Kütüphane", "esik": 12, "bekleyenler": []}
}

# Şoför chat ID'leri (şoförler /sofor_kayit komutuyla kayıt olacak)
SOFORLER = []


# /start komutu
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [
        [KeyboardButton("📍 Durak Seç")],
        [KeyboardButton("📊 Durum Görüntüle")],
        [KeyboardButton("❌ İptal Et")]
    ]
    reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    
    await update.message.reply_text(
        "🚌 *Okul Ring Sistemi*\n\n"
        "Hoş geldiniz! Bu bot ile:\n"
        "• Durağa geldiğinizde kayıt olabilirsiniz\n"
        "• Ring durumunu takip edebilirsiniz\n"
        "• Yeterli kişi toplanınca şoföre bildirim gider\n\n"
        "Başlamak için aşağıdaki butonları kullanın!",
        reply_markup=reply_markup,
        parse_mode='Markdown'
    )


# Durak seçimi
async def durak_sec(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = []
    for durak_id, bilgi in DURAKLAR.items():
        bekleyen_sayisi = len(bilgi["bekleyenler"])
        keyboard.append([KeyboardButton(f"{durak_id} - {bilgi['ad']} ({bekleyen_sayisi}/{bilgi['esik']})")])
    
    keyboard.append([KeyboardButton("🔙 Ana Menü")])
    reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    
    await update.message.reply_text(
        "📍 *Hangi duraktasınız?*\n\n"
        "Lütfen durağınızı seçin:",
        reply_markup=reply_markup,
        parse_mode='Markdown'
    )


# Durağa kayıt olma
async def duraga_kayit(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    user_id = update.effective_user.id
    user_name = update.effective_user.first_name
    
    # Durak ID'sini çıkar (örn: "D1 - Ana Kapı (0/10)" -> "D1")
    durak_id = text.split(" ")[0]
    
    if durak_id not in DURAKLAR:
        await update.message.reply_text("❌ Geçersiz durak seçimi!")
        return
    
    durak = DURAKLAR[durak_id]
    
    # Kullanıcı zaten kayıtlı mı?
    if user_id in durak["bekleyenler"]:
        await update.message.reply_text(f"⚠️ Zaten {durak['ad']} durağında kayıtlısınız!")
        return
    
    # Kullanıcıyı kaydet
    durak["bekleyenler"].append(user_id)
    bekleyen_sayisi = len(durak["bekleyenler"])
    
    await update.message.reply_text(
        f"✅ *{durak['ad']}* durağına kaydoldunuz!\n\n"
        f"👥 Şu an bekleyen: {bekleyen_sayisi}/{durak['esik']}\n"
        f"⏳ Ring için gereken: {durak['esik']} kişi",
        parse_mode='Markdown'
    )
    
    # Eşik değerine ulaşıldı mı?
    if bekleyen_sayisi >= durak["esik"]:
        await soforlere_bildir(context, durak_id, durak)
        # Durağı sıfırla
        durak["bekleyenler"] = []


# Şoförlere bildirim gönder
async def soforlere_bildir(context: ContextTypes.DEFAULT_TYPE, durak_id: str, durak: dict):
    mesaj = (
        f"🚨 *ACİL DURAK BİLDİRİMİ* 🚨\n\n"
        f"📍 Durak: {durak['ad']} ({durak_id})\n"
        f"👥 Bekleyen: {len(durak['bekleyenler'])} kişi\n"
        f"🚌 Lütfen hemen hareket edin!"
    )
    
    for sofor_chat_id in SOFORLER:
        try:
            await context.bot.send_message(
                chat_id=sofor_chat_id,
                text=mesaj,
                parse_mode='Markdown'
            )
        except Exception as e:
            logging.error(f"Şoföre bildirim gönderilemedi: {e}")


# Durum görüntüleme
async def durum_goruntule(update: Update, context: ContextTypes.DEFAULT_TYPE):
    mesaj = "📊 *Tüm Durakların Durumu*\n\n"
    
    for durak_id, bilgi in DURAKLAR.items():
        bekleyen = len(bilgi["bekleyenler"])
        yuzde = int((bekleyen / bilgi["esik"]) * 100)
        bar = "🟩" * (yuzde // 20) + "⬜" * (5 - (yuzde // 20))
        
        mesaj += (
            f"*{durak_id} - {bilgi['ad']}*\n"
            f"{bar} {bekleyen}/{bilgi['esik']}\n\n"
        )
    
    await update.message.reply_text(mesaj, parse_mode='Markdown')


# İptal etme
async def iptal_et(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    iptal_edildi = False
    
    for durak_id, bilgi in DURAKLAR.items():
        if user_id in bilgi["bekleyenler"]:
            bilgi["bekleyenler"].remove(user_id)
            iptal_edildi = True
            await update.message.reply_text(
                f"✅ {bilgi['ad']} durağından kaydınız silindi."
            )
            break
    
    if not iptal_edildi:
        await update.message.reply_text("⚠️ Aktif bir kayıt bulunamadı.")


# Şoför kaydı
async def sofor_kayit(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    
    if chat_id not in SOFORLER:
        SOFORLER.append(chat_id)
        await update.message.reply_text(
            "✅ Şoför olarak kaydoldunuz!\n"
            "Artık durak bildirimlerini alacaksınız."
        )
    else:
        await update.message.reply_text("⚠️ Zaten şoför olarak kayıtlısınız!")


# QR kod oluşturma (opsiyonel - duraklar için)
async def qr_olustur(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if len(context.args) == 0:
        await update.message.reply_text("Kullanım: /qr D1")
        return
    
    durak_id = context.args[0]
    if durak_id not in DURAKLAR:
        await update.message.reply_text("❌ Geçersiz durak ID!")
        return
    
    # QR kod oluştur
    qr = qrcode.QRCode(version=1, box_size=10, border=5)
    qr.add_data(f"DURAK:{durak_id}")
    qr.make(fit=True)
    
    img = qr.make_image(fill_color="black", back_color="white")
    bio = BytesIO()
    img.save(bio, 'PNG')
    bio.seek(0)
    
    await update.message.reply_photo(
        photo=bio,
        caption=f"QR Kod: {DURAKLAR[durak_id]['ad']}"
    )


# Mesaj işleyici
async def mesaj_isle(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    
    if text == "📍 Durak Seç":
        await durak_sec(update, context)
    elif text == "📊 Durum Görüntüle":
        await durum_goruntule(update, context)
    elif text == "❌ İptal Et":
        await iptal_et(update, context)
    elif text == "🔙 Ana Menü":
        await start(update, context)
    elif any(text.startswith(d) for d in DURAKLAR.keys()):
        await duraga_kayit(update, context)


def main():
    # Bot uygulamasını oluştur
    application = Application.builder().token(TOKEN).build()
    
    # Komut işleyicileri
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("sofor_kayit", sofor_kayit))
    application.add_handler(CommandHandler("qr", qr_olustur))
    
    # Mesaj işleyici
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, mesaj_isle))
    
    # Botu başlat
    print("🚌 Bot çalışıyor...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == '__main__':
    main()
