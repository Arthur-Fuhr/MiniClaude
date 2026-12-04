from miniclaude.icon import ORANGE, GRAY, make_icon


def test_connected_icon_is_orange_with_white_center():
    img = make_icon(True)
    assert img.size == (64, 64) and img.mode == "RGBA"
    assert img.getpixel((32, 32))[:3] == (255, 255, 255) or img.getpixel((32, 20))[:3] == (255, 255, 255)
    assert img.getpixel((8, 32))[:3] == ORANGE


def test_disconnected_icon_is_gray():
    assert make_icon(False).getpixel((8, 32))[:3] == GRAY
