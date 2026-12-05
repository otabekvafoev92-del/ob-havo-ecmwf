"""One glossary for buttons, charts, maps, videos and PDF (so the same thing is always called the same). Natural wording per language, not word-for-word translation."""
G = {
    'reanalysis': dict(ru='Реанализ', uz='Reanaliz', en='Reanalysis'),
    'anomaly': dict(ru='Отклонение от нормы', uz='Me’yordan farq', en='Anomaly'),
    'normal': dict(ru='Климатическая норма', uz='Iqlim me’yori', en='Climatological normal'),
    'precip_acc': dict(ru='Сумма осадков', uz='Yog‘in miqdori', en='Accumulated precipitation'),
    'precip_pct': dict(ru='Осадки к норме', uz='Yog‘in me’yorga nisbatan', en='Precipitation vs normal'),
    'tmean': dict(ru='Средняя температура', uz='O‘rtacha harorat', en='Average temperature'),
    'extreme': dict(ru='Экстремальное значение', uz='Ekstremal qiymat', en='Extreme value'),
    'soil': dict(ru='Влажность почвы', uz='Tuproq namligi', en='Soil moisture'),
    'solar': dict(ru='Солнечная радиация', uz='Quyosh radiatsiyasi', en='Solar radiation'),
    'prev': dict(ru='Предыдущий период', uz='Oldingi davr', en='Previous period'),
    'source': dict(ru='Источник данных', uz='Ma’lumot manbasi', en='Data source'),
    'spatial': dict(ru='Среднее по территории', uz='Hudud bo‘yicha o‘rtacha', en='Spatial average'),
    'period': dict(ru='Период', uz='Davr', en='Period'),
    'updated': dict(ru='Обновлено', uz='Yangilandi', en='Updated'),
    'warmest': dict(ru='Самый тёплый день', uz='Eng iliq kun', en='Warmest day'),
    'coldest': dict(ru='Самый холодный день', uz='Eng sovuq kun', en='Coldest day'),
    'maxdev': dict(ru='Максимальное отклонение', uz='Eng katta farq', en='Largest deviation'),
    'whole': dict(ru='Узбекистан', uz='O‘zbekiston', en='Uzbekistan'),
    'mm': dict(ru='мм', uz='mm', en='mm'), 'c': dict(ru='°C', uz='°C', en='°C'),
    'finding': dict(ru='Вывод', uz='Xulosa', en='Conclusion'),
    'title_month': dict(ru='Климатические итоги {m}', uz='{m} iqlim yakunlari', en='Climate summary of {m}'),
}
MONTH = {  # (nominative for titles in uz/en, genitive for ru)
    'ru': ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'],
    'uz': ['Yanvar', 'Fevral', 'Mart', 'Aprel', 'May', 'Iyun', 'Iyul', 'Avgust', 'Sentabr', 'Oktabr', 'Noyabr', 'Dekabr'],
    'en': ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']}
MONTH_NOM_RU = ['январь', 'февраль', 'март', 'апрель', 'май', 'июнь', 'июль', 'август', 'сентябрь', 'октябрь', 'ноябрь', 'декабрь']
DISCLAIMER = dict(
    ru='Реанализ восстанавливает состояние атмосферы, объединяя метеорологические наблюдения и расчёты численной модели. Поэтому значения могут отличаться от данных отдельных метеостанций.',
    uz='Reanaliz atmosfera holatini meteorologik kuzatuvlar va sonli model hisoblarini birlashtirib tiklaydi. Shuning uchun qiymatlar alohida meteostansiyalar ma’lumotlaridan farq qilishi mumkin.',
    en='A reanalysis reconstructs the state of the atmosphere by combining meteorological observations with a numerical model. Values may therefore differ from individual weather stations.')
SYNTH = dict(ru='ТЕСТОВЫЕ ДАННЫЕ — не реальная погода', uz='SINOV MA’LUMOTLARI — haqiqiy ob-havo emas', en='TEST DATA — not real weather')
NOT_READY = dict(
    ru='Данные реанализа за выбранный период ещё не полностью доступны. Последняя доступная дата: {d}.',
    uz='Tanlangan davr uchun reanaliz ma’lumotlari hali to‘liq mavjud emas. Oxirgi mavjud sana: {d}.',
    en='Reanalysis data for the chosen period are not fully available yet. Last available date: {d}.')
def g(k, l): return G[k][l]
