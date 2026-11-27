# v0.4.0
# { "Depends": "py-genlayer:kzybg95x1gn21dw72m7hyg0maaap04n4nx55j9yt6fkdqxtz6bz0" }

import genlayer as gl

BAND_SIZE = 500

# Direction codes (stored as bigint; avoids negative values):
#   0 = down  (new band < previous band)
#   1 = flat  (new band == previous band)
#   2 = up    (new band > previous band)


def _num_after(text, marker):
    i = text.find(marker)
    if i < 0:
        return 0.0
    j = i + len(marker)
    out = ""
    while j < len(text) and (text[j].isdigit() or text[j] == "."):
        out += text[j]
        j += 1
    if out == "" or out == ".":
        return 0.0
    return float(out)


def _fetch_band():
    try:
        text = gl.nondet.web.render("https://api.binance.com/api/v3/ticker/price?symbol=BTCUSDT")
        price = _num_after(text, '"price":"')
        if price > 0:
            return int(price // BAND_SIZE) * BAND_SIZE
    except Exception:
        pass
    try:
        text = gl.nondet.web.render("https://api.coingecko.com/api/v3/simple/price?ids=bitcoin&vs_currencies=usd")
        price = _num_after(text, '"usd":')
        if price > 0:
            return int(price // BAND_SIZE) * BAND_SIZE
    except Exception:
        pass
    try:
        text = gl.nondet.web.render("https://api.coinbase.com/v2/exchange-rates?currency=BTC")
        price = _num_after(text, '"USD":"')
        if price > 0:
            return int(price // BAND_SIZE) * BAND_SIZE
    except Exception:
        pass
    return 0


class Contract(gl.contract.Contract):
    last_band: gl.bigint
    prev_band: gl.bigint
    direction: gl.bigint
    update_count: gl.bigint

    def __init__(self):
        band = gl.eq_principle.strict_eq(_fetch_band)
        self.last_band = band
        self.prev_band = band
        self.direction = 1
        self.update_count = 1

    @gl.public.write
    def update_price(self) -> None:
        band = gl.eq_principle.strict_eq(_fetch_band)
        if band > 0:
            self.prev_band = self.last_band
            self.last_band = band
            if band > self.prev_band:
                self.direction = 2
            elif band < self.prev_band:
                self.direction = 0
            else:
                self.direction = 1
            self.update_count += 1

    @gl.public.view
    def get_last_band(self) -> gl.bigint:
        return self.last_band

    @gl.public.view
    def get_prev_band(self) -> gl.bigint:
        return self.prev_band

    @gl.public.view
    def get_direction(self) -> gl.bigint:
        return self.direction

    @gl.public.view
    def get_band_size(self) -> gl.bigint:
        return BAND_SIZE

    @gl.public.view
    def get_update_count(self) -> gl.bigint:
        return self.update_count

    @gl.public.view
    def is_band_in_range(self, low: gl.bigint, high: gl.bigint) -> bool:
        return low <= self.last_band < high

    @gl.public.view
    def is_trending_up(self) -> bool:
        return self.direction == 2

    @gl.public.view
    def is_trending_down(self) -> bool:
        return self.direction == 0
