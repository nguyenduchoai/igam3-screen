# "Vietnam Theme" for a screen standing upright (320x480). Instead of the network, it shows how much of the Claude
# subscription is used (5-hour session and week, as Claude Code's /usage) and the AI tokens of today.

import socket

from PIL import Image, ImageDraw

import ai_tokens
import claude_usage
import i18n
import moon
import weather
from i18n import tr
from vietnam_screen import (CREAM, GOLD, GOLD_DARK, GOLD_LIGHT, JADE, LACQUER_BOTTOM, LACQUER_TOP, MONO_BOLD, MUTED,
                            PANEL, RED, ROBOTO, ROBOTO_BOLD, ROBOTO_MEDIUM, VietnamScreen, countdown, drum, fit, font,
                            human_duration, level_color, logo_badge, lotus, lunar_texts, solar_text, star, tomorrow_text)

W, H = 320, 480
CARD_W, CARD_H = 145, 58
CARDS = {"cpu": (12, 322), "ram": (163, 322), "ssd": (12, 386), "system": (163, 386)}
AI = (12, 194, W - 12, 314)
DIVIDER_Y = 184


class PortraitScreen(VietnamScreen):
    CARDS, CARD_W = CARDS, CARD_W

    def background(self):
        key = (i18n.LANG, self.logo)
        if key in self._background:
            return self._background[key]
        img = Image.new("RGBA", (W, H))
        d = ImageDraw.Draw(img)
        for y in range(H):
            t = (y / H) ** 1.2
            d.line([(0, y), (W, y)], fill=tuple(int(LACQUER_TOP[j] + (LACQUER_BOTTOM[j] - LACQUER_TOP[j]) * t) for j in range(3)) + (255,))
        watermark = drum(380, GOLD + (255,))
        watermark.putalpha(watermark.getchannel("A").point(lambda a: a * 40 // 255))
        img.alpha_composite(watermark, (90, 150))
        d.rectangle([2, 2, W - 3, H - 3], outline=GOLD_DARK, width=1)
        d.rectangle([5, 5, W - 6, H - 6], outline=GOLD_DARK + (140,), width=1)
        for x, y in ((5, 5), (W - 6, 5), (5, H - 6), (W - 6, H - 6)):
            d.ellipse([x - 3, y - 3, x + 3, y + 3], fill=GOLD)
        badge = logo_badge(self.logo, max_width=110) if self.logo else None
        if badge:
            img.alpha_composite(badge, (12, 9))
        else:
            star(d, 22, 20, 7, GOLD)
            d.text((34, 20), "VIỆT NAM", font=font(ROBOTO_BOLD, 12), fill=GOLD, anchor="lm")
        d.line([(12, 34), (W - 12, 34)], fill=GOLD_DARK, width=1)
        for x in range(14, W - 14, 8):
            d.polygon([(x, 35), (x + 4, 39), (x + 8, 35)], fill=GOLD_DARK)
        d.line([(12, DIVIDER_Y), (W / 2 - 16, DIVIDER_Y)], fill=GOLD_DARK, width=1)
        d.line([(W / 2 + 16, DIVIDER_Y), (W - 12, DIVIDER_Y)], fill=GOLD_DARK, width=1)
        img.alpha_composite(drum(28, GOLD + (255,)), (W // 2 - 14, DIVIDER_Y - 14))
        panels = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        p = ImageDraw.Draw(panels)
        p.rounded_rectangle(AI, radius=8, fill=PANEL, outline=GOLD_DARK + (255,), width=1)
        for x, y in CARDS.values():
            p.rounded_rectangle([x, y, x + CARD_W, y + CARD_H], radius=8, fill=PANEL, outline=GOLD_DARK + (255,), width=1)
        img.alpha_composite(panels)
        labels = {"cpu": "CPU", "ram": "RAM", "ssd": tr("Ổ SSD", "SSD"), "system": tr("HỆ THỐNG", "SYSTEM")}
        for key_, (x, y) in CARDS.items():
            d.text((x + 10, y + 11), labels[key_], font=font(ROBOTO_BOLD, 11), fill=GOLD, anchor="lm")
        x, y = CARDS["system"]
        d.text((x + 10, y + 31), tr("Đã chạy", "Uptime"), font=font(ROBOTO, 11), fill=MUTED, anchor="lm")
        d.text((x + 10, y + 47), "Ping", font=font(ROBOTO, 11), fill=MUTED, anchor="lm")
        d.text((AI[0] + 10, AI[1] + 12), "CLAUDE CODE", font=font(ROBOTO_BOLD, 11), fill=GOLD, anchor="lm")
        self._background = {key: img}
        return img

    def moon_dial(self, fraction):
        key = round(fraction, 3)
        if key not in self._dials:
            self._dials = {key: moon.dial(66, fraction, plate=(84, 14, 12), frame=GOLD, gold=(238, 198, 104))}
        return self._dials[key]

    def render(self, now, values, place, forecast):
        img = self.background().copy()
        d = ImageDraw.Draw(img)
        vi = i18n.LANG == "vi"
        if place:
            d.text((W - 14, 20), place["name"], font=fit(d, place["name"], ROBOTO, 11, 150), fill=MUTED, anchor="rm")
        # Time, and the weather beside it
        hhmm = now.strftime("%H:%M")
        big = font(MONO_BOLD, 48)
        d.text((13, 91), hhmm, font=big, fill=(60, 10, 8), anchor="ls")
        d.text((12, 90), hhmm, font=big, fill=GOLD_LIGHT, anchor="ls")
        d.text((15 + d.textlength(hhmm, font=big), 90), f":{now:%S}", font=font(MONO_BOLD, 16), fill=GOLD, anchor="ls")
        import clock_screen
        current = (forecast or {}).get("current") or {}
        x0 = 212
        if current:
            kind, text = weather.describe(current.get("weather_code"), vi)
            img.alpha_composite(clock_screen.icon(kind, 34, bool(current.get("is_day", 1))), (x0, 46))
            d.text((x0 + 38, 63), f"{round(current.get('temperature_2m', 0))}°", font=font(ROBOTO_BOLD, 26), fill=CREAM, anchor="lm")
            d.text((x0, 92), text, font=fit(d, text, ROBOTO_MEDIUM, 12, W - 14 - x0), fill=CREAM, anchor="lm")
        else:
            line = tr("Đang lấy thời tiết…", "Getting the weather…") if place else tr("Chưa đặt thành phố", "No city set")
            d.text((x0, 70), line, font=fit(d, line, ROBOTO, 11, W - 14 - x0), fill=MUTED, anchor="lm")
        # Solar and lunar dates, moonphase window on the right
        d.text((12, 112), solar_text(now, vi), font=font(ROBOTO_MEDIUM, 14), fill=CREAM, anchor="lm")
        img.alpha_composite(lotus(16), (11, 124))
        lunar_text, special, names = lunar_texts(now, vi)
        d.text((31, 133), lunar_text, font=fit(d, lunar_text, ROBOTO_BOLD, 14, 200), fill=GOLD, anchor="lm")
        if special:
            width = d.textlength(special, font=font(ROBOTO_BOLD, 11))
            d.rounded_rectangle([12, 144, 26 + width, 160], radius=8, fill=(150, 24, 18), outline=GOLD)
            d.text((19, 152), special, font=font(ROBOTO_BOLD, 11), fill=GOLD_LIGHT, anchor="lm")
        else:
            d.text((12, 152), names, font=fit(d, names, ROBOTO, 11, 220), fill=MUTED, anchor="lm")
        tomorrow = tomorrow_text(forecast)
        if tomorrow:
            d.text((12, 170), tomorrow, font=fit(d, tomorrow, ROBOTO, 10, 170), fill=MUTED, anchor="lm")
        m = moon.phase(now)
        img.alpha_composite(self.moon_dial(m["fraction"]), (240, 104))
        phase_name = moon.name(m, vi)
        d.text((W - 12, 176), phase_name, font=fit(d, phase_name, ROBOTO_MEDIUM, 10, 118, 7), fill=CREAM, anchor="rm")
        self.ai_panel(d)
        # System values
        self.card_value(d, "cpu", values["cpu"], " · ".join(x for x in (
            f"{values['cpu_temp']:.0f}°C" if values.get("cpu_temp") is not None else "",
            f"{values['cpu_freq']:.2f} GHz" if values.get("cpu_freq") else "") if x))
        self.card_value(d, "ram", values["ram"], f"{values['ram_used']:.1f}/{values['ram_total']:.1f} GB")
        self.card_value(d, "ssd", values["ssd"], f"{values['ssd_used']:.0f}/{values['ssd_total']:.0f} GB")
        x, y = CARDS["system"]
        d.text((x + CARD_W - 10, y + 31), human_duration(values["uptime"]), font=font(ROBOTO_BOLD, 13), fill=CREAM, anchor="rm")
        if values.get("ping"):
            ping, color = f"{values['ping']:.0f} ms", CREAM
        elif not values.get("pinged"):
            ping, color = "…", MUTED
        else:
            ping, color = tr("mất kết nối", "offline"), RED
        d.text((x + CARD_W - 10, y + 47), ping, font=font(ROBOTO_BOLD, 13), fill=color, anchor="rm")
        # Footer
        footer = " · ".join(x for x in (f"IP {values['ip']}" if values["ip"] else tr("Không có mạng", "No network"),
                                        socket.gethostname()) if x)
        d.text((14, 458), footer, font=fit(d, footer, ROBOTO, 10, 180 if self.name else W - 28), fill=MUTED, anchor="lm")
        if self.name:
            d.text((W - 14, 458), self.name, font=fit(d, self.name, ROBOTO_MEDIUM, 11, 110), fill=GOLD, anchor="rm")
        return img.convert("RGB")

    def ai_panel(self, d):
        left, top, right, _ = AI
        usage = claude_usage.usage()
        if usage.plan:
            d.text((right - 10, top + 12), usage.plan.upper(), font=font(ROBOTO_BOLD, 10), fill=MUTED, anchor="rm")
        rows = ((tr("Phiên 5 giờ", "5-hour session"), usage.session, top + 32), (tr("Tuần", "Week"), usage.week, top + 66))
        for label, window, y in rows:
            if window:
                percent = window["percent"]
                reset = countdown(window["resets"]) if window["resets"] else tr("chưa bắt đầu", "not started")
                d.text((left + 10, y), label, font=font(ROBOTO_MEDIUM, 12), fill=CREAM, anchor="lm")
                d.text((left + 10 + d.textlength(label, font=font(ROBOTO_MEDIUM, 12)) + 6, y), reset,
                       font=font(ROBOTO, 10), fill=MUTED, anchor="lm")
                d.text((right - 10, y), f"{percent:.0f}%", font=font(ROBOTO_BOLD, 15), fill=level_color(percent), anchor="rm")
                d.rounded_rectangle([left + 10, y + 10, right - 10, y + 17], radius=3, fill=(20, 4, 4))
                filled = left + 10 + (right - left - 20) * max(0.0, min(100.0, percent)) / 100
                if filled > left + 13:
                    d.rounded_rectangle([left + 10, y + 10, filled, y + 17], radius=3, fill=level_color(percent))
            elif y == top + 32:
                message = {"loading": tr("Đang lấy số liệu sử dụng…", "Getting the usage…"),
                           "signed_out": tr("Mở Claude Code để đăng nhập lại", "Open Claude Code to sign in again"),
                           "error": tr("Chưa lấy được số liệu sử dụng", "Usage not available")}.get(usage.state, "")
                d.text((left + 10, y + 16), message, font=fit(d, message, ROBOTO, 11, right - left - 20), fill=MUTED, anchor="lm")
        tokens = tr("Token hôm nay", "Tokens today")
        y = top + 106
        d.text((left + 10, y), tokens, font=font(ROBOTO, 10), fill=MUTED, anchor="lm")
        parts = f"Claude {ai_tokens.short(ai_tokens.today('claude'))} · Codex {ai_tokens.short(ai_tokens.today('codex'))}"
        d.text((right - 10, y), parts, font=fit(d, parts, MONO_BOLD, 11, right - left - 100), fill=CREAM, anchor="rm")
