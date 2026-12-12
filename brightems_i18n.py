# -*- coding: utf-8 -*-
"""
brightems_i18n.py — повна локалізація BrightEMS Monitor v2:
  • uk — Українська (за замовчуванням)
  • ru — Русский
  • en — English
"""

DEFAULT_LANG = "uk"
SUPPORTED_LANGS = (
    ("uk", "Українська"),
    ("ru", "Русский"),
    ("en", "English"),
)

_current_lang = DEFAULT_LANG


def set_lang(lang_code):
    global _current_lang
    if lang_code in ("uk", "ru", "en"):
        _current_lang = lang_code
    else:
        _current_lang = DEFAULT_LANG


def get_lang():
    return _current_lang


WEEKDAYS = {
    "uk": ("Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Нд"),
    "ru": ("Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"),
    "en": ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"),
}


STRINGS = {
    # ---------------- Загальні одиниці ----------------
    "unit_w":           {"uk": "Вт",      "ru": "Вт",     "en": "W"},
    "unit_va":          {"uk": "ВА",      "ru": "ВА",     "en": "VA"},
    "unit_v":           {"uk": "В",       "ru": "В",      "en": "V"},
    "unit_hz":          {"uk": "Гц",      "ru": "Гц",     "en": "Hz"},
    "unit_wh":          {"uk": "Вт·год",  "ru": "Вт·ч",   "en": "Wh"},
    "unit_kwh":         {"uk": "кВт·год", "ru": "кВт·ч",  "en": "kWh"},
    "unit_dbm":         {"uk": "дБм",     "ru": "дБм",    "en": "dBm"},
    "unit_pt":          {"uk": "пт",      "ru": "пт",     "en": "pt"},
    "unit_sec":         {"uk": "сек",     "ru": "сек",    "en": "s"},
    "unit_min":         {"uk": "хв",      "ru": "мин",    "en": "min"},
    "unit_pts":         {"uk": "точок",   "ru": "точек",  "en": "pts"},

    # ---------------- Теми та кольори ----------------
    "theme_obsidian":   {"uk": "Темна (Obsidian)",     "ru": "Тёмная (Obsidian)",    "en": "Dark (Obsidian)"},
    "theme_midnight":   {"uk": "Північ (OLED)",        "ru": "Полночь (OLED)",       "en": "Midnight (OLED)"},
    "theme_graphite":   {"uk": "Графіт (Windows 11)",  "ru": "Графит (Windows 11)",  "en": "Graphite (Windows 11)"},
    "theme_light":      {"uk": "Світла",               "ru": "Светлая",              "en": "Light"},

    "acc_cyan":         {"uk": "Блакитний (Cyan)",     "ru": "Голубой (Cyan)",       "en": "Cyan"},
    "acc_emerald":      {"uk": "Смарагдовий (Emerald)","ru": "Изумрудный (Emerald)", "en": "Emerald"},
    "acc_violet":       {"uk": "Фіолетовий (Violet)",  "ru": "Фиолетовый (Violet)",  "en": "Violet"},
    "acc_amber":        {"uk": "Бурштиновий (Amber)",  "ru": "Янтарный (Amber)",     "en": "Amber"},

    # ---------------- Статуси з'єднання ----------------
    "st_starting":      {"uk": "Запуск…",                        "ru": "Запуск…",                        "en": "Starting…"},
    "st_init_conn":     {"uk": "Ініціалізація каналу зв'язку…",  "ru": "Инициализация канала связи…",    "en": "Initializing connection…"},
    "st_conn_cloud":    {"uk": "Підключення до хмари…",          "ru": "Подключение к облаку…",          "en": "Connecting to cloud…"},
    "st_online_cloud":  {"uk": "Онлайн · Хмара",                 "ru": "Онлайн · Облако",                "en": "Online · Cloud"},
    "st_online_ble":    {"uk": "Онлайн · Bluetooth",             "ru": "Онлайн · Bluetooth",             "en": "Online · Bluetooth"},
    "st_reconnecting":  {"uk": "Перепідключення…",               "ru": "Переподключение…",               "en": "Reconnecting…"},
    "st_station_off":   {"uk": "Станція офлайн у хмарі",         "ru": "Станция оффлайн в облаке",       "en": "Station offline in cloud"},
    "banner_station_off": {
        "uk": "⚠ Станція офлайн у хмарі (немає Wi-Fi на станції) — живих даних немає, показані застарілі!",
        "ru": "⚠ Станция оффлайн в облаке (нет Wi-Fi на станции) — живых данных нет, показаны устаревшие!",
        "en": "⚠ Station is offline in cloud (no Wi-Fi on station) — no live data, values may be stale!",
    },
    "st_broker_deny":   {"uk": "Відмова брокера: {rc}",          "ru": "Отказ брокера: {rc}",            "en": "Broker rejected: {rc}"},
    "st_refresh_mqtt":  {"uk": "Оновлення MQTT-токена…",         "ru": "Обновление MQTT-токена…",        "en": "Refreshing MQTT token…"},
    "st_refresh_tok":   {"uk": "Оновлення токена…",              "ru": "Обновление токена…",             "en": "Refreshing token…"},
    "st_wait_station":  {"uk": "Очікування відповіді станції…",  "ru": "Ожидание ответа станции…",       "en": "Waiting for station…"},
    "st_cloud_to_ble":  {"uk": "Хмара недоступна → BLE…",        "ru": "Облако недоступно → BLE…",       "en": "Cloud unavailable → BLE…"},
    "st_ble_scan":      {"uk": "Пошук станції по Bluetooth…",    "ru": "Поиск станции по Bluetooth…",    "en": "Scanning Bluetooth…"},
    "st_ble_conn":      {"uk": "BLE підключення до {addr}…",     "ru": "BLE подключение к {addr}…",      "en": "BLE connecting to {addr}…"},
    "st_error":         {"uk": "Помилка",                        "ru": "Ошибка",                         "en": "Error"},

    "ch_cloud":         {"uk": "Хмара MQTT",                     "ru": "Облако MQTT",                    "en": "Cloud MQTT"},
    "ch_ble":           {"uk": "Bluetooth LE",                   "ru": "Bluetooth LE",                   "en": "Bluetooth LE"},
    "sub_updated":      {"uk": "{ch}  ·  MAC {mac}  ·  оновлено о {ts}",
                         "ru": "{ch}  ·  MAC {mac}  ·  обновлено в {ts}",
                         "en": "{ch}  ·  MAC {mac}  ·  updated at {ts}"},
    "mac_auto":         {"uk": "авто",                           "ru": "авто",                           "en": "auto"},

    # ---------------- Головне вікно / Шапка / Кнопки ----------------
    "tip_poll_now":     {"uk": "Миттєво опитати станцію",        "ru": "Мгновенно опросить станцию",     "en": "Poll station immediately"},
    "btn_panel":        {"uk": "📌 Панель",                      "ru": "📌 Панель",                      "en": "📌 Taskbar"},
    "tip_panel_btn":    {"uk": "Показати/сховати віджет біля трею на панелі завдань",
                         "ru": "Показать/скрыть виджет возле трея на панели задач",
                         "en": "Show/hide taskbar widget next to system tray"},
    "btn_settings":     {"uk": "⚙  Налаштування",                "ru": "⚙  Настройки",                   "en": "⚙  Settings"},
    "btn_hide_tray":    {"uk": "Згорнути в трей",                "ru": "Свернуть в трей",                "en": "Minimize to Tray"},

    # ---------------- Банер відключення світла ----------------
    "banner_outage":    {"uk": "⚡ СВІТЛО ЗНИКЛО — живлення від станції{since}{ch}",
                         "ru": "⚡ СВЕТ ПРОПАЛ — питание от станции{since}{ch}",
                         "en": "⚡ POWER OUTAGE — running on station{since}{ch}"},
    "banner_since_hm":  {"uk": "  ·  триває {h} год {m:02d} хв", "ru": "  ·  длится {h} ч {m:02d} м",   "en": "  ·  for {h}h {m:02d}m"},
    "banner_since_m":   {"uk": "  ·  триває {m} хв",             "ru": "  ·  длится {m} мин",            "en": "  ·  for {m}m"},
    "banner_via_ble":   {"uk": " [по Bluetooth]",                "ru": " [по Bluetooth]",                "en": " [via Bluetooth]"},

    # ---------------- Hero блок та індикатор заряду ----------------
    "gauge_waiting":    {"uk": "Очікування даних",               "ru": "Ожидание данных",                "en": "Waiting for data"},
    "badge_on_batt":    {"uk": "⚡ НА БАТАРЕЇ",                  "ru": "⚡ НА БАТАРЕЕ",                  "en": "⚡ ON BATTERY"},
    "badge_charging":   {"uk": "⚡ ЗАРЯДЖАННЯ",                  "ru": "⚡ ЗАРЯДКА",                     "en": "⚡ CHARGING"},
    "badge_on_grid":    {"uk": "🔌 ВІД МЕРЕЖІ",                  "ru": "🔌 ОТ СЕТИ",                     "en": "🔌 ON GRID"},

    "cap_time_rem":     {"uk": "ЗАЛИШОК ЧАСУ",                   "ru": "ОСТАТОК ВРЕМЕНИ",                "en": "REMAINING TIME"},
    "cap_to_full":      {"uk": "ДО ПОВНОГО ЗАРЯДУ",              "ru": "ДО ПОЛНОГО ЗАРЯДА",              "en": "TIME TO FULL"},
    "cap_batt_left":    {"uk": "ЗАЛИШИЛОСЬ РОБОТИ ВІД БАТАРЕЇ",  "ru": "ОСТАЛОСЬ РАБОТЫ ОТ БАТАРЕИ",     "en": "BATTERY RUNTIME LEFT"},
    "cap_reserve":      {"uk": "ЗАПАС АВТОНОМНОСТІ",             "ru": "ЗАПАС АВТОНОМНОСТИ",             "en": "BACKUP RESERVE"},

    "eta_wait_pkt":     {"uk": "Очікування першого пакета телеметрії…",
                         "ru": "Ожидание первого пакета телеметрии…",
                         "en": "Waiting for first telemetry packet…"},
    "eta_full_at":      {"uk": "Зарядиться до 100% приблизно о {eta}",
                         "ru": "Зарядится до 100% примерно к {eta}",
                         "en": "Full charge (100%) around {eta}"},
    "eta_charging":     {"uk": "Триває заряджання станції",      "ru": "Идёт зарядка станции",           "en": "Station is charging"},
    "eta_empty_at":     {"uk": "За поточного навантаження ({w} {uw}) вистачить до ~{eta}",
                         "ru": "При текущей нагрузке ({w} {uw}) хватит до ~{eta}",
                         "en": "At current load ({w} {uw}) lasts until ~{eta}"},
    "eta_on_batt":      {"uk": "Живлення від акумулятора",       "ru": "Питание от аккумулятора",        "en": "Running on battery"},
    "eta_standby_est":  {"uk": "У разі зникнення світла ({w} {uw}) вистачить на ~{t}",
                         "ru": "При отключении света ({w} {uw}) хватит на ~{t}",
                         "en": "If grid fails ({w} {uw}), backup lasts ~{t}"},
    "eta_standby_idle": {"uk": "Станція в черговому режимі від мережі",
                         "ru": "Станция в дежурном режиме от сети",
                         "en": "Station in grid standby mode"},

    "flow_init":        {"uk": "Баланс потужності: —",           "ru": "Баланс мощности: —",             "en": "Power balance: —"},
    "flow_charge":      {"uk": "⚡ Чистий заряд: +{net} {uw}  (вхід {inp} {uw} / вихід {out} {uw})",
                         "ru": "⚡ Чистый заряд: +{net} {uw}  (вход {inp} {uw} / выход {out} {uw})",
                         "en": "⚡ Net charge: +{net} {uw}  (in {inp} {uw} / out {out} {uw})"},
    "flow_discharge":   {"uk": "🔋 Розряд батареї: {net} {uw}  (навантаження {out} {uw})",
                         "ru": "🔋 Разряд батареи: {net} {uw}  (нагрузка {out} {uw})",
                         "en": "🔋 Discharging: {net} {uw}  (load {out} {uw})"},
    "flow_passthrough": {"uk": "🔌 Транзит / буфер: вхід {inp} {uw} · вихід {out} {uw}",
                         "ru": "🔌 Транзит / буфер: вход {inp} {uw} · выход {out} {uw}",
                         "en": "🔌 Pass-through / UPS: in {inp} {uw} · out {out} {uw}"},

    "ports_title":      {"uk": "ПОРТИ ТА РЕЖИМИ",                "ru": "ПОРТЫ И РЕЖИМЫ",                 "en": "PORTS & MODES"},
    "port_grid":        {"uk": "МЕРЕЖА",                         "ru": "СЕТЬ",                           "en": "GRID"},
    "port_grid_ok":     {"uk": "МЕРЕЖА ОК",                      "ru": "СЕТЬ ОК",                        "en": "GRID OK"},
    "port_grid_no":     {"uk": "МЕРЕЖІ НЕМА",                    "ru": "СЕТЬ НЕТ",                       "en": "NO GRID"},
    "extra_batt":       {"uk": "Дод. батареї: {val}",            "ru": "Доп. батареи: {val}",            "en": "Extra batteries: {val}"},

    # ---------------- Картки 2x2 ----------------
    "card_out_title":   {"uk": "ВИХІД (НАВАНТАЖЕННЯ)",           "ru": "ВЫХОД (НАГРУЗКА)",               "en": "OUTPUT (LOAD)"},
    "card_out_sub":     {"uk": "AC 220V: {ac} {uw}  ·  DC/USB: {dc} {uw}",
                         "ru": "AC 220V: {ac} {uw}  ·  DC/USB: {dc} {uw}",
                         "en": "AC 220V: {ac} {uw}  ·  DC/USB: {dc} {uw}"},

    "card_in_title":    {"uk": "ВХІД (ЗАРЯДЖАННЯ)",              "ru": "ВХОД (ЗАРЯДКА)",                 "en": "INPUT (CHARGE)"},
    "card_in_sub":      {"uk": "Мережа: {ac} {uw}  ·  DC/PV: {dc} {uw}  ·  USB-C: {usb} {uw}",
                         "ru": "Сеть: {ac} {uw}  ·  DC/PV: {dc} {uw}  ·  USB-C: {usb} {uw}",
                         "en": "Grid: {ac} {uw}  ·  DC/PV: {dc} {uw}  ·  USB-C: {usb} {uw}"},

    "card_ac_title":    {"uk": "ІНВЕРТОР AC ВИХІД",              "ru": "ИНВЕРТОР AC ВЫХОД",              "en": "AC INVERTER OUTPUT"},
    "card_ac_sub":      {"uk": "Активна: {w} {uw}",              "ru": "Активная: {w} {uw}",             "en": "Active: {w} {uw}"},
    "card_ac_sub_va":   {"uk": "  ·  Повна: {va} {uva}",         "ru": "  ·  Полная: {va} {uva}",        "en": "  ·  Apparent: {va} {uva}"},

    "card_net_title":   {"uk": "ВХІДНА МЕРЕЖА",                  "ru": "ВХОДНАЯ СЕТЬ",                   "en": "GRID INPUT"},
    "card_net_off":     {"uk": "Відсутня",                       "ru": "Отключена",                      "en": "Disconnected"},
    "card_net_sub":     {"uk": "Запас: ~{kwh:.2f} {ukwh}",       "ru": "Запас: ~{kwh:.2f} {ukwh}",       "en": "Reserve: ~{kwh:.2f} {ukwh}"},
    "card_net_pv":      {"uk": "  ·  PV лічильник: {pv} {ukwh}", "ru": "  ·  PV счётчик: {pv} {ukwh}",   "en": "  ·  PV total: {pv} {ukwh}"},

    # ---------------- Графік потужності ----------------
    "chart_title":      {"uk": "ГРАФІК ПОТУЖНОСТІ (ВТ)",         "ru": "ГРАФИК МОЩНОСТИ (ВТ)",           "en": "POWER CHART (W)"},
    "chart_init_sub":   {"uk": "Вихід / Вхід",                   "ru": "Выход / Вход",                   "en": "Output / Input"},
    "chart_stats":      {"uk": "Зараз: {cur} {uw}  ·  Середнє: {avg} {uw}  ·  Пік: {mx} {uw}",
                         "ru": "Сейчас: {cur} {uw}  ·  Средн: {avg} {uw}  ·  Пик: {mx} {uw}",
                         "en": "Now: {cur} {uw}  ·  Avg: {avg} {uw}  ·  Peak: {mx} {uw}"},
    "chart_wait":       {"uk": "Накопичення даних для графіка потужності…",
                         "ru": "Накопление данных для графика мощности…",
                         "en": "Collecting samples for power chart…"},
    "chart_hover":      {"uk": "{ts}  •  Вихід: {out} {uw}",     "ru": "{ts}  •  Выход: {out} {uw}",     "en": "{ts}  •  Out: {out} {uw}"},
    "chart_hover_in":   {"uk": "  •  Вхід: {inp} {uw}",          "ru": "  •  Вход: {inp} {uw}",          "en": "  •  In: {inp} {uw}"},

    # ---------------- Нижні вкладки ----------------
    "tab_events":       {"uk": "⚡ Події",                        "ru": "⚡ События",                      "en": "⚡ Events"},
    "tab_energy":       {"uk": "🔌 Лічильник кВт·год",           "ru": "🔌 Счётчик кВт·ч",               "en": "🔌 Energy Meter"},
    "tab_heatmap":      {"uk": "🗓 Карта відключень",             "ru": "🗓 Карта отключений",             "en": "🗓 Outage Map"},
    "tab_techlog":      {"uk": "🖧 Журнал зв'язку",              "ru": "🖧 Журнал связи",                "en": "🖧 Connection Log"},

    "btn_copy_log":     {"uk": "Скопіювати лог",                 "ru": "Скопировать лог",                "en": "Copy Log"},
    "btn_clear_log":    {"uk": "Очистити лог",                   "ru": "Очистить лог",                   "en": "Clear Log"},

    # ---------------- Лічильник кВт·год ----------------
    "per_today":        {"uk": "Сьогодні",                       "ru": "Сегодня",                        "en": "Today"},
    "per_week":         {"uk": "7 днів",                         "ru": "7 дней",                         "en": "7 Days"},
    "per_month":        {"uk": "30 днів",                        "ru": "30 дней",                        "en": "30 Days"},
    "per_all":          {"uk": "Увесь час",                      "ru": "Всё время",                      "en": "All Time"},
    "cur_tariff":       {"uk": "Тариф зараз: {r:g} {cur}/{ukwh}","ru": "Текущий тариф: {r:g} {cur}/{ukwh}","en": "Current rate: {r:g} {cur}/{ukwh}"},

    "ec_out_title":     {"uk": "СПОЖИВАННЯ НАВАНТАЖЕННЯ",        "ru": "ПОТРЕБЛЕНИЕ НАГРУЗКИ",           "en": "LOAD CONSUMPTION"},
    "ec_out_sub":       {"uk": "Віддано приладам (AC + DC + USB)","ru": "Отдано приборам (AC + DC + USB)","en": "Delivered to loads (AC + DC + USB)"},
    "ec_grid_title":    {"uk": "ВЗЯТО З МЕРЕЖІ",                 "ru": "ЗАБРАНО ИЗ СЕТИ",                "en": "DRAWN FROM GRID"},
    "ec_grid_sub":      {"uk": "Вартість за тарифом: {c:.2f} {cur}","ru": "Стоимость по тарифу: {c:.2f} {cur}","en": "Estimated cost: {c:.2f} {cur}"},
    "ec_batt_title":    {"uk": "ВІД БАТАРЕЇ В БЛЕКАУТ",          "ru": "ОТ БАТАРЕИ В БЛЭКАУТ",           "en": "ON BATTERY (OUTAGES)"},
    "ec_batt_sub":      {"uk": "Автономне живлення без мережі ({p}%)","ru": "Автономное питание без сети ({p}%)","en": "Off-grid backup share ({p}%)"},
    "ec_pv_title":      {"uk": "СОНЦЕ / DC ВХІД",                "ru": "СОЛНЦЕ / DC ВХОД",               "en": "SOLAR / DC INPUT"},
    "ec_pv_sub":        {"uk": "Економія від сонця: ~{s:.2f} {cur}","ru": "Экономия от солнца: ~{s:.2f} {cur}","en": "Solar savings: ~{s:.2f} {cur}"},
    "dchart_wait":      {"uk": "Накопичення статистики кВт·год…","ru": "Накопление статистики кВт·ч…",   "en": "Collecting kWh history…"},
    "dchart_tip":       {"uk": "{d}  •  Навантаження: {o:.2f} {u}  •  З мережі: {g:.2f} {u}",
                         "ru": "{d}  •  Нагрузка: {o:.2f} {u}  •  Из сети: {g:.2f} {u}",
                         "en": "{d}  •  Load: {o:.2f} {u}  •  Grid: {g:.2f} {u}"},
    "dchart_tip_pv":    {"uk": "  •  Сонце: {p:.2f} {u}",        "ru": "  •  Солнце: {p:.2f} {u}",       "en": "  •  Solar: {p:.2f} {u}"},

    # ---------------- Карта відключень ----------------
    "map_summary":      {"uk": "Відключень: {cnt}  ·  Сумарно без світла: {tot}  ·  Макс: {mx}  ·  Мін. заряд: {msoc}{peak}",
                         "ru": "Отключений: {cnt}  ·  Суммарно без света: {tot}  ·  Макс: {mx}  ·  Мин. заряд: {msoc}{peak}",
                         "en": "Outages: {cnt}  ·  Total off-grid: {tot}  ·  Longest: {mx}  ·  Min SOC: {msoc}{peak}"},
    "map_peak_hour":    {"uk": "  ·  Найчастіша година: {h:02d}:00 ({p}%)",
                         "ru": "  ·  Частый час: {h:02d}:00 ({p}%)",
                         "en": "  ·  Peak outage hour: {h:02d}:00 ({p}%)"},
    "hm_no_data":       {"uk": "Немає даних для карти відключень","ru": "Нет данных для карты отключений","en": "No data for outage map"},
    "hm_leg_ok":        {"uk": "Світло є",                       "ru": "Свет есть",                      "en": "Grid OK"},
    "hm_leg_15":        {"uk": "1–15 хв",                        "ru": "1–15 мин",                       "en": "1–15m"},
    "hm_leg_40":        {"uk": "15–40 хв",                       "ru": "15–40 мин",                      "en": "15–40m"},
    "hm_leg_60":        {"uk": "40–60 хв без світла",            "ru": "40–60 мин без света",            "en": "40–60m outage"},
    "hm_leg_none":      {"uk": "Немає даних",                    "ru": "Нет данных",                     "en": "No data"},
    "hm_tip_out":       {"uk": "⚡ Без світла: {m} хв із 60",    "ru": "⚡ Без света: {m} мин из 60",    "en": "⚡ No power: {m} min of 60"},
    "hm_tip_ok":        {"uk": "✅ Світло було (моніторинг {m} хв)","ru": "✅ Свет был (мониторинг {m} мин)","en": "✅ Grid OK (monitored {m} min)"},
    "hm_tip_none":      {"uk": "Немає даних (монітор був вимкнений)","ru": "Нет данных (монитор был выключен)","en": "No data (monitor was off)"},
    "hm_tip_risk":      {"uk": "Ризик години: {p}%",             "ru": "Риск часа: {p}%",                "en": "Hour risk: {p}%"},

    # ---------------- Віджет панелі завдань та Трей ----------------
    "pill_pref_full":   {"uk": "зар. ",                          "ru": "зар. ",                          "en": "chg "},
    "pill_pref_rem":    {"uk": "зал. ",                          "ru": "ост. ",                          "en": "rem "},
    "pill_on_batt":     {"uk": "На батареї",                     "ru": "На батарее",                     "en": "On battery"},
    "pill_on_grid":     {"uk": "Від мережі",                     "ru": "От сети",                        "en": "On grid"},

    "tip_on_batt_caps": {"uk": "НА БАТАРЕЇ",                     "ru": "НА БАТАРЕЕ",                     "en": "ON BATTERY"},
    "tip_soc_line":     {"uk": "Заряд: {soc}",                   "ru": "Заряд: {soc}",                   "en": "Battery: {soc}"},
    "tip_time_line":    {"uk": "Залишок часу: {t}",              "ru": "Остаток времени: {t}",           "en": "Remaining time: {t}"},
    "tip_pwr_line":     {"uk": "Вихід: {out} {uw}  |  Вхід: {inp} {uw}",
                         "ru": "Выход: {out} {uw}  |  Вход: {inp} {uw}",
                         "en": "Out: {out} {uw}  |  In: {inp} {uw}"},
    "tip_vol_line":     {"uk": "Мережа: {inv} {uv}  |  Вихід: {outv} {uv}",
                         "ru": "Сеть: {inv} {uv}  |  Выход: {outv} {uv}",
                         "en": "Grid: {inv} {uv}  |  Out: {outv} {uv}"},

    # ---------------- Контекстне меню трею / віджета ----------------
    "menu_open":        {"uk": "Відкрити монітор",               "ru": "Открыть монитор",                "en": "Open Monitor"},
    "menu_poll":        {"uk": "Оновити дані зараз",             "ru": "Обновить данные сейчас",         "en": "Refresh Now"},
    "menu_channel":     {"uk": "Канал зв'язку",                  "ru": "Канал связи",                    "en": "Connection Channel"},
    "menu_ch_auto":     {"uk": "🌐+🔵 Авто: Хмара + BLE резерв", "ru": "🌐+🔵 Авто: Облако + BLE резерв","en": "🌐+🔵 Auto: Cloud + BLE Fallback"},
    "menu_ch_ble":      {"uk": "🔵 Тільки Bluetooth (BLE офлайн)","ru": "🔵 Только Bluetooth (BLE офлайн)","en": "🔵 Bluetooth Only (BLE Offline)"},
    "menu_ch_cloud":    {"uk": "🌐 Тільки Хмара (MQTT)",         "ru": "🌐 Только Облако (MQTT)",        "en": "🌐 Cloud Only (MQTT)"},
    "menu_pill":        {"uk": "Віджет біля трею на панелі завдань","ru": "Виджет на панели задач возле трея","en": "Taskbar Widget Next to Tray"},
    "menu_pill_fmt":    {"uk": "Формат віджета панелі",          "ru": "Формат виджета панели",          "en": "Taskbar Widget Format"},
    "menu_fmt_st":      {"uk": "Заряд + Час (94% · 7год 51хв)",  "ru": "Заряд + Время (94% · 7ч 51м)",   "en": "Battery + Time (94% · 7h 51m)"},
    "menu_fmt_stp":     {"uk": "Заряд + Час + Потужність",       "ru": "Заряд + Время + Мощность",       "en": "Battery + Time + Power"},
    "menu_fmt_2l":      {"uk": "Два рядки (компактний)",         "ru": "Две строки (компактный)",        "en": "Two Lines (Compact)"},
    "menu_fmt_sp":      {"uk": "Заряд + Потужність",             "ru": "Заряд + Мощность",               "en": "Battery + Power"},
    "menu_lang":        {"uk": "Мова / Language",                "ru": "Язык / Language",                "en": "Language / Мова"},
    "menu_settings":    {"uk": "Налаштування…",                  "ru": "Настройки…",                     "en": "Settings…"},
    "menu_quit":        {"uk": "Вихід",                          "ru": "Выход",                          "en": "Quit"},

    # ---------------- Сповіщення та події ----------------
    "ev_outage_title":  {"uk": "⚡ Зникло світло",               "ru": "⚡ Пропадание света",            "en": "⚡ Power Outage"},
    "ev_outage_msg":    {"uk": "Світло зникло — навантаження {load} {uw} переведено на станцію (заряд {soc}%{rem})",
                         "ru": "Свет пропал — нагрузка {load} {uw} переведена на станцию (заряд {soc}%{rem})",
                         "en": "Grid power lost — {load} {uw} load switched to station (battery {soc}%{rem})"},
    "ev_restore_title": {"uk": "✅ Мережу відновлено",           "ru": "✅ Сеть восстановлена",          "en": "✅ Grid Restored"},
    "ev_restore_msg":   {"uk": "Електромережу відновлено{dur}. Заряд станції: {soc}%",
                         "ru": "Электросеть восстановлена{dur}. Заряд станции: {soc}%",
                         "en": "Grid power restored{dur}. Station battery: {soc}%"},
    "ev_restore_dur":   {"uk": " (відключення тривало {t})",     "ru": " (отключение длилось {t})",      "en": " (outage lasted {t})"},
    "ev_low_title":     {"uk": "🔋 Низький заряд ({soc}%)",      "ru": "🔋 Низкий заряд ({soc}%)",       "en": "🔋 Low Battery ({soc}%)"},
    "ev_low_msg":       {"uk": "Заряд станції знизився до {soc}% (навантаження {load} {uw}{rem})",
                         "ru": "Заряд станции снизился до {soc}% (нагрузка {load} {uw}{rem})",
                         "en": "Station battery dropped to {soc}% (load {load} {uw}{rem})"},
    "ev_crit_title":    {"uk": "🚨 Критичний заряд ({soc}%)",    "ru": "🚨 Критический заряд ({soc}%)",  "en": "🚨 Critical Battery ({soc}%)"},
    "ev_crit_msg":      {"uk": "КРИТИЧНИЙ заряд {soc}%! Навантаження {load} {uw}{rem}. Збережіть роботу на ПК!",
                         "ru": "КРИТИЧЕСКИЙ заряд {soc}%! Нагрузка {load} {uw}{rem}. Сохраните работу на ПК!",
                         "en": "CRITICAL battery {soc}%! Load {load} {uw}{rem}. Save your work on PC!"},
    "ev_full_title":    {"uk": "🔌 Заряд завершено",             "ru": "🔌 Заряд завершён",              "en": "🔌 Fully Charged"},
    "ev_full_msg":      {"uk": "Станцію заряджено до {soc}%",    "ru": "Станция заряжена до {soc}%",     "en": "Station charged to {soc}%"},
    "ev_load_title":    {"uk": "⚠ Високе навантаження",          "ru": "⚠ Высокая нагрузка",             "en": "⚠ High Load"},
    "ev_load_msg":      {"uk": "Високе вихідне навантаження: {load} {uw} (заряд {soc}%)",
                         "ru": "Высокая выходная нагрузка: {load} {uw} (заряд {soc}%)",
                         "en": "High power output: {load} {uw} (battery {soc}%)"},
    "ev_rem_part":      {"uk": ", вистачить на ~{t}",            "ru": ", хватит на ~{t}",               "en": ", ~{t} remaining"},
    "ev_hist_soc":      {"uk": "заряд {soc}%",                   "ru": "заряд {soc}%",                   "en": "battery {soc}%"},
    "ev_hist_load":     {"uk": "навантаження {w} {uw}",          "ru": "нагрузка {w} {uw}",              "en": "load {w} {uw}"},
    "ev_hist_dur":      {"uk": "тривало {t}",                    "ru": "длилось {t}",                    "en": "lasted {t}"},

    "test_notif_title": {"uk": "🔋 Низький заряд станції ({thr}%)","ru": "🔋 Низкий заряд станции ({thr}%)","en": "🔋 Low Station Battery ({thr}%)"},
    "test_notif_msg":   {"uk": "Тестове сповіщення: заряд знизився до {thr}%. Залишок часу: ~{rem}.",
                         "ru": "Тестовое уведомление: заряд опустился до {thr}%. Остаток времени: ~{rem}.",
                         "en": "Test notification: battery dropped to {thr}%. Estimated runtime: ~{rem}."},

    # ---------------- Вікно Налаштувань ----------------
    "dlg_title":        {"uk": "Налаштування — BrightEMS Monitor v2",
                         "ru": "Настройки — BrightEMS Monitor v2",
                         "en": "Settings — BrightEMS Monitor v2"},
    "btn_save":         {"uk": "Зберегти та застосувати",        "ru": "Сохранить и применить",          "en": "Save & Apply"},
    "btn_cancel":       {"uk": "Скасувати",                      "ru": "Отмена",                         "en": "Cancel"},

    "stab_account":     {"uk": "Акаунт",                         "ru": "Аккаунт",                        "en": "Account"},
    "stab_conn":        {"uk": "Хмара та Bluetooth",             "ru": "Облако и Bluetooth",             "en": "Cloud & Bluetooth"},
    "stab_taskbar":     {"uk": "Панель і трей",                  "ru": "Панель и трей",                  "en": "Taskbar & Tray"},
    "stab_notify":      {"uk": "Сповіщення",                     "ru": "Уведомления",                    "en": "Notifications"},
    "stab_energy":      {"uk": "Тарифи та кВт·год",              "ru": "Тарифы и кВт·ч",                 "en": "Tariffs & kWh"},
    "stab_ui":          {"uk": "Інтерфейс",                      "ru": "Интерфейс",                      "en": "Interface"},

    # Вкладка 1: Акаунт
    "auth_email_opt":   {"uk": "Авто-вхід за Email і паролем (рекомендовано)",
                         "ru": "Авто-вход по Email и паролю (рекомендуется)",
                         "en": "Auto-login with Email & Password (recommended)"},
    "auth_sess_opt":    {"uk": "Session token (uni-id JWT)",     "ru": "Session token (uni-id JWT)",     "en": "Session token (uni-id JWT)"},
    "auth_acc_opt":     {"uk": "Access token (MQTT JWT)",        "ru": "Access token (MQTT JWT)",        "en": "Access token (MQTT JWT)"},
    "lbl_auth_mode":    {"uk": "Режим авторизації:",             "ru": "Режим авторизации:",             "en": "Auth mode:"},
    "lbl_email":        {"uk": "Email акаунта:",                 "ru": "Email аккаунта:",                "en": "Account Email:"},
    "lbl_pwd":          {"uk": "Пароль:",                        "ru": "Пароль:",                        "en": "Password:"},
    "btn_check_login":  {"uk": "🔍 Перевірити вхід і знайти станцію у хмарі",
                         "ru": "🔍 Проверить вход и найти станцию в облаке",
                         "en": "🔍 Test Login & Find Station in Cloud"},
    "login_checking":   {"uk": "Перевірка входу…",               "ru": "Проверка входа…",                "en": "Checking login…"},
    "login_ok_found":   {"uk": "✅ Вхід успішний! Знайдено станцію: {name} ({mac})",
                         "ru": "✅ Вход успешен! Найдена станция: {name} ({mac})",
                         "en": "✅ Login OK! Found station: {name} ({mac})"},
    "login_ok_empty":   {"uk": "✅ Вхід успішний, але список пристроїв порожній.",
                         "ru": "✅ Вход успешен, но список устройств пуст.",
                         "en": "✅ Login OK, but device list is empty."},
    "lbl_wifi_mac":     {"uk": "Wi-Fi MAC станції:",             "ru": "Wi-Fi MAC станции:",             "en": "Station Wi-Fi MAC:"},
    "ph_mac":           {"uk": "Порожньо = автовизначення (напр. AABBCCDDEEFF)",
                         "ru": "Пусто = автоопределение (напр. AABBCCDDEEFF)",
                         "en": "Empty = auto-detect (e.g. AABBCCDDEEFF)"},
    "lbl_st_name":      {"uk": "Назва станції:",                 "ru": "Название станции:",              "en": "Station Name:"},
    "ph_st_name":       {"uk": "Напр. Fossibot F3600 Pro",       "ru": "Напр. Fossibot F3600 Pro",       "en": "e.g. Fossibot F3600 Pro"},
    "lbl_batt_wh":      {"uk": "Повна ємність батарей:",         "ru": "Полная ёмкость батарей:",        "en": "Total Battery Capacity:"},
    "ph_optional":      {"uk": "Опційно для ручного режиму",     "ru": "Опционально для ручного режима", "en": "Optional for manual mode"},
    "hint_account":     {"uk": "Для F3600 Pro базова ємність — 3840 Вт·год (+3840 Вт·год за кожен дод. блок FB3840).",
                         "ru": "Для F3600 Pro базовая ёмкость — 3840 Вт·ч (+3840 Вт·ч за каждый доп. блок FB3840).",
                         "en": "F3600 Pro base capacity is 3840 Wh (+3840 Wh per extra FB3840 battery pack)."},

    # Вкладка 2: Хмара та Bluetooth
    "conn_opt_auto":    {"uk": "🌐+🔵 Хмара + авто-резерв Bluetooth (BLE) без інтернету",
                         "ru": "🌐+🔵 Облако + авто-резерв Bluetooth (BLE) без интернета",
                         "en": "🌐+🔵 Cloud + Auto Bluetooth (BLE) Offline Fallback"},
    "conn_opt_ble":     {"uk": "🔵 Тільки Bluetooth (BLE напряму до станції, офлайн)",
                         "ru": "🔵 Только Bluetooth (BLE напрямую к станции, офлайн)",
                         "en": "🔵 Bluetooth Only (Direct BLE, Offline)"},
    "conn_opt_cloud":   {"uk": "🌐 Тільки Хмара (MQTT)",         "ru": "🌐 Только Облако (MQTT)",        "en": "🌐 Cloud Only (MQTT)"},
    "lbl_conn_mode":    {"uk": "Канал зв'язку:",                 "ru": "Канал связи:",                   "en": "Connection Channel:"},
    "lbl_ble_addr":     {"uk": "BLE-адреса станції:",            "ru": "BLE-адрес станции:",             "en": "Station BLE Address:"},
    "ph_ble_addr":      {"uk": "Порожньо = автопошук за сервісом A002 / MAC",
                         "ru": "Пусто = автопоиск по сервису A002 / MAC",
                         "en": "Empty = auto-discover by service A002 / MAC"},
    "btn_ble_scan":     {"uk": "🔵 Знайти по Bluetooth",         "ru": "🔵 Найти по Bluetooth",          "en": "🔵 Scan Bluetooth"},
    "ble_ready":        {"uk": "Bluetooth LE готовий (WinRT / bleak)",
                         "ru": "Bluetooth LE готов (WinRT / bleak)",
                         "en": "Bluetooth LE ready (WinRT / bleak)"},
    "ble_missing":      {"uk": "⚠ Бібліотеку bleak не встановлено","ru": "⚠ Библиотека bleak не установлена","en": "⚠ bleak library not installed"},
    "ble_scanning":     {"uk": "Сканування Bluetooth ефіру (4.5 сек)… Переконайтесь, що Bluetooth на ПК увімкнено.",
                         "ru": "Сканирование Bluetooth эфира (4.5 сек)… Убедитесь, что Bluetooth на ПК включён.",
                         "en": "Scanning Bluetooth LE (4.5s)… Make sure PC Bluetooth is enabled."},
    "ble_found_n":      {"uk": "✅ Знайдено станцій: {n}. Обрано: {addr}",
                         "ru": "✅ Найдено станций: {n}. Выбрана: {addr}",
                         "en": "✅ Found {n} station(s). Selected: {addr}"},
    "ble_not_found":    {"uk": "Станції поруч не знайдено (перевірте Bluetooth на ПК і закрийте BLE-з'єднання на телефоні).",
                         "ru": "Станции рядом не найдены (проверьте Bluetooth на ПК и закройте BLE в телефоне).",
                         "en": "No stations found nearby (check PC Bluetooth and disconnect phone BLE)."},
    "lbl_ble_timers":   {"uk": "Таймінги Bluetooth:",            "ru": "Тайминги Bluetooth:",            "en": "Bluetooth Timers:"},
    "sfx_ble_poll":     {"uk": " сек (опитування BLE)",          "ru": " сек (опрос BLE)",               "en": " s (BLE poll)"},
    "sfx_cloud_ret":    {"uk": " хв (перевірка хмари)",          "ru": " мин (проверка облака)",         "en": " min (cloud check)"},
    "lbl_mqtt_host":    {"uk": "Хмарний MQTT:",                  "ru": "Облачный MQTT:",                 "en": "Cloud MQTT Host:"},
    "lbl_mqtt_params":  {"uk": "Параметри MQTT:",                "ru": "Параметры MQTT:",                "en": "MQTT Options:"},
    "lbl_cloud_timers": {"uk": "Таймінги хмари:",                "ru": "Тайминги облака:",               "en": "Cloud Timers:"},
    "sfx_cloud_poll":   {"uk": " сек (опитування)",              "ru": " сек (опрос)",                   "en": " s (poll)"},
    "sfx_stale_ble":    {"uk": " сек (таймаут -> BLE)",          "ru": " сек (таймаут -> BLE)",          "en": " s (timeout -> BLE)"},
    "cb_auto_reauth":   {"uk": "Авто-перевипуск access_token при відмові авторизації MQTT",
                         "ru": "Авто-перевыпуск access_token при отказе авторизации MQTT",
                         "en": "Auto-refresh access_token on MQTT auth rejection"},

    # Вкладка 3: Панель і трей
    "cb_tb_enable":     {"uk": "Показувати віджет заряду і часу біля трею на панелі завдань",
                         "ru": "Показывать виджет заряда и времени на панели задач возле трея",
                         "en": "Show battery % & runtime widget on taskbar next to tray"},
    "fmt_opt_st":       {"uk": "Заряд + Залишок часу  (93.8% · 7год 51хв)",
                         "ru": "Заряд + Остаток времени  (93.8% · 7ч 51м)",
                         "en": "Battery + Remaining Time  (93.8% · 7h 51m)"},
    "fmt_opt_stp":      {"uk": "Заряд + Час + Потужність  (93.8% · 7год 51хв · 408 Вт)",
                         "ru": "Заряд + Время + Мощность  (93.8% · 7ч 51м · 408 Вт)",
                         "en": "Battery + Time + Power  (93.8% · 7h 51m · 408 W)"},
    "fmt_opt_2l":       {"uk": "Компактний у 2 рядки  (93.8% · 408 Вт / зал. 7год 51хв)",
                         "ru": "Компактный в 2 строки  (93.8% · 408 Вт / ост. 7ч 51м)",
                         "en": "Compact 2-line  (93.8% · 408 W / rem 7h 51m)"},
    "fmt_opt_sp":       {"uk": "Заряд + Потужність  (93.8% · 408 Вт)",
                         "ru": "Заряд + Мощность  (93.8% · 408 Вт)",
                         "en": "Battery + Power  (93.8% · 408 W)"},
    "lbl_tb_fmt":       {"uk": "Формат віджета:",                "ru": "Формат виджета:",                "en": "Widget Format:"},
    "lbl_tb_pos":       {"uk": "Позиція біля трею:",             "ru": "Позиция возле трея:",            "en": "Position Next to Tray:"},
    "sfx_px_left":      {"uk": " px вліво",                      "ru": " px влево",                      "en": " px left"},
    "btn_reset":        {"uk": "Скинути",                        "ru": "Сброс",                          "en": "Reset"},
    "lbl_tb_style":     {"uk": "Зовнішній вигляд:",              "ru": "Внешний вид:",                   "en": "Appearance:"},
    "lbl_font":         {"uk": "Шрифт:",                         "ru": "Шрифт:",                         "en": "Font:"},
    "lbl_opacity":      {"uk": "Непрозорість:",                  "ru": "Непрозрачность:",                "en": "Opacity:"},
    "cb_tb_fs":         {"uk": "Автоматично ховати у повноекранних іграх та відео",
                         "ru": "Автоматически скрывать в полноэкранных играх и видео",
                         "en": "Auto-hide in fullscreen games and videos"},
    "cb_tb_lock":       {"uk": "Закріпити позицію (заборонити перетягування мишею)",
                         "ru": "Закрепить позицию (запретить перетаскивание мышью)",
                         "en": "Lock position (disable mouse dragging)"},
    "tray_opt_2l":      {"uk": "Два рядки в іконці: % заряду + год/хв",
                         "ru": "Две строки в иконке: % заряда + часы/мин",
                         "en": "Two lines in icon: % + hours/min"},
    "tray_opt_ring":    {"uk": "Кругова шкала з % заряду",       "ru": "Круговая шкала с % заряда",      "en": "Circular gauge with %"},
    "tray_opt_batt":    {"uk": "Батарея з % заряду",             "ru": "Батарея с % заряда",             "en": "Battery icon with %"},
    "lbl_tray_icon":    {"uk": "Іконка в треї:",                 "ru": "Иконка в трее:",                 "en": "Tray Icon Style:"},
    "cb_tray_second":   {"uk": "Додаткова друга іконка в самому треї окремо для залишку часу",
                         "ru": "Дополнительная вторая иконка в самом трее отдельно для остатка времени",
                         "en": "Show second separate tray icon dedicated to remaining time"},
    "lbl_tray_tip":     {"uk": "Підказка трею:",                 "ru": "Подсказка трея:",                "en": "Tray Tooltip:"},
    "cb_tip_soc":       {"uk": "Заряд",                          "ru": "Заряд",                          "en": "Battery"},
    "cb_tip_time":      {"uk": "Час",                            "ru": "Время",                          "en": "Time"},
    "cb_tip_pwr":       {"uk": "Потужність",                     "ru": "Мощность",                       "en": "Power"},
    "cb_tip_vol":       {"uk": "Напруга",                        "ru": "Напряжение",                     "en": "Voltage"},

    # Вкладка 4: Сповіщення
    "cb_n_out":         {"uk": "⚡ Зникнення світла (перехід станції на батарею)",
                         "ru": "⚡ Пропадание света (переход станции на батарею)",
                         "en": "⚡ Power outage (switched to battery)"},
    "cb_n_res":         {"uk": "✅ Відновлення електромережі",   "ru": "✅ Восстановление электросети",  "en": "✅ Grid power restored"},
    "cb_n_low":         {"uk": "🔋 Низький заряд батареї при:",  "ru": "🔋 Низкий заряд батареи при:",   "en": "🔋 Low battery alert at:"},
    "cb_n_crit":        {"uk": "🚨 Критичний заряд при:",        "ru": "🚨 Критический заряд при:",      "en": "🚨 Critical battery at:"},
    "sfx_rep_min":      {"uk": " хв (повтор)",                   "ru": " мин (повтор)",                  "en": " min (repeat)"},
    "cb_n_full":        {"uk": "🔌 Заряджання завершено (поріг):","ru": "🔌 Зарядка завершена (порог):", "en": "🔌 Charge complete (threshold):"},
    "cb_n_load":        {"uk": "⚠ Високе навантаження понад:",   "ru": "⚠ Высокая нагрузка свыше:",      "en": "⚠ High output load above:"},
    "lbl_n_methods":    {"uk": "Способи оповіщення:",            "ru": "Способы оповещения:",            "en": "Alert Channels:"},
    "cb_n_win":         {"uk": "Системне сповіщення Windows (Центр сповіщень)",
                         "ru": "Системное уведомление Windows (Центр уведомлений)",
                         "en": "Windows System Notification (Action Center)"},
    "cb_n_popup":       {"uk": "Спливаюча картка поверх вікон (видна навіть у режимі «Не турбувати»)",
                         "ru": "Всплывающая карточка поверх окон (видна даже в режиме «Не беспокоить»)",
                         "en": "On-screen popup toast card (visible even during Do Not Disturb)"},
    "cb_n_sound":       {"uk": "Звуковий сигнал Windows під час подій",
                         "ru": "Звуковой сигнал Windows при событиях",
                         "en": "Windows sound chime on alerts"},
    "btn_n_test":       {"uk": "🔔 Перевірити сповіщення (тест 20% заряду)",
                         "ru": "🔔 Проверить уведомление (тест 20% заряда)",
                         "en": "🔔 Send Test Notification (20% battery)"},

    # Вкладка 5: Тарифи та кВт·год
    "lbl_currency":     {"uk": "Валюта:",                        "ru": "Валюта:",                        "en": "Currency:"},
    "lbl_day_rate":     {"uk": "Денний тариф:",                  "ru": "Дневной тариф:",                 "en": "Day Tariff:"},
    "sfx_per_kwh":      {"uk": " за кВт·год",                    "ru": " за кВт·ч",                      "en": " per kWh"},
    "cb_night_on":      {"uk": "Двозонний тариф (День / Ніч)",   "ru": "Двухзонный тариф (День / Ночь)", "en": "Dual-zone Tariff (Day / Night)"},
    "lbl_night_rate":   {"uk": "Нічний тариф:",                  "ru": "Ночной тариф:",                  "en": "Night Tariff:"},
    "lbl_night_hrs":    {"uk": "Нічні години:",                  "ru": "Ночные часы:",                   "en": "Night Hours:"},
    "lbl_from":         {"uk": "з",                              "ru": "с",                              "en": "from"},
    "lbl_to":           {"uk": "до",                             "ru": "до",                             "en": "to"},
    "lbl_files_exp":    {"uk": "Файли та експорт:",              "ru": "Файлы и экспорт:",               "en": "Files & Export:"},
    "btn_open_dir":     {"uk": "📂 Папка конфігу",               "ru": "📂 Папка конфига",               "en": "📂 Config Folder"},
    "btn_exp_csv":      {"uk": "📄 Експорт подій CSV",           "ru": "📄 Экспорт событий CSV",         "en": "📄 Export Events CSV"},
    "lbl_rst_stats":    {"uk": "Скидання статистики:",           "ru": "Сброс статистики:",              "en": "Reset Data:"},
    "btn_rst_energy":   {"uk": "🗑 Скинути лічильник і карту",   "ru": "🗑 Сбросить счётчик и карту",    "en": "🗑 Reset kWh & Map"},
    "btn_clr_events":   {"uk": "🗑 Очистити події",              "ru": "🗑 Очистить события",            "en": "🗑 Clear Events"},

    # Вкладка 6: Інтерфейс (включно з вибором мови!)
    "lbl_lang":         {"uk": "Мова інтерфейсу:",               "ru": "Язык интерфейса:",               "en": "Language:"},
    "lbl_theme":        {"uk": "Тема оформлення:",               "ru": "Тема оформления:",               "en": "Theme:"},
    "lbl_accent":       {"uk": "Акцентний колір:",               "ru": "Акцентный цвет:",                "en": "Accent Color:"},
    "lbl_chart_hist":   {"uk": "Історія графіка:",               "ru": "История графика:",               "en": "Chart History:"},
    "cb_soc_dec":       {"uk": "Показувати десяті частки відсотка (93.8% замість 94%)",
                         "ru": "Показывать десятые доли процента (93.8% вместо 94%)",
                         "en": "Show decimal percentage (93.8% instead of 94%)"},
    "cb_calc_fb":       {"uk": "Розраховувати залишок часу за Вт·год, якщо станція віддає 0 хв",
                         "ru": "Рассчитывать остаток времени по Вт·ч, если станция отдаёт 0 мин",
                         "en": "Estimate runtime from Wh capacity when station reports 0 min"},
    "cb_on_top":        {"uk": "Тримати головне вікно поверх усіх вікон",
                         "ru": "Держать главное окно поверх всех окон",
                         "en": "Keep main window Always on Top"},
    "cb_close_tray":    {"uk": "Згортати в трей при закритті вікна на хрестик",
                         "ru": "Сворачивать в трей при закрытии окна на крестик",
                         "en": "Minimize to tray when closing window"},
    "cb_start_min":     {"uk": "Запускати застосунок згорнутим у трей",
                         "ru": "Запускать приложение свёрнутым в трей",
                         "en": "Start minimized to system tray"},
    "cb_autostart":     {"uk": "Автозапуск разом із Windows",    "ru": "Автозапуск вместе с Windows",    "en": "Launch automatically with Windows"},

    # ---------------- Діалоги та помилки ----------------
    "dlg_exp_title":    {"uk": "Експорт історії подій",          "ru": "Экспорт истории событий",        "en": "Export Event History"},
    "dlg_exp_ok_t":     {"uk": "Експорт завершено",              "ru": "Экспорт завершён",               "en": "Export Complete"},
    "dlg_exp_ok_m":     {"uk": "Історію збережено у:\n{path}",   "ru": "История сохранена в:\n{path}",   "en": "History saved to:\n{path}"},
    "dlg_exp_err":      {"uk": "Помилка експорту",               "ru": "Ошибка экспорта",                "en": "Export Error"},
    "csv_headers":      {"uk": "Час;Тип події;Заряд %;Навантаження Вт;Тривалість сек",
                         "ru": "Время;Тип события;Заряд %;Нагрузка Вт;Длительность сек",
                         "en": "Timestamp;Event Type;Battery %;Load W;Duration sec"},

    "dlg_clr_t":        {"uk": "Очистити історію",               "ru": "Очистить историю",               "en": "Clear History"},
    "dlg_clr_m":        {"uk": "Видалити всі збережені події відключень із журналу?",
                         "ru": "Удалить все сохранённые события отключений из журнала?",
                         "en": "Delete all saved outage events from history?"},
    "dlg_rst_t":        {"uk": "Скинути лічильник і карту",      "ru": "Сбросить счётчик и карту",       "en": "Reset Meter & Map"},
    "dlg_rst_m":        {"uk": "Обнулити накопичені кВт·год і теплову карту відключень?",
                         "ru": "Обнулить накопленные кВт·ч и тепловую карту отключений?",
                         "en": "Reset accumulated kWh and the outage heatmap?"},

    "err_no_creds":     {"uk": "Не вказано email або пароль у Налаштування → Акаунт",
                         "ru": "Не указаны email или пароль в Настройках → Аккаунт",
                         "en": "Email or password missing in Settings → Account"},
    "err_login_fail":   {"uk": "Вхід не вдався (код {code}): {msg}",
                         "ru": "Вход не удался (код {code}): {msg}",
                         "en": "Login failed (code {code}): {msg}"},
    "err_no_access":    {"uk": "Не вказано Access token у Налаштування → Акаунт",
                         "ru": "Не указан Access token в Настройках → Аккаунт",
                         "en": "Access token missing in Settings → Account"},
    "err_no_mac":       {"uk": "Не вдалося визначити MAC станції. Вкажіть його у Налаштування → Акаунт → MAC",
                         "ru": "Не удалось определить MAC станции. Укажите его в Настройки → Аккаунт → MAC",
                         "en": "Could not detect station MAC. Enter it in Settings → Account → MAC"},
    "err_no_both":      {"uk": "Немає зв'язку ані через Хмару ({c}), ані по Bluetooth ({b})",
                         "ru": "Нет связи ни по Облаку ({c}), ни по Bluetooth ({b})",
                         "en": "No connection via Cloud ({c}) or Bluetooth ({b})"},
}


