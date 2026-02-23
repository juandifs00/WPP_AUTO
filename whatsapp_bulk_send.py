import argparse, time, csv, re
from datetime import datetime
import pywhatkit as kit
import pyautogui
from pathlib import Path

# ---------- utilidades ----------
class SafeDict(dict):
    def __missing__(self, key):
        return ""

def format_message(template, **kwargs):
    defaults = {"date": datetime}
    defaults.update(kwargs)
    return template.format_map(SafeDict(**defaults))

def clean_phone(raw_phone):
    if not raw_phone:
        return ""
    raw = str(raw_phone).strip()
    raw = re.sub(r"[\u00A0\u200B\uFEFF]", "", raw)     # limpiar invisibles
    plus = "+" if "+" in raw else ""
    digits = re.sub(r"\D", "", raw)
    if not digits:
        return ""
    return plus + digits if plus else "+" + digits

# ---------- envío pywhatkit + pyautogui ----------
def send_with_pywhatkit(phone, message, wait_time=6, close_tab=True):
    # envia con pywhatkit (no cerrar pestaña automáticamente)
    kit.sendwhatmsg_instantly(phone_no=phone, message=message, wait_time=wait_time, tab_close=False)
    # esperar un poco para que la caja esté lista
    time.sleep(1.8)
    # presionar Enter
    pyautogui.FAILSAFE = False
    pyautogui.press('enter')
    time.sleep(0.5)
    if close_tab:
        pyautogui.hotkey('ctrl', 'w')

# ---------- main ----------
def main():
    p = argparse.ArgumentParser()
    p.add_argument("--csv", "-c", default="CONTACTOS.csv")
    p.add_argument("--template-file", "-f", default="template.txt")
    p.add_argument("--date", help="Forzar fecha a usar en {date}")
    p.add_argument("--delay", type=int, default=7, help="Segundos entre envíos")
    p.add_argument("--wait", type=int, default=7, help="wait_time para pywhatkit (antes de pegar)")
    p.add_argument("--max", type=int, default=0, help="Máximo contactos (0 = todos)")
    p.add_argument("--dry", action="store_true", help="Solo mostrar preview, no enviar")
    args = p.parse_args()

    csv_path = Path(args.csv)
    tpl_path = Path(args.template_file)
    if not csv_path.exists():
        print("No se encuentra CSV:", csv_path)
        return
    if not tpl_path.exists():
        print("No se encuentra template:", tpl_path)
        return

    template = tpl_path.read_text(encoding="utf-8")

    # leer CSV simple (name,phone)
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    if args.max and args.max > 0:
        rows = rows[:args.max]

    # previsualizar si dry
    print(f"Contactos a procesar: {len(rows)}")
    previews = []
    for r in rows:
        name = r.get("name","").strip()
        phone_raw = r.get("phone","").strip()
        phone = clean_phone(phone_raw)
        date_val = r.get("date","").strip()
        month_val = r.get("month","").strip()
        school_val = r.get("school","").strip()
        message = format_message(template, name=name, date=date_val, month=month_val, school=school_val)
        previews.append((name, phone, message))

    if args.dry:
        print("=== PREVIEW (dry-run) ===")
        for name, phone, message in previews:
            print("---")
            print("to:", phone, "name:", name)
            print("message:")
            print(message)
            print("---\n")
        return

    # confirmación mínima
    print("Iniciando envíos. Mantén tu sesión de WhatsApp Web abierta en el navegador por defecto.")
    for name, phone, message in previews:
        if not phone:
            print(f"[SKIP] {name}: teléfono inválido -> {repr(phone)}")
            continue
        try:
            print(f"[SENDING] {name} -> {phone}", flush=True)
            send_with_pywhatkit(phone, message, wait_time=args.wait, close_tab=True)
            print(f"[SENT] {name}")
        except Exception as e:
            print(f"[ERROR] {name} -> {phone} : {e}")
        time.sleep(args.delay)

if __name__ == "__main__":
    main()