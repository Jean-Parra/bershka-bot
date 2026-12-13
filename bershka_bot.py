"""
Bot que vigila la talla S de la CAZADORA RACING (Bershka ES, ref. 2531/335/800)
y avisa por Telegram cuando se puede comprar.

Uso:
    python bershka_bot.py            -> vigila en bucle (cada INTERVALO_MIN minutos)
    python bershka_bot.py --once     -> una sola comprobación (para Programador de tareas / cron)
    python bershka_bot.py --chat-id  -> muestra tu chat_id de Telegram
    python bershka_bot.py --test     -> envía un mensaje de prueba a Telegram
"""

import json
import os
import random
import sys
import time
from datetime import datetime
from pathlib import Path

# ===================== CONFIGURACIÓN =====================
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "")  # en GitHub va en Secrets
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

PRODUCT_ID = 226927364          # sale de la URL: c0p226927364
COLOR_ID = "800"                # Negro
TALLA = "S"                     # talla a vigilar
INTERVALO_MIN = 5               # minutos entre comprobaciones

STORE_ID = 44009500             # Bershka España
CATALOG_ID = 40259530
PRODUCT_URL = f"https://www.bershka.com/es/cazadora-racing-c0p{PRODUCT_ID}.html?colorId={COLOR_ID}"
# =========================================================

BASE = f"https://www.bershka.com/itxrest/2/catalog/store/{STORE_ID}/{CATALOG_ID}"
STATE_FILE = Path(__file__).with_name("bershka_estado.json")
DISPONIBLE = {"in_stock", "low_on_stock", "back_soon_in_stock"}

HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "es-ES,es;q=0.9",
    "Referer": PRODUCT_URL,
}

# curl_cffi imita a Chrome y evita bloqueos anti-bot; si no está, usa requests.
try:
    from curl_cffi import requests as http
    KW = {"impersonate": "chrome"}
except ImportError:
    import requests as http
    KW = {}


def log(msg):
    print(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}", flush=True)


def get_json(url):
    r = http.get(url, headers=HEADERS, timeout=30, **KW)
    r.raise_for_status()
    return r.json()


def telegram(texto):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    r = http.post(url, data={"chat_id": TELEGRAM_CHAT_ID, "text": texto,
                             "disable_web_page_preview": "false"}, timeout=30, **KW)
    if r.status_code != 200:
        log(f"Error Telegram {r.status_code}: {r.text[:200]}")
    return r.status_code == 200


def info_talla():
    """Devuelve (sku, visibilidad_web, disponibilidad_stock) de la talla vigilada."""
    det = get_json(f"{BASE}/category/0/product/{PRODUCT_ID}/detail?languageId=-5&appId=1")
    colores = det["bundleProductSummaries"][0]["detail"]["colors"]
    color = next(c for c in colores if str(c["id"]) == COLOR_ID)
    talla = next(z for z in color["sizes"] if z["name"].upper() == TALLA.upper())
    sku = talla["sku"]

    stock = get_json(f"{BASE}/product/{PRODUCT_ID}/stock?languageId=-5&appId=1")
    disp = "desconocido"
    for p in stock.get("stocks", []):
        for s in p.get("stocks", []):
            if s["id"] == sku:
                disp = s["availability"]
    return sku, talla.get("visibilityValue", "?"), disp


def cargar_estado():
    try:
        return json.loads(STATE_FILE.read_text())
    except Exception:
        return {"avisado": False}


def guardar_estado(e):
    STATE_FILE.write_text(json.dumps(e))


def comprobar():
    estado = cargar_estado()
    sku, visib, disp = info_talla()
    log(f"Talla {TALLA} (sku {sku}): web={visib} stock={disp}")

    hay = disp in DISPONIBLE or (visib == "SHOW" and disp != "out_of_stock")
    if hay and not estado.get("avisado"):
        ok = telegram(f"🔥 ¡Talla {TALLA} DISPONIBLE!\n"
                      f"Cazadora Racing Bershka (49,99 €)\n"
                      f"Estado: {disp}\n{PRODUCT_URL}")
        if ok:
            log("Aviso enviado por Telegram ✅")
            estado["avisado"] = True
    elif not hay and estado.get("avisado"):
        estado["avisado"] = False  # se agotó otra vez: volverá a avisar si repone
    guardar_estado(estado)


def mostrar_chat_id():
    data = get_json(f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/getUpdates")
    chats = {u["message"]["chat"]["id"]: u["message"]["chat"].get("first_name", "")
             for u in data.get("result", []) if "message" in u}
    if not chats:
        print("No hay mensajes. Escríbele algo a tu bot en Telegram y vuelve a ejecutar esto.")
    for cid, nombre in chats.items():
        print(f"chat_id: {cid}   ({nombre})")


def main():
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        sys.exit("Faltan TELEGRAM_TOKEN / TELEGRAM_CHAT_ID (variables de entorno o Secrets de GitHub).")
    if "--chat-id" in sys.argv:
        return mostrar_chat_id()
    if "--test" in sys.argv:
        return print("OK" if telegram("✅ Bot de Bershka funcionando.") else "Falló")
    if "--once" in sys.argv:
        return comprobar()

    log(f"Vigilando talla {TALLA} cada {INTERVALO_MIN} min. Ctrl+C para parar.")
    while True:
        try:
            comprobar()
        except Exception as e:
            log(f"Error al comprobar: {e}")
        time.sleep(INTERVALO_MIN * 60 + random.randint(0, 45))


if __name__ == "__main__":
    main()
