"""Miniatura do fundo X11. Usa somente um pixmap, nunca uma janela."""
import sys
from contextlib import closing
from Xlib import display, X, Xatom
from Xlib.error import BadWindow
from PIL import Image, ImageFilter


def main():
    with closing(display.Display()) as server:
        root = server.screen().root
        atom = server.intern_atom("_XROOTPMAP_ID", only_if_exists=True)
        prop = root.get_full_property(atom, Xatom.PIXMAP) if atom else None
        if not prop or len(prop.value) != 1 or not prop.value[0]:
            return
        xid = prop.value[0]
        try:
            server.create_resource_object("window", xid).get_attributes()
        except BadWindow:
            pass
        else:
            return
        pixmap = server.create_resource_object("pixmap", xid)
        geo = pixmap.get_geometry()
        if geo.depth != 24 or geo.width * geo.height > 32000000 or sys.byteorder != "little":
            return
        raw = pixmap.get_image(0, 0, geo.width, geo.height, X.ZPixmap, 0xffffffff).data
    image = Image.frombytes("RGB", (geo.width, geo.height), raw, "raw", "BGRX")
    image.thumbnail((320, 320))
    image.filter(ImageFilter.GaussianBlur(6)).save(sys.stdout.buffer, "PNG")


if __name__ == "__main__":
    main()
