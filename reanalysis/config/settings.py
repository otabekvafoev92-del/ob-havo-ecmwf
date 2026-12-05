"""Every number of the reanalysis section that is a decision, not a calculation. Thresholds are here and nowhere else (docs: reanalysis/README.md)."""
import os
DATASET_HOURLY = 'reanalysis-era5-land'                       # ERA5-Land hourly, 1950 → ~5 days ago, 0.1° (~9 km)
DATASET_MONTHLY = 'reanalysis-era5-land-monthly-means'        # monthly means, used for the 1991–2020 normal
SOURCE_LABEL = 'ERA5-Land'
LICENCE = 'Contains modified Copernicus Climate Change Service information (ERA5-Land, C3S/ECMWF, Licence to use Copernicus Products)'
CITATION = 'Muñoz Sabater, J. (2019): ERA5-Land hourly data from 1950 to present. C3S Climate Data Store, DOI 10.24381/cds.e2161bac'
NORMAL_PERIOD = (1991, 2020)
TZ = 'Asia/Tashkent'                                           # the display time zone; the model's own time axis stays UTC
LATENCY_DAYS = 6                                               # ERA5-Land-T is about 5 days behind real time: the last day we trust is today − 6
AREA = dict(north=45.8, west=55.8, south=37.0, east=73.3)      # Uzbekistan with a margin (N/W/S/E, degrees)
GRID = 0.1                                                     # ERA5-Land cell size, degrees
VARIABLES = ['2m_temperature', 'total_precipitation']          # stage 1; wind, pressure, snow, soil moisture, radiation come in stage 2
# thresholds (explained in the README); a day is «wet» from WET_DAY_MM of area-mean precipitation
WET_DAY_MM = 1.0
NEAR_ZERO_NORMAL_MM = 5.0                                      # below this monthly normal the «% of normal» is not shown (an absolute deviation in mm instead)
MIN_COMPLETE_FRACTION = 1.0                                    # a month is published as final only with ALL its days
HOT_DAY_C, FROST_DAY_C = 35.0, -5.0                            # daily maximum / minimum used for the counts of hot and frost days (stage 2 uses them)
ANOMALY_NEUTRAL_C = 0.5                                        # |anomaly| below this is «close to normal» in the text
PRECIP_NEUTRAL_PCT = (80, 120)                                 # % of normal inside this range is «close to normal»
CACHE_DIR = os.environ.get('REANALYSIS_CACHE', os.path.join(os.path.dirname(__file__), '..', 'cache', 'data'))
CDS_URL_ENV, CDS_KEY_ENV = 'CDSAPI_URL', 'CDSAPI_KEY'          # the key is read from the environment only (GitHub secret CDSAPI_KEY), never stored in code
CDS_URL_DEFAULT = 'https://cds.climate.copernicus.eu/api'
