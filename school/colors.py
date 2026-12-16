"""Small helpers for colour and contrast validation."""


def _channel(value):
    value = value / 255.0
    if value <= 0.03928:
        return value / 12.92
    return ((value + 0.055) / 1.055) ** 2.4


def hex_to_rgb(value):
    """Convert ``#RRGGBB`` (or ``#RGB``) to an ``(r, g, b)`` tuple."""
    value = (value or "").strip().lstrip("#")
    if len(value) == 3:
        value = "".join(char * 2 for char in value)
    if len(value) != 6:
        raise ValueError("Expected a 3 or 6 digit hex colour.")
    return tuple(int(value[index : index + 2], 16) for index in (0, 2, 4))


def relative_luminance(value):
    red, green, blue = hex_to_rgb(value)
    return 0.2126 * _channel(red) + 0.7152 * _channel(green) + 0.0722 * _channel(blue)


def contrast_ratio(foreground, background="#FFFFFF"):
    """Return the WCAG contrast ratio between two hex colours."""
    light = relative_luminance(foreground)
    dark = relative_luminance(background)
    lighter, darker = max(light, dark), min(light, dark)
    return (lighter + 0.05) / (darker + 0.05)
