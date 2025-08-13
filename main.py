
#!/usr/bin/env python3
# main.py - نقطه ورود اصلی برای اجرای خودکار ربات

import os
import sys
import time
import threading
from keep_alive import keep_alive
from bot import main as bot_main

def main():
    print("🚀 شروع سیستم ربات مشاوره دارویی دکتر زجاجی...")
    
    # فعال کردن keep_alive سرور
    print("🌐 شروع سرور keep_alive...")
    keep_alive()
    
    # کمی صبر تا سرور آماده شود
    time.sleep(2)
    print("✅ سرور keep_alive آماده است")
    
    # شروع ربات تلگرام
    print("🤖 شروع ربات تلگرام...")
    try:
        bot_main()
    except KeyboardInterrupt:
        print("\n🛑 ربات متوقف شد توسط کاربر")
        sys.exit(0)
    except Exception as e:
        print(f"❌ خطا در اجرای ربات: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
