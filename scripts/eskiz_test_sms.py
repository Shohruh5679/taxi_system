import argparse
import re
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = ROOT / ".env.staging"
ENV_KEYS = {
    "KHIVA_ESKIZ_EMAIL": "email",
    "KHIVA_ESKIZ_PASSWORD": "password",
    "KHIVA_ESKIZ_SENDER": "sender",
}
TEST_MESSAGE = "Bu Eskiz dan test"

sys.path.insert(0, str(ROOT / "backend"))
from accounts.eskiz import SmsDeliveryError, send_eskiz_message


def read_eskiz_options():
    options = {}
    for line in ENV_FILE.read_text(encoding="utf-8-sig").splitlines():
        key, _, value = line.partition("=")
        key = key.strip()
        if key not in ENV_KEYS:
            continue
        value = value.strip()
        if value.startswith("'"):
            match = re.fullmatch(r"'((?:\\'|[^'])*)'(?:\s+#.*)?", value)
            if match is None:
                raise ValueError(f".env.staging faylidagi {key} qatorini tekshiring.")
            value = match[1].replace(r"\'", "'")
        else:
            value = re.split(r"\s+#", value, maxsplit=1)[0].rstrip()
            if value.startswith('"') or "$" in value:
                raise ValueError(f".env.staging faylida {key} qiymatini bir tirnoqqa oling.")
        options[ENV_KEYS[key]] = value

    missing = [key for key, name in ENV_KEYS.items() if not options.get(name)]
    if missing:
        raise ValueError(".env.staging faylida " + ", ".join(missing) + " qiymatlarini to'ldiring.")
    return options


def main():
    parser = argparse.ArgumentParser(description="Eskiz orqali bitta test SMS yuborish.")
    parser.add_argument("--check", action="store_true", help="Faqat sozlamalar to'ldirilganini tekshirish.")
    args = parser.parse_args()
    try:
        options = read_eskiz_options()
    except (OSError, UnicodeError):
        print(".env.staging faylini o'qib bo'lmadi.", file=sys.stderr)
        return 1
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 1

    if args.check:
        print("Eskiz sozlamalari to'ldirilgan. API'ga so'rov yuborilmadi.")
        return 0

    try:
        phone = input("O'zingizning telefon raqamingizni +998XXXXXXXXX shaklida kiriting: ").strip()
        if not re.fullmatch(r"\+998[0-9]{9}", phone):
            print("Telefon raqami +998 bilan boshlanib, keyin 9 ta raqam kelishi kerak.", file=sys.stderr)
            return 1
        confirmation = input("Balansdan yechilishi mumkin bo'lgan bitta test SMS uchun HA deb yozing: ")
    except (EOFError, KeyboardInterrupt):
        print("\nTest bekor qilindi.")
        return 1
    if confirmation.strip().upper() != "HA":
        print("Test bekor qilindi.")
        return 1

    try:
        request_id = send_eskiz_message(**options, phone=phone, message=TEST_MESSAGE)
    except SmsDeliveryError as exc:
        print(exc, file=sys.stderr)
        return 1
    print(f"Eskiz SMSni navbatga oldi. So'rov identifikatori {request_id}.")
    print("Yetkazilganini telefon yoki Eskiz kabinetidagi Hisobot orqali tekshiring.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
