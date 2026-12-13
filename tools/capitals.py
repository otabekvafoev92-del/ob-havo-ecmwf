"""Capitals for the globe video (13.12.2026: «the capitals of all the countries of both Americas, Europe and Asia»).
(lat, lon, uz, ru, en). Microstates whose capital sits inside another (the Vatican in Rome) are left out; disputed capitals are not listed."""

AMERICAS = [
    (38.90, -77.04, 'Vashington', 'Вашингтон', 'Washington'), (45.42, -75.70, 'Ottava', 'Оттава', 'Ottawa'), (19.43, -99.13, 'Mexiko', 'Мехико', 'Mexico City'),
    (14.63, -90.51, 'Gvatemala', 'Гватемала', 'Guatemala City'), (17.25, -88.77, 'Belmopan', 'Бельмопан', 'Belmopan'), (13.69, -89.22, 'San-Salvador', 'Сан-Сальвадор', 'San Salvador'),
    (14.07, -87.19, 'Tegusigalpa', 'Тегусигальпа', 'Tegucigalpa'), (12.11, -86.24, 'Managua', 'Манагуа', 'Managua'), (9.93, -84.08, 'San-Xose', 'Сан-Хосе', 'San José'),
    (8.98, -79.52, 'Panama', 'Панама', 'Panama City'), (23.11, -82.37, 'Gavana', 'Гавана', 'Havana'), (18.02, -76.80, 'Kingston', 'Кингстон', 'Kingston'),
    (18.54, -72.34, 'Port-o-Prens', 'Порт-о-Пренс', 'Port-au-Prince'), (18.49, -69.93, 'Santo-Domingo', 'Санто-Доминго', 'Santo Domingo'), (25.05, -77.35, 'Nassau', 'Нассау', 'Nassau'),
    (13.10, -59.61, 'Bridjtaun', 'Бриджтаун', 'Bridgetown'), (10.65, -61.51, 'Port-of-Speyn', 'Порт-оф-Спейн', 'Port of Spain'), (14.01, -60.99, 'Kastri', 'Кастри', 'Castries'),
    (13.16, -61.22, 'Kingstaun', 'Кингстаун', 'Kingstown'), (12.06, -61.75, 'Sent-Jorjes', 'Сент-Джорджес', 'St. George’s'), (15.30, -61.39, 'Rozo', 'Розо', 'Roseau'),
    (17.12, -61.85, 'Sent-Jons', 'Сент-Джонс', 'St. John’s'), (17.30, -62.72, 'Bastar', 'Бастер', 'Basseterre'),
    (10.49, -66.88, 'Karakas', 'Каракас', 'Caracas'), (4.71, -74.07, 'Bogota', 'Богота', 'Bogotá'), (-0.18, -78.47, 'Kito', 'Кито', 'Quito'), (-12.05, -77.04, 'Lima', 'Лима', 'Lima'),
    (-16.50, -68.15, 'La-Pas', 'Ла-Пас', 'La Paz'), (-33.45, -70.67, 'Santyago', 'Сантьяго', 'Santiago'), (-34.60, -58.38, 'Buenos-Ayres', 'Буэнос-Айрес', 'Buenos Aires'),
    (-34.90, -56.16, 'Montevideo', 'Монтевидео', 'Montevideo'), (-25.26, -57.58, 'Asunson', 'Асунсьон', 'Asunción'), (-15.79, -47.88, 'Braziliya', 'Бразилиа', 'Brasília'),
    (6.80, -58.16, 'Jorjtaun', 'Джорджтаун', 'Georgetown'), (5.85, -55.20, 'Paramaribo', 'Парамарибо', 'Paramaribo')]

EUROPE = [
    (64.15, -21.94, 'Reykyavik', 'Рейкьявик', 'Reykjavík'), (53.35, -6.26, 'Dublin', 'Дублин', 'Dublin'), (51.51, -0.13, 'London', 'Лондон', 'London'), (38.72, -9.14, 'Lissabon', 'Лиссабон', 'Lisbon'),
    (40.42, -3.70, 'Madrid', 'Мадрид', 'Madrid'), (42.51, 1.52, 'Andorra-la-Velya', 'Андорра-ла-Велья', 'Andorra la Vella'), (48.86, 2.35, 'Parij', 'Париж', 'Paris'),
    (50.85, 4.35, 'Bryussel', 'Брюссель', 'Brussels'), (52.37, 4.90, 'Amsterdam', 'Амстердам', 'Amsterdam'), (49.61, 6.13, 'Lyuksemburg', 'Люксембург', 'Luxembourg'),
    (46.95, 7.45, 'Bern', 'Берн', 'Bern'), (47.14, 9.52, 'Vaduts', 'Вадуц', 'Vaduz'), (43.74, 7.42, 'Monako', 'Монако', 'Monaco'), (41.90, 12.50, 'Rim', 'Рим', 'Rome'),
    (43.94, 12.45, 'San-Marino', 'Сан-Марино', 'San Marino'), (35.90, 14.51, 'Valletta', 'Валлетта', 'Valletta'), (52.52, 13.40, 'Berlin', 'Берлин', 'Berlin'),
    (55.68, 12.57, 'Kopengagen', 'Копенгаген', 'Copenhagen'), (59.91, 10.75, 'Oslo', 'Осло', 'Oslo'), (59.33, 18.07, 'Stokgolm', 'Стокгольм', 'Stockholm'),
    (60.17, 24.94, 'Xelsinki', 'Хельсинки', 'Helsinki'), (59.44, 24.75, 'Tallin', 'Таллин', 'Tallinn'), (56.95, 24.11, 'Riga', 'Рига', 'Riga'), (54.69, 25.28, 'Vilnyus', 'Вильнюс', 'Vilnius'),
    (52.23, 21.01, 'Varshava', 'Варшава', 'Warsaw'), (50.08, 14.44, 'Praga', 'Прага', 'Prague'), (48.21, 16.37, 'Vena', 'Вена', 'Vienna'), (48.15, 17.11, 'Bratislava', 'Братислава', 'Bratislava'),
    (47.50, 19.04, 'Budapesht', 'Будапешт', 'Budapest'), (46.06, 14.51, 'Lyublyana', 'Любляна', 'Ljubljana'), (45.81, 15.98, 'Zagreb', 'Загреб', 'Zagreb'),
    (43.86, 18.41, 'Sarayevo', 'Сараево', 'Sarajevo'), (44.79, 20.45, 'Belgrad', 'Белград', 'Belgrade'), (42.44, 19.26, 'Podgoritsa', 'Подгорица', 'Podgorica'),
    (41.33, 19.82, 'Tirana', 'Тирана', 'Tirana'), (42.00, 21.43, 'Skopye', 'Скопье', 'Skopje'), (37.98, 23.73, 'Afina', 'Афины', 'Athens'), (42.70, 23.32, 'Sofiya', 'София', 'Sofia'),
    (44.43, 26.10, 'Buxarest', 'Бухарест', 'Bucharest'), (47.01, 28.86, 'Kishinyov', 'Кишинёв', 'Chișinău'), (50.45, 30.52, 'Kiyev', 'Киев', 'Kyiv'), (53.90, 27.56, 'Minsk', 'Минск', 'Minsk'),
    (55.76, 37.62, 'Moskva', 'Москва', 'Moscow')]

