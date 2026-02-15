#!/usr/bin/env python3
"""
TradingView API ile "TREND IS MY FRIEND" Tarama Botu
TradingView'ın Scanner API'sini kullanarak doğrudan veri çeker

Bu versiyon Selenium gerektirmez, daha hızlı çalışır.
"""

import requests
import time
from datetime import datetime
import json

# ============================================
# AYARLAR
# ============================================
TELEGRAM_BOT_TOKEN = "8572893808:AAHeJzplWdtaJz93aneT0LyRS6ytYgaqMIk"
TELEGRAM_CHAT_ID = "1351379421"
CHECK_INTERVAL = 180  # 3 dakika
# ============================================

# TradingView Scanner API
SCANNER_API_URL = "https://scanner.tradingview.com/turkey/scan"

# Tarama filtreleri - TREND IS MY FRIEND kriterleri
FILTERS = [
    # 1. RSI(14) > 50
    {"left": "RSI", "operation": "greater", "right": 50},
    
    # 2. ADX(14) > 14
    {"left": "ADX", "operation": "greater", "right": 14},
    
    # 3. Parabolik SAR altında (fiyattan küçük)
    {"left": "P.SAR", "operation": "less", "right": "close"},
    
    # 4. Stokastik RSI
    {"left": "Stoch.RSI.K", "operation": "greater", "right": "Stoch.RSI.D"},
    
    # 5. Teknik derecelendirme: Güçlü Al veya Al
    {"left": "Recommend.All", "operation": "greater", "right": 0.1},
    
    # 6. Hareketli Ortalamalar: Güçlü Al veya Al  
    {"left": "Recommend.MA", "operation": "greater", "right": 0.1},
    
    # 7. Osilatörler: Al veya Güçlü Al
    {"left": "Recommend.Other", "operation": "greater", "right": -0.1},
]

# Döndürülecek kolonlar
COLUMNS = [
    "name", "close", "change", "change_abs", "volume", 
    "Recommend.All", "Recommend.MA", "Recommend.Other",
    "RSI", "ADX", "P.SAR", "Stoch.RSI.K", "Aroon.Up",
    "EMA10", "SMA50", "market_cap_basic"
]

notified_symbols = set()
last_result_count = 0


def send_telegram(message):
    """Telegram mesajı gönder"""
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": message,
        "parse_mode": "HTML",
        "disable_web_page_preview": True
    }
    
    try:
        r = requests.post(url, json=payload, timeout=10)
        return r.json().get("ok", False)
    except:
        return False


def get_screener_results():
    """TradingView Scanner API'den sonuçları çek"""
    
    payload = {
        "filter": FILTERS,
        "options": {"lang": "tr"},
        "symbols": {
            "query": {"types": []},
            "tickers": []
        },
        "columns": COLUMNS,
        "sort": {
            "sortBy": "change",
            "sortOrder": "desc"
        },
        "range": [0, 150]  # İlk 150 sonuç
    }
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Content-Type": "application/json",
        "Origin": "https://www.tradingview.com",
        "Referer": "https://www.tradingview.com/"
    }
    
    try:
        response = requests.post(
            SCANNER_API_URL,
            json=payload,
            headers=headers,
            timeout=15
        )
        
        if response.status_code == 200:
            return response.json()
        else:
            print(f"⚠️ API Hatası: {response.status_code}")
            print(f"Response: {response.text[:200]}")
            return None
            
    except Exception as e:
        print(f"❌ API isteği başarısız: {e}")
        return None


def format_indicator_value(value):
    """İndikatör değerini formatla"""
    if isinstance(value, (int, float)):
        return f"{value:.2f}"
    return str(value)


def get_recommendation_text(value):
    """Öneri değerini metne çevir"""
    if value > 0.5:
        return "🟢 Güçlü Al"
    elif value > 0.1:
        return "🟢 Al"
    elif value > -0.1:
        return "⚪ Nötr"
    elif value > -0.5:
        return "🔴 Sat"
    else:
        return "🔴 Güçlü Sat"


def format_stock_alert(stock_data, is_new=True):
    """Hisse verilerini mesaj formatına çevir"""
    
    symbol = stock_data["s"]
    data = stock_data["d"]
    
    # Verileri parse et
    name = data[0] if len(data) > 0 else "N/A"
    price = data[1] if len(data) > 1 else 0
    change_pct = data[2] if len(data) > 2 else 0
    change_abs = data[3] if len(data) > 3 else 0
    volume = data[4] if len(data) > 4 else 0
    
    recommend_all = data[5] if len(data) > 5 else 0
    recommend_ma = data[6] if len(data) > 6 else 0
    recommend_osc = data[7] if len(data) > 7 else 0
    
    rsi = data[8] if len(data) > 8 else 0
    adx = data[9] if len(data) > 9 else 0
    psar = data[10] if len(data) > 10 else 0
    stoch_k = data[11] if len(data) > 11 else 0
    aroon_up = data[12] if len(data) > 12 else 0
    
    emoji = "🟢" if change_pct > 0 else "🔴" if change_pct < 0 else "⚪"
    alert_type = "🆕 YENİ HİSSE!" if is_new else "📊 HİSSE BİLGİSİ"
    
    message = f"""
{emoji} <b>{alert_type}</b>

📊 <b>{symbol}</b> - {name}
💰 Fiyat: {price:.2f} TL
📈 Değişim: {change_pct:+.2f}% ({change_abs:+.2f} TL)
📊 Hacim: {volume:,.0f}

<b>📊 İndikatörler:</b>
• RSI(14): {rsi:.1f}
• ADX(14): {adx:.1f}
• Parabolik SAR: {psar:.2f}
• Stokastik RSI K: {stoch_k:.1f}
• Aroon Up: {aroon_up:.0f}

<b>✅ Öneriler:</b>
• Teknik: {get_recommendation_text(recommend_all)}
• Hareketli Ort: {get_recommendation_text(recommend_ma)}
• Osilatörler: {get_recommendation_text(recommend_osc)}

🕐 {datetime.now().strftime("%d.%m.%Y %H:%M:%S")}
"""
    return message.strip()


