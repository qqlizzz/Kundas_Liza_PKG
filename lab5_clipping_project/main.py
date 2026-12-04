from __future__ import annotations

import tkinter as tk

from gui_app import ClippingLabApp


def main() -> None:
    root = tk.Tk()
    ClippingLabApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