ASIA = [
    (39.93, 32.86, 'Anqara', 'Анкара', 'Ankara'), (35.17, 33.36, 'Nikosiya', 'Никосия', 'Nicosia'), (33.89, 35.50, 'Bayrut', 'Бейрут', 'Beirut'), (33.51, 36.28, 'Damashq', 'Дамаск', 'Damascus'),
    (31.95, 35.93, 'Ammon', 'Амман', 'Amman'), (33.31, 44.36, 'Bag‘dod', 'Багдад', 'Baghdad'), (24.71, 46.68, 'Ar-Riyod', 'Эр-Рияд', 'Riyadh'), (29.38, 47.99, 'Kuvayt', 'Эль-Кувейт', 'Kuwait City'),
    (26.23, 50.59, 'Manama', 'Манама', 'Manama'), (25.29, 51.53, 'Doha', 'Доха', 'Doha'), (24.45, 54.38, 'Abu-Dabi', 'Абу-Даби', 'Abu Dhabi'), (23.59, 58.41, 'Maskat', 'Маскат', 'Muscat'),
    (15.37, 44.19, 'San’a', 'Сана', 'Sanaa'), (40.18, 44.51, 'Yerevan', 'Ереван', 'Yerevan'), (41.72, 44.79, 'Tbilisi', 'Тбилиси', 'Tbilisi'), (40.41, 49.87, 'Boku', 'Баку', 'Baku'),
    (35.69, 51.39, 'Tehron', 'Тегеран', 'Tehran'), (37.95, 58.38, 'Ashxobod', 'Ашхабад', 'Ashgabat'), (41.31, 69.28, 'Toshkent', 'Ташкент', 'Tashkent'), (38.56, 68.78, 'Dushanbe', 'Душанбе', 'Dushanbe'),
    (42.87, 74.59, 'Bishkek', 'Бишкек', 'Bishkek'), (51.17, 71.45, 'Ostona', 'Астана', 'Astana'), (34.56, 69.21, 'Kobul', 'Кабул', 'Kabul'), (33.69, 73.05, 'Islomobod', 'Исламабад', 'Islamabad'),
    (28.61, 77.21, 'Nyu-Dehli', 'Нью-Дели', 'New Delhi'), (27.72, 85.32, 'Katmandu', 'Катманду', 'Kathmandu'), (27.47, 89.64, 'Thimpxu', 'Тхимпху', 'Thimphu'), (23.81, 90.41, 'Dakka', 'Дакка', 'Dhaka'),
    (6.93, 79.86, 'Kolombo', 'Коломбо', 'Colombo'), (4.18, 73.51, 'Male', 'Мале', 'Malé'), (19.76, 96.08, 'Neypyido', 'Нейпьидо', 'Naypyidaw'), (13.76, 100.50, 'Bangkok', 'Бангкок', 'Bangkok'),
    (17.98, 102.63, 'Ventyan', 'Вьентьян', 'Vientiane'), (21.03, 105.85, 'Xanoy', 'Ханой', 'Hanoi'), (11.56, 104.92, 'Pnompen', 'Пномпень', 'Phnom Penh'), (3.14, 101.69, 'Kuala-Lumpur', 'Куала-Лумпур', 'Kuala Lumpur'),
    (1.35, 103.82, 'Singapur', 'Сингапур', 'Singapore'), (-6.21, 106.85, 'Jakarta', 'Джакарта', 'Jakarta'), (4.94, 114.95, 'Bandar-Seri-Begavan', 'Бандар-Сери-Бегаван', 'Bandar Seri Begawan'),
    (14.60, 120.98, 'Manila', 'Манила', 'Manila'), (-8.56, 125.57, 'Dili', 'Дили', 'Dili'), (39.90, 116.40, 'Pekin', 'Пекин', 'Beijing'), (47.92, 106.91, 'Ulan-Bator', 'Улан-Батор', 'Ulaanbaatar'),
    (39.02, 125.75, 'Pxenyan', 'Пхеньян', 'Pyongyang'), (37.57, 126.98, 'Seul', 'Сеул', 'Seoul'), (35.69, 139.69, 'Tokio', 'Токио', 'Tokyo')]
