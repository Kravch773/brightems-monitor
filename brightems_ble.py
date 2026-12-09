# -*- coding: utf-8 -*-
"""
brightems_ble.py — прямой локальный канал Bluetooth Low Energy (BLE) для станций
Sydpower / BrightEMS / Fossibot (F3600 Pro и др.) без интернета и облака.

Вскрытые из libapp.so GATT UUID:
  • Service UUID:        0000a002-0000-1000-8000-00805f9b34fb
  • Write Char UUID:     0000c304-0000-1000-8000-00805f9b34fb
  • Notify Char UUID:    0000c305-0000-1000-8000-00805f9b34fb

Особенности протокола:
  • Поверх C304/C305 передаются те же Modbus-кадры (slave 0x11, func 0x04, 80 регистров).
  • В прошивке Sydpower (функция 0x38e3c0 в libapp.so) CRC-16 передаётся в порядке
    [CRC_HI, CRC_LO] (big-endian), в отличие от классического Modbus [CRC_LO, CRC_HI].
    Клиент поддерживает автоопределение порядка байт CRC при опросе.
  • На чипах ESP32 BLE MAC обычно отличается от Wi-Fi MAC станции на +2 (или +1) в последнем байте
    (например, Wi-Fi AA:BB:CC:DD:EE:F0 -> BLE AA:BB:CC:DD:EE:F2) и рекламирует сервис 0000A002.
"""
import asyncio
import time

try:
    from bleak import BleakClient, BleakScanner
    BLE_AVAILABLE = True
except Exception:
    BleakClient = None
    BleakScanner = None
    BLE_AVAILABLE = False

import brightems_core as core
import brightems_i18n as i18n

BLE_SERVICE_UUID = "0000a002-0000-1000-8000-00805f9b34fb"
BLE_WRITE_UUID = "0000c304-0000-1000-8000-00805f9b34fb"
BLE_NOTIFY_UUID = "0000c305-0000-1000-8000-00805f9b34fb"

KNOWN_NAME_PREFIXES = ("BRIGHT", "FOSSIBOT", "F3600", "F2400", "POWER-", "SYD", "BP2000", "AFERIY")


def _clean_mac(mac_str):
    return (mac_str or "").replace(":", "").replace("-", "").strip().upper()


def mac_matches_wifi(ble_mac, wifi_mac):
    """
    Проверяет, принадлежит ли BLE MAC тому же ESP32-модулю, что и Wi-Fi MAC станции.
    На ESP32 базовый MAC = Wi-Fi STA, а Bluetooth MAC = base + 2 (иногда +1).
    """
    b = _clean_mac(ble_mac)
    w = _clean_mac(wifi_mac)
    if len(b) != 12 or len(w) != 12:
        return False
    if b == w:
        return True
    if b[:10] == w[:10]:
        try:
            diff = abs(int(b[10:], 16) - int(w[10:], 16))
            return diff <= 4
        except ValueError:
            return False
    return False


class BleFrameAssembler:
    """Склейка фрагментированных BLE-уведомлений (MTU 20..247) в полный Modbus-кадр."""
    def __init__(self):
        self._buf = bytearray()
        self._last_ts = 0.0

    def feed(self, chunk: bytes):
        now = time.time()
        # Если с прошлого куска прошло > 1.5 сек — сбрасываем незавершённый хвост
        if self._buf and (now - self._last_ts > 1.5):
            self._buf.clear()
        self._last_ts = now
        self._buf.extend(chunk)

        frames = []
        while len(self._buf) >= 8:
            # Ищем стартовый заголовок [0x11, 0x04] или [0x11, 0x03]
            start_idx = -1
            for i in range(len(self._buf) - 1):
                if self._buf[i] == 0x11 and self._buf[i + 1] in (0x03, 0x04):
                    start_idx = i
                    break
            if start_idx == -1:
                # Оставляем последний байт на случай, если это 0x11 на границе пакета
                if self._buf[-1] == 0x11:
                    del self._buf[:-1]
                else:
                    self._buf.clear()
                break
            if start_idx > 0:
                del self._buf[:start_idx]
            if len(self._buf) < 6:
                break

            count = (self._buf[4] << 8) | self._buf[5]
            if count <= 0 or count > 125:
                # Ложное срабатывание на 0x11 0x04 внутри данных — сдвигаемся на 1 байт
                del self._buf[:1]
                continue

            total_len = 6 + count * 2 + 2
            if len(self._buf) < total_len:
                # Ждём следующие BLE-нотификации
                break

            pkt = bytes(self._buf[:total_len])
            # Проверяем CRC-16 (принимаем как big-endian Sydpower, так и стандартный little-endian)
            calc = core.crc16(pkt[:-2])
            crc_be = ((calc >> 8) & 0xFF, calc & 0xFF)
            crc_le = (calc & 0xFF, (calc >> 8) & 0xFF)
            tail = (pkt[-2], pkt[-1])
            if tail in (crc_be, crc_le):
                del self._buf[:total_len]
                frames.append(pkt)
            else:
                del self._buf[:1]
        return frames


