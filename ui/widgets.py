"""Small reusable drawing helpers."""
import pygame

from ui import theme


def text(surface, value, size, color, pos, bold=False, anchor="topleft", max_width=None):
    font = theme.font(size, bold)
    value = str(value)
    if max_width and font.size(value)[0] > max_width:
        while value and font.size(value + "…")[0] > max_width:
            value = value[:-1]
        value += "…"
    image = font.render(value, True, color)
    rect = image.get_rect(**{anchor: pos})
    surface.blit(image, rect)
    return rect


def wrap(value, size, width, bold=False):
    font, lines, line = theme.font(size, bold), [], ""
    for word in str(value).split():
        candidate = f"{line} {word}".strip()
        if line and font.size(candidate)[0] > width:
            lines.append(line)
            line = word
        else:
            line = candidate
    return lines + [line] if line else lines


def box(surface, rect, fill, radius=10, border=None, width=1):
    pygame.draw.rect(surface, fill, rect, border_radius=radius)
    if border:
        pygame.draw.rect(surface, border, rect, width, border_radius=radius)


def button(surface, rect, label, mouse, active=False, primary=False, size=14, accent=theme.GOLD):
    hover = rect.collidepoint(mouse)
    fill = theme.CARD_HOVER if hover or active else theme.CARD
    border = accent if active else theme.BORDER
    color = theme.TEXT
    if primary:
        fill = (100, 222, 197) if hover else theme.ACCENT
        border, color = None, (8, 30, 28)
    box(surface, rect, fill, 8, border, 2 if active else 1)
    text(surface, label, size, color, rect.center, bold=True, anchor="center")


def chip(surface, label, center, color, fill=theme.BG, size=11):
    """Readable label with its own background, so it never mixes with lines."""
    image = theme.font(size, True).render(label, True, color)
    rect = image.get_rect(center=center)
    box(surface, rect.inflate(10, 4), fill, 6, color)
    surface.blit(image, rect)


def bar(surface, rect, fraction, color):
    box(surface, rect, theme.BG, rect.height // 2)
    width = round(rect.width * max(0.0, min(1.0, fraction)))
    if width:
        box(surface, pygame.Rect(rect.x, rect.y, width, rect.height), color, rect.height // 2)


def dashed(surface, color, a, b, width=2, dash=8, gap=6, offset=0.0):
    start, end = pygame.Vector2(a), pygame.Vector2(b)
    length = start.distance_to(end)
    if not length:
        return
    unit = (end - start) / length
    at = (offset % (dash + gap)) - (dash + gap)
    while at < length:
        lo, hi = max(0.0, at), min(length, at + dash)
        if hi > lo:
            pygame.draw.line(surface, color, start + unit * lo, start + unit * hi, width)
        at += dash + gap
