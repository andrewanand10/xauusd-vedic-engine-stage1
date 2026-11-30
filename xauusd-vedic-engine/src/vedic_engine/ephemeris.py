from __future__ import annotations
from datetime import datetime, timezone
from pathlib import Path
import threading
import swisseph as swe

_LOCK = threading.RLock()
SIGNS = ("Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces")
NAKSHATRAS = ("Ashwini", "Bharani", "Krittika", "Rohini", "Mrigashira", "Ardra", "Punarvasu", "Pushya", "Ashlesha", "Magha", "Purva Phalguni", "Uttara Phalguni", "Hasta", "Chitra", "Swati", "Vishakha", "Anuradha", "Jyeshtha", "Mula", "Purva Ashadha", "Uttara Ashadha", "Shravana", "Dhanishta", "Shatabhisha", "Purva Bhadrapada", "Uttara Bhadrapada", "Revati")

class EphemerisError(RuntimeError):
    pass

def ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        raise ValueError("Datetime must be timezone-aware; pass an explicit UTC offset.")
    return dt.astimezone(timezone.utc)

def julian_day_ut(dt: datetime) -> float:
    dt = ensure_utc(dt)
    hour = dt.hour + dt.minute / 60 + dt.second / 3600 + dt.microsecond / 3_600_000_000
    return swe.julday(dt.year, dt.month, dt.day, hour, swe.GREG_CAL)

class SwissEphemeris:
    """Thread-safe wrapper. Set ephemeris directory before any calculations."""
    def __init__(self, ephe_path: str | Path | None = None, require_swiss_files: bool = False):
        self.ephe_path = Path(ephe_path).expanduser().resolve() if ephe_path else None
        self.require_swiss_files = require_swiss_files
        with _LOCK:
            if self.ephe_path:
                if not self.ephe_path.exists():
                    raise FileNotFoundError(f"Ephemeris directory does not exist: {self.ephe_path}")
                swe.set_ephe_path(str(self.ephe_path))
            swe.set_sid_mode(swe.SIDM_LAHIRI, 0, 0)

    
    def calculate(self, dt: datetime, body: int, sidereal: bool = True) -> tuple[tuple[float, ...], str, float]:
        jd = julian_day_ut(dt)
        flags = swe.FLG_SWIEPH | swe.FLG_SPEED

        if sidereal:
            flags |= swe.FLG_SIDEREAL

        with _LOCK:
            try:
                result = swe.calc_ut(jd, body, flags)

                # Support both pyswisseph (2 values)
                # and pysweph (3 values).
                if len(result) == 2:
                    values, returned_flags = result
                    warning_message = ""
                elif len(result) == 3:
                    values, returned_flags, warning_message = result
                else:
                    raise EphemerisError(
                        f"Unexpected calc_ut return format: {result!r}"
                    )

                ayanamsa = swe.get_ayanamsa_ut(jd)

            except Exception as exc:
                raise EphemerisError(
                    f"Swiss Ephemeris calculation failed at {dt.isoformat()}: {exc}"
                ) from exc

        used_swiss = bool(returned_flags & swe.FLG_SWIEPH)

        source = "SWIEPH" if used_swiss else "MOSEPH_OR_OTHER"

        if self.require_swiss_files and not used_swiss:
            raise EphemerisError(
                f"Swiss ephemeris files were required but calculation "
                f"fell back to another ephemeris. {warning_message}"
            )

        return tuple(values), source, float(ayanamsa)
