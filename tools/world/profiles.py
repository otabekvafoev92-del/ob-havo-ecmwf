"""The territories of the 7-day films (the owner's brief, 24.12.2026): the projection, the box, what is shown.
box = lon0, lat0, lon1, lat1 of the data and the geography; proj = the map projection (pyproj string)."""

PROFILES = {
    'world': dict(proj='+proj=eqearth +lon_0=0 +datum=WGS84 +units=m', box=(-180, -90, 180, 90), core=(-180, -58, 180, 84), ne=50, tol=0.08, lake_rank=2, min_pop=8e6, sea_rank=2, dem_z=4,
                  name={'uz': 'Butun dunyo', 'ru': 'Весь мир'}, region={'uz': 'dunyo quruqligi', 'ru': 'суше мира'}),
    'europe': dict(proj='+proj=lcc +lat_1=43 +lat_2=62 +lat_0=52 +lon_0=14 +datum=WGS84 +units=m', box=(-90, 12, 125, 90), core=(-11, 34.5, 41, 71.5), cont='Europe', ne=10, tol=0.02, lake_rank=5, min_pop=1e6,
                   sea_rank=4, dem_z=5, name={'uz': 'Yevropa', 'ru': 'Европа'}, region={'uz': 'Yevropa quruqligi', 'ru': 'суше Европы'}),
    'asia': dict(proj='+proj=eqearth +lon_0=92 +datum=WGS84 +units=m', box=(-25, -40, 180, 90), core=(38, -9, 148, 77), cont='Asia', fit=(12, 128, 1256, 672), ne=10, tol=0.03, lake_rank=4, min_pop=3e6,
                 sea_rank=3, dem_z=4, name={'uz': 'Osiyo', 'ru': 'Азия'}, region={'uz': 'Osiyo quruqligi', 'ru': 'суше Азии'}),
    # the enlarged Central Asia of the Asia film (an inset): Uzbekistan's 14 centres and its neighbours' cities
    'ca': dict(proj='+proj=lcc +lat_1=37 +lat_2=45 +lat_0=41 +lon_0=66 +datum=WGS84 +units=m', box=(46, 30, 86, 51), core=(55.2, 35.4, 74.2, 47.2), ne=10, tol=0.005, lake_rank=8, min_pop=2e5,
               sea_rank=8, dem_z=6, ca_all=True, name={'uz': 'Markaziy Osiyo', 'ru': 'Центральная Азия'}, region={'uz': '', 'ru': ''}),
}
