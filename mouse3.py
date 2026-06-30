import hid
import time
import sys

# Глобальные переменные для хранения выбранных ID
SELECTED_VID = None
SELECTED_PID = None

# --- ТВОИ ОРИГИНАЛЬНЫЕ ФУНКЦИИ (НЕ ТРОГАЛ) ---

def send_payload(packet_config):
    """Универсальная отправка пакета с инициализацией (17 байт)"""
    # Теперь ищет интерфейс по выбранным глобальным ID
    target_path = None
    for dev_info in hid.enumerate(SELECTED_VID, SELECTED_PID):
        if dev_info.get('usage_page') == 65282 and dev_info.get('usage') == 2:
            target_path = dev_info['path']
            break

    if not target_path:
        print("[-] Критический сбой: Целевой HID-интерфейс не найден!")
        return False

    device = hid.device()
    try:
        device.open_path(target_path)
        packet_init = [0x08, 0x03, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
                       0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x4A]
        device.send_feature_report(packet_init)
        time.sleep(0.05)
        device.send_feature_report(packet_config)
        time.sleep(0.05)
        device.send_feature_report(packet_init)
        return True
    except Exception as e:
        print(f"[-] Ошибка HID: {e}")
        return False
    finally:
        device.close()

def set_polling_rate(hz_value):
    HZ_MAP = {125: [0x08, 0x4D], 250: [0x04, 0x51], 500: [0x02, 0x53], 1000: [0x01, 0x54]}
    if hz_value not in HZ_MAP:
        print("[-] Ошибка: Поддерживаются только частоты 125, 250, 500 или 1000 Hz")
        return False
    val_byte, balance_byte = HZ_MAP[hz_value]
    packet_config = [0x08, 0x07, 0x00, 0x00, 0x00, 0x02, val_byte, balance_byte, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00]
    total_sum = sum(packet_config[:16])
    final_crc = (0x55 - total_sum) & 0xFF
    packet_config.append(final_crc)
    if send_payload(packet_config):
        print(f"[+] Успешно! Частота опроса изменена на {hz_value} Hz.")

def set_active_profiles_count(count):
    if count not in [1, 2, 3, 4]:
        print("[-] Ошибка: Количество профилей должно быть от 1 до 4")
        return False
    balance_byte = 0x55 - count
    packet_config = [0x08, 0x07, 0x00, 0x00, 0x02, 0x02, count, balance_byte, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0xED]
    if send_payload(packet_config):
        print(f"[+] Успешно! Теперь активны только первые {count} профиля(ей).")

def set_mouse_profile_dpi(profile_num, target_dpi):
    if profile_num not in [1, 2, 3, 4]: return False
    if target_dpi < 50 or target_dpi > 26000: return False
    mouse_value = target_dpi // 50
    internal_crc = (0x55 - (mouse_value + mouse_value)) & 0xFF
    profile_marker = 0x0C + ((profile_num - 1) * 4)
    packet_config = [0x08, 0x07, 0x00, 0x00, profile_marker, 0x04, mouse_value, mouse_value, 0x00, internal_crc, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00]
    total_sum = sum(packet_config[:16])
    final_crc = (0x55 - total_sum) & 0xFF
    packet_config.append(final_crc)
    if send_payload(packet_config):
        print(f"[+] DPI для профиля {profile_num} успешно изменен!")

# --- ИНТЕРАКТИВНЫЙ ВЫБОР ---

def select_vgn_device():
    global SELECTED_VID, SELECTED_PID
    found_devices = []
    seen = set()
    print("[*] Поиск устройств VGN...")
    for d in hid.enumerate():
        if d.get('product_string') and 'vgn' in d['product_string'].lower():
            if (d['vendor_id'], d['product_id']) not in seen:
                seen.add((d['vendor_id'], d['product_id']))
                found_devices.append(d)

    if not found_devices:
        print("[-] Устройства не найдены.")
        return False

    for i, d in enumerate(found_devices):
        print(f"{i+1}: {d['product_string']} (VID: {hex(d['vendor_id'])}, PID: {hex(d['product_id'])})")

    choice = int(input("\nВыберите номер: ")) - 1
    SELECTED_VID = found_devices[choice]['vendor_id']
    SELECTED_PID = found_devices[choice]['product_id']
    return True

if __name__ == "__main__":
    if select_vgn_device():
        while True:
            print("\n--- МЕНЮ (VID: {0}, PID: {1}) ---".format(hex(SELECTED_VID), hex(SELECTED_PID)))
            print("1. DPI | 2. Кол-во профилей | 3. Частота | 4. Выход")
            cmd = input("Выбор: ")
            if cmd == '1': set_mouse_profile_dpi(int(input("Профиль: ")), int(input("DPI: ")))
            elif cmd == '2': set_active_profiles_count(int(input("Кол-во: ")))
            elif cmd == '3': set_polling_rate(int(input("Hz: ")))
            elif cmd == '4': break
