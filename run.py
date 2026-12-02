import os
import threading
import uvicorn
import foto
from app.main import app
from app import backup
from app.photos import import_photos, default_art
from app.admin import lan_ip

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    default_art()
    n = import_photos()
    if n:
        print(f"  Аз папкаи photos {n} акс гузошта шуд")
    backup.start_daily()
    # аксҳо дар паси парда боргирӣ мешаванд, сервер интизор намешавад
    if os.environ.get("DASTARKHON_NO_DOWNLOAD") != "1":
        threading.Thread(target=foto.main, daemon=True).start()
    print(f"\n  Дастархон кор мекунад:  http://{lan_ip()}:{port}\n  Паролҳои аввала: data/passwords.txt\n")
    uvicorn.run(app, host="0.0.0.0", port=port, interface="wsgi", log_level="warning")