def main():
    """Ana döngü"""
    global notified_symbols, last_result_count
    
    print("=" * 70)
    print("🤖 TradingView API 'TREND IS MY FRIEND' Bot")
    print("=" * 70)
    print(f"📱 Telegram: {TELEGRAM_CHAT_ID}")
    print(f"⏰ Kontrol: Her {CHECK_INTERVAL} saniye ({CHECK_INTERVAL/60:.1f} dk)")
    print("=" * 70)
    
    print("\n📋 Aktif Filtreler:")
    for f in FILTERS:
        print(f"  ✓ {f['left']} {f['operation']} {f['right']}")
    
    print("\n🚀 Bot başlatılıyor...\n")
    
    send_telegram(
        "🤖 <b>TREND IS MY FRIEND API Bot</b>\n\n"
        "✅ TradingView Scanner API aktif\n"
        f"⏰ Kontrol aralığı: {CHECK_INTERVAL/60:.0f} dakika\n\n"
        "<b>📊 Filtreler:</b>\n"
        "• RSI > 50 • ADX > 14\n"
        "• Parabolik SAR • Stokastik RSI\n"
        "• Teknik: Al • MA: Al • Osc: Al"
    )
    
    check_count = 0
    
    try:
        while True:
            check_count += 1
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            
            print(f"\n{'='*70}")
            print(f"🔄 Kontrol #{check_count} - {timestamp}")
            print(f"{'='*70}")
            
            result = get_screener_results()
            
            if result and "data" in result:
                stocks = result["data"]
                print(f"✅ {len(stocks)} hisse bulundu")
                
                current_symbols = {stock["s"] for stock in stocks}
                
                # İlk çalıştırma
                if not notified_symbols:
                    notified_symbols = current_symbols
                    last_result_count = len(stocks)
                    
                    # İlk 5 hisseyi göster
                    preview = []
                    for stock in stocks[:5]:
                        symbol = stock["s"]
                        price = stock["d"][1]
                        change = stock["d"][2]
                        preview.append(f"{symbol}: {price:.2f} TL ({change:+.2f}%)")
                        print(f"  📊 {symbol}: {price:.2f} TL ({change:+.2f}%)")
                    
                    send_telegram(
                        f"📊 <b>İlk Tarama Tamamlandı</b>\n\n"
                        f"✅ {len(stocks)} hisse kriterlere uyuyor\n\n"
                        f"<b>Örnek Hisseler:</b>\n" +
                        "\n".join([f"• {p}" for p in preview])
                    )
                
                else:
                    # Yeni hisseler
                    new_symbols = current_symbols - notified_symbols
                    
                    if new_symbols:
                        print(f"\n🆕 {len(new_symbols)} yeni hisse!")
                        
                        for stock in stocks:
                            if stock["s"] in new_symbols:
                                symbol = stock["s"]
                                price = stock["d"][1]
                                change = stock["d"][2]
                                
                                print(f"   📊 {symbol}: {price:.2f} TL ({change:+.2f}%)")
                                
                                message = format_stock_alert(stock, is_new=True)
                                if send_telegram(message):
                                    print(f"   ✅ Bildirim gönderildi")
                                    notified_symbols.add(symbol)
                                    time.sleep(2)
                    else:
                        print(f"ℹ️  Yeni hisse yok (Toplam: {len(stocks)})")
                    
                    # Sayı değişimi
                    if len(stocks) != last_result_count:
                        diff = len(stocks) - last_result_count
                        emoji = "📈" if diff > 0 else "📉"
                        send_telegram(
                            f"{emoji} <b>Güncelleme</b>\n\n"
                            f"Önceki: {last_result_count}\n"
                            f"Şimdi: {len(stocks)}\n"
                            f"Fark: {diff:+d}"
                        )
                        last_result_count = len(stocks)
                
                # Periyodik durum
                if check_count % 20 == 0:
                    send_telegram(
                        f"✅ <b>Bot Aktif</b>\n\n"
                        f"🔄 {check_count} kontrol\n"
                        f"📊 {len(notified_symbols)} hisse takipte\n"
                        f"⏰ {timestamp}"
                    )
            
            else:
                print("⚠️ API'den veri alınamadı")
            
            print(f"\n⏳ {CHECK_INTERVAL} saniye bekleniyor...")
            time.sleep(CHECK_INTERVAL)
            
    except KeyboardInterrupt:
        print("\n\n🛑 Bot durduruldu")
        send_telegram(
            f"🛑 <b>Bot Durduruldu</b>\n\n"
            f"📊 {check_count} kontrol yapıldı\n"
            f"📝 {len(notified_symbols)} hisse takip edildi"
        )
    
    except Exception as e:
        print(f"\n❌ Hata: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
