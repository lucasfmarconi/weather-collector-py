"""Pure helpers with no hardware access, so they can be unit-tested on the host.

main.py runs a whole cycle on import and cannot be imported off the board.
"""

RETRY_DELAYS = (5, 15, 60, 120, 300)  # seconds between MQTT connect attempts
MIN_VALID_YEAR = 2024  # the ESP32 clock starts in 2000 until NTP sets it


def retry_delay(attempt):
    """Return the seconds to wait after the given failed connect attempt.

    attempt counts failures since the last good connection, starting at 0. The
    delay grows through RETRY_DELAYS and then stays at the last (longest) value.
    """
    index = min(max(attempt, 0), len(RETRY_DELAYS) - 1)
    return RETRY_DELAYS[index]


def clock_is_set(year):
    """Return True if the year shows NTP has set the clock.

    TLS certificate dates are checked against the clock, so the board must not
    connect while it still reports the year 2000.
    """
    return year >= MIN_VALID_YEAR