async def async_scan_stations(target_wifi_mac="", pinned_ble_mac="", timeout=4.5):
    """
    Сканирует BLE-эфир и возвращает отсортированный список найденных кандидатов:
    [{"address": "AA:BB:CC:DD:EE:F2", "name": "...", "rssi": -62, "score": 100, "reason": "Сервис A002 + MAC"}]
    """
    if not BLE_AVAILABLE:
        raise RuntimeError("Библиотека bleak не установлена")

    discovered = await BleakScanner.discover(timeout=timeout, return_adv=True)
    w_mac = _clean_mac(target_wifi_mac)
    p_mac = _clean_mac(pinned_ble_mac)
    w_bytes = bytes.fromhex(w_mac) if len(w_mac) == 12 else b""

    results = []
    for _key, (dev, adv) in discovered.items():
        addr = dev.address or ""
        c_addr = _clean_mac(addr)
        name = (adv.local_name or dev.name or "").strip()
        rssi = getattr(adv, "rssi", None)
        if rssi is None:
            rssi = -99
        uuids = [u.lower() for u in (adv.service_uuids or [])]
        mfg_blobs = b"".join((adv.manufacturer_data or {}).values())

        score = 0
        reasons = []

        if p_mac and c_addr == p_mac:
            score += 200
            reasons.append("Выбранный BLE MAC")

        if any("0000a002-" in u or u == "a002" for u in uuids):
            score += 100
            reasons.append("Сервис BrightEMS (A002)")

        if w_mac and mac_matches_wifi(c_addr, w_mac):
            score += 90
            reasons.append("Совпадает с MAC станции")
        elif w_bytes and (w_bytes in mfg_blobs or w_bytes[::-1] in mfg_blobs):
            score += 85
            reasons.append("MAC в рекламе")

        up_name = name.upper()
        if any(up_name.startswith(pref) or pref in up_name for pref in KNOWN_NAME_PREFIXES):
            score += 60
            reasons.append(f"Имя {name}")

        if score > 0:
            results.append({
                "address": addr,
                "name": name or "BrightEMS BLE",
                "rssi": rssi,
                "score": score,
                "reason": " + ".join(reasons),
            })

    results.sort(key=lambda d: (d["score"], d["rssi"]), reverse=True)
    return results


def scan_stations_sync(target_wifi_mac="", pinned_ble_mac="", timeout=4.5):
    """Синхронная обёртка для вызова из окна Настроек."""
    return asyncio.run(async_scan_stations(target_wifi_mac, pinned_ble_mac, timeout))


class BleStationSession:
    """Управляет одним активным BLE-подключением к станции внутри asyncio-цикла."""
    def __init__(self, on_frame_cb, on_status_cb=None):
        self.on_frame_cb = on_frame_cb
        self.on_status_cb = on_status_cb
        self._client = None
        self._assembler = BleFrameAssembler()
        self._got_response = asyncio.Event()
        self._prefer_be_crc = True
        self.connected_address = None

    def _notify_handler(self, _sender, data: bytearray):
        for pkt in self._assembler.feed(bytes(data)):
            parsed = core.parse_frame(pkt)
            if parsed:
                self._got_response.set()
                metrics = core.decode(*parsed)
                self.on_frame_cb(metrics)

    async def connect(self, target_wifi_mac="", pinned_ble_mac="", scan_timeout=4.5):
        if not BLE_AVAILABLE:
            raise RuntimeError("Bluetooth LE недоступен (bleak не установлен)")

        addr = (pinned_ble_mac or "").strip()
        if not addr:
            if self.on_status_cb:
                self.on_status_cb(i18n.tr("st_ble_scan"), False)
            cands = await async_scan_stations(target_wifi_mac, "", timeout=scan_timeout)
            if not cands:
                raise RuntimeError("BLE: station not found nearby")
            best = cands[0]
            addr = best["address"]
            core.log(f"BLE found station: {best['name']} [{addr}] RSSI={best['rssi']}dBm ({best['reason']})")

        if self.on_status_cb:
            self.on_status_cb(i18n.tr("st_ble_conn", addr=addr), False)

        client = BleakClient(addr, timeout=12.0)
        await client.connect()
        if not client.is_connected:
            raise RuntimeError(f"BLE connect failed: {addr}")

        await client.start_notify(BLE_NOTIFY_UUID, self._notify_handler)
        self._client = client
        self.connected_address = addr
        core.log(f"BLE connected to {addr} (notify C305 active)")
        if self.on_status_cb:
            self.on_status_cb(i18n.tr("st_online_ble"), True)

    @property
    def is_connected(self):
        return bool(self._client and self._client.is_connected)

    async def poll_once(self):
        if not self.is_connected:
            raise RuntimeError("BLE не подключён")

        self._got_response.clear()
        req = core.read_request(0, 80, be_crc=self._prefer_be_crc)
        try:
            await self._client.write_gatt_char(BLE_WRITE_UUID, req, response=False)
        except Exception:
            await self._client.write_gatt_char(BLE_WRITE_UUID, req, response=True)

        try:
            await asyncio.wait_for(self._got_response.wait(), timeout=1.8)
            return True
        except asyncio.TimeoutError:
            # Авто-проба альтернативного порядка байт CRC16
            alt_be = not self._prefer_be_crc
            req_alt = core.read_request(0, 80, be_crc=alt_be)
            try:
                await self._client.write_gatt_char(BLE_WRITE_UUID, req_alt, response=False)
            except Exception:
                await self._client.write_gatt_char(BLE_WRITE_UUID, req_alt, response=True)
            try:
                await asyncio.wait_for(self._got_response.wait(), timeout=1.8)
                self._prefer_be_crc = alt_be
                core.log(f"BLE CRC режим переключён на {'BE' if alt_be else 'LE'}")
                return True
            except asyncio.TimeoutError:
                return False

    async def close(self):
        if self._client:
            try:
                if self._client.is_connected:
                    try:
                        await self._client.stop_notify(BLE_NOTIFY_UUID)
                    except Exception:
                        pass
                    await self._client.disconnect()
            except Exception:
                pass
            self._client = None
