from flask import Flask, jsonify
from threading import Thread
import jdatetime

app = Flask('')

# آمار برای نمایش وضعیت
bot_stats = {
    'start_time': jdatetime.datetime.now().strftime("%Y/%m/%d %H:%M:%S"),
    'status': 'active',
    'last_ping': jdatetime.datetime.now().strftime("%Y/%m/%d %H:%M:%S")
}

@app.route('/')
def home():
    bot_stats['last_ping'] = jdatetime.datetime.now().strftime("%Y/%m/%d %H:%M:%S")
    return f"""
    <h2>🤖 ربات مشاوره دارویی دکتر زجاجی</h2>
    <p>✅ ربات فعال است</p>
    <p>🕐 زمان شروع: {bot_stats['start_time']}</p>
    <p>📡 آخرین ping: {bot_stats['last_ping']}</p>
    <p>🏥 وضعیت: {bot_stats['status']}</p>
    <hr>
    <p>💊 داروخانه آنلاین زجاج کلاب</p>
    <p>🌐 www.zojaj.club</p>
    """, 200

@app.route('/health')
def health():
    bot_stats['last_ping'] = jdatetime.datetime.now().strftime("%Y/%m/%d %H:%M:%S")
    return jsonify({
        'status': 'healthy',
        'timestamp': bot_stats['last_ping'],
        'uptime': bot_stats['start_time']
    }), 200

@app.route('/status')
def status():
    return jsonify(bot_stats), 200

def run():
    app.run(host='0.0.0.0', port=8080, debug=False)

def keep_alive():
    t = Thread(target=run)
    t.daemon = True
    t.start()