def tr(key, lang=None, **kwargs):
    l = lang or _current_lang
    entry = STRINGS.get(key)
    if not entry:
        return key
    text = entry.get(l) or entry.get(DEFAULT_LANG) or key
    if kwargs:
        try:
            return text.format(**kwargs)
        except Exception:
            return text
    return text


def fmt_duration(mins, style="long", lang=None):
    """
    Локалізоване форматування хвилин:
      uk: '7 год 51 хв' / '7год 51хв' / '7:51' / '45хв' / '5 дн'
      ru: '7 ч 51 м'    / '7ч 51м'    / '7:51' / '45м'  / '5 дн'
      en: '7 h 51 m'    / '7h 51m'    / '7:51' / '45m'  / '5 d'
    """
    if not mins or mins <= 0:
        return "—"
    l = lang or _current_lang
    mins = int(round(mins))

    u = {
        "uk": ("д", "дн", "год", "г", "хв"),
        "ru": ("д", "дн", "ч", "ч", "м"),
        "en": ("d", "d", "h", "h", "m"),
    }.get(l, ("д", "дн", "год", "г", "хв"))
    d_short, d_long, h_long, h_short, m_lbl = u

    if mins >= 6000:
        days = mins // 1440
        return f"{days}{d_short}" if style in ("compact", "tiny") else f"{days} {d_long}"

    h, m = divmod(mins, 60)
    if style == "tiny":
        if h >= 10:
            return f"{h}{h_short}"
        if h >= 1:
            return f"{h}:{m:02d}"
        return f"{m}{m_lbl}"
    if style == "compact":
        return f"{h}{h_short} {m:02d}{m_lbl}" if h else f"{m}{m_lbl}"
    return f"{h} {h_long} {m:02d} {m_lbl}" if h else f"{m} {m_lbl}"
