"""The territories of the 7-day films (the owner's brief, 24.12.2026): the projection, the box, what is shown.
box = lon0, lat0, lon1, lat1 of the data and the geography; proj = the map projection (pyproj string)."""

PROFILES = {
    'world': dict(proj='+proj=eqearth +lon_0=0 +datum=WGS84 +units=m', box=(-180, -90, 180, 90), core=(-180, -90, 180, 90), ne=50, tol=0.08, lake_rank=2, min_pop=1e6,
                  include=['Darwin', 'Perth', 'Brisbane', 'Melbourne', 'Sydney', 'Canberra', 'Auckland', 'Wellington', 'Anchorage', 'Yakutsk', 'Reykjavík', 'Nuuk', 'Ushuaia', 'Honolulu'], sea_rank=2, dem_z=4,
                  name={'uz': 'Butun dunyo', 'ru': 'Весь мир'}, region={'uz': 'dunyo quruqligi', 'ru': 'суше мира'}),
    'europe': dict(proj='+proj=lcc +lat_1=43 +lat_2=62 +lat_0=52 +lon_0=14 +datum=WGS84 +units=m', box=(-90, 12, 125, 90), core=(-11, 34.5, 41, 71.5), cont='Europe', ne=10, tol=0.02, lake_rank=5, min_pop=1e6,
                   sea_rank=4, dem_z=5, name={'uz': 'Yevropa', 'ru': 'Европа'}, region={'uz': 'Yevropa quruqligi', 'ru': 'суше Европы'}),
    'asia': dict(proj='+proj=eqearth +lon_0=92 +datum=WGS84 +units=m', box=(-25, -40, 180, 90), core=(38, -9, 148, 77), cont='Asia', fit=(12, 128, 1126, 672), ne=10, tol=0.03, lake_rank=4, min_pop=3e6,
                 sea_rank=3, dem_z=4, name={'uz': 'Osiyo', 'ru': 'Азия'}, region={'uz': 'Osiyo quruqligi', 'ru': 'суше Азии'}),
    # the enlarged Central Asia of the Asia film (a panel): Uzbekistan close up with its neighbours around it, so all 14 centres carry a value without crowding
    # (the owner, 25.12.2026); the neighbours' cities outside it (northern Kazakhstan, southern Afghanistan) stay on the Asia map
    'ca': dict(proj='+proj=lcc +lat_1=37 +lat_2=45 +lat_0=41 +lon_0=66 +datum=WGS84 +units=m', box=(38, 25, 94, 58), core=(55.0, 34.6, 74.0, 46.0), ne=10, tol=0.006, lake_rank=8, min_pop=1e5,
               sea_rank=8, dem_z=6, ca_all=True, name={'uz': 'Markaziy Osiyo', 'ru': 'Центральная Азия'}, region={'uz': '', 'ru': ''}),
    # the data box is wider than the core so that the slanted (conic) map frame never shows an empty corner
    # Platform 5.0 · the Asian sections (the owner, 28.12.2026: the regions of ECMWF's chart menu), 72 h in 3-hour steps
    'eurasia': dict(proj='+proj=lcc +lat_1=35 +lat_2=65 +lat_0=50 +lon_0=80 +datum=WGS84 +units=m', box=(-16, 2, 180, 85), core=(-10, 25, 175, 78), ne=50, tol=0.04, lake_rank=3, min_pop=4e6,
                    sea_rank=3, dem_z=4, name={'uz': 'Yevrosiyo', 'ru': 'Евразия'}, region={'uz': 'Yevrosiyo quruqligi', 'ru': 'суше Евразии'}),
    'south_asia': dict(proj='+proj=lcc +lat_1=12 +lat_2=32 +lat_0=22 +lon_0=78 +datum=WGS84 +units=m', box=(34, -16, 122, 54), core=(60, 5, 98, 38), cont='Asia', ne=10, tol=0.01, lake_rank=6, min_pop=1e6,
                       sea_rank=5, dem_z=5, name={'uz': 'Janubiy Osiyo', 'ru': 'Южная Азия'}, region={'uz': 'Janubiy Osiyo quruqligi', 'ru': 'суше Южной Азии'}),
    'west_asia': dict(proj='+proj=lcc +lat_1=22 +lat_2=40 +lat_0=30 +lon_0=45 +datum=WGS84 +units=m', box=(0, -10, 92, 62), core=(26, 12, 63, 43), cont='Asia', ne=10, tol=0.01, lake_rank=6, min_pop=1e6,
                      sea_rank=5, dem_z=5, name={'uz': 'G‘arbiy Osiyo', 'ru': 'Западная Азия'}, region={'uz': 'G‘arbiy Osiyo quruqligi', 'ru': 'суше Западной Азии'}),
    'east_asia': dict(proj='+proj=lcc +lat_1=25 +lat_2=47 +lat_0=37 +lon_0=120 +datum=WGS84 +units=m', box=(68, -4, 180, 74), core=(98, 18, 146, 54), cont='Asia', ne=10, tol=0.01, lake_rank=6, min_pop=2e6,
                      sea_rank=5, dem_z=5, name={'uz': 'Sharqiy Osiyo', 'ru': 'Восточная Азия'}, region={'uz': 'Sharqiy Osiyo quruqligi', 'ru': 'суше Восточной Азии'}),
    'sea_indo': dict(proj='+proj=merc +lon_0=117 +datum=WGS84 +units=m', box=(70, -25, 165, 38), core=(92, -11, 141, 24), ne=10, tol=0.01, lake_rank=6, min_pop=1e6,
                     sea_rank=5, dem_z=5, name={'uz': 'Janubi-Sharqiy Osiyo va Indoneziya', 'ru': 'Юго-Восточная Азия и Индонезия'}, region={'uz': 'mintaqa quruqligi', 'ru': 'суше региона'}),
    'me_india': dict(proj='+proj=lcc +lat_1=15 +lat_2=35 +lat_0=25 +lon_0=60 +datum=WGS84 +units=m', box=(4, -16, 116, 60), core=(30, 5, 92, 42), cont='Asia', ne=10, tol=0.015, lake_rank=5, min_pop=2e6,
                     sea_rank=4, dem_z=5, name={'uz': 'Yaqin Sharq va Hindiston', 'ru': 'Ближний Восток и Индия'}, region={'uz': 'mintaqa quruqligi', 'ru': 'суше региона'}),
}

