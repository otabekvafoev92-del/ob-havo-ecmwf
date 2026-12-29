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
    # Eurasia (the owner, 29.12.2026: Asia is not split into parts, Eurasia is added)
    'eurasia': dict(proj='+proj=eqearth +lon_0=84 +datum=WGS84 +units=m', box=(-16, 4, 180, 88), core=(-10, 25, 175, 78), ne=50, tol=0.04, lake_rank=3, min_pop=4e6,
                    sea_rank=3, dem_z=4, name={'uz': 'Yevrosiyo', 'ru': 'Евразия'}, region={'uz': 'Yevrosiyo quruqligi', 'ru': 'суше Евразии'}),
}

