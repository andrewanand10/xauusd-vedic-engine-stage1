
import swisseph as swe
from datetime import datetime, timedelta, timezone

swe.set_ephe_path("data/ephe")
swe.set_sid_mode(swe.SIDM_LAHIRI)

START = datetime(2024, 11, 22, 22, 9, 50, tzinfo=timezone.utc)
INTERVAL_MINUTES = 15
SAMPLES = 17

def calculate_node(dt, ephemeris_flag):
    et, jd_ut = swe.utc_to_jd(
        dt.year, dt.month, dt.day,
        dt.hour, dt.minute, dt.second,
        swe.GREG_CAL
    )

    flags = (
        ephemeris_flag
        | swe.FLG_SPEED
        | swe.FLG_SIDEREAL
    )

    result = swe.calc_ut(jd_ut, swe.TRUE_NODE, flags)

    longitude = result[0][0]
    returned_flags = result[1]

    if returned_flags & swe.FLG_SWIEPH:
        source = "SWIEPH"
    elif returned_flags & swe.FLG_MOSEPH:
        source = "MOSEPH"
    elif returned_flags & swe.FLG_JPLEPH:
        source = "JPLEPH"
    else:
        source = "UNKNOWN"

    return longitude, source, returned_flags


print("SWISS EPHEMERIS VS MOSHIER")
print("-" * 110)

for i in range(SAMPLES):
    dt = START + timedelta(minutes=i * INTERVAL_MINUTES)

    swiss_lon, swiss_source, swiss_flags = calculate_node(
        dt, swe.FLG_SWIEPH
    )

    moshier_lon, moshier_source, moshier_flags = calculate_node(
        dt, swe.FLG_MOSEPH
    )

    difference = (swiss_lon - moshier_lon) * 3600

    print(
        f"{dt:%Y-%m-%d %H:%M:%S} UTC | "
        f"Swiss: {swiss_lon:.10f} [{swiss_source}] | "
        f"Moshier: {moshier_lon:.10f} [{moshier_source}] | "
        f"Difference: {difference:.8f} arcsec"
    )
