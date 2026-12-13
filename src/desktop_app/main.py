
"""TrustGap desktop application entry point."""

from src.desktop_app.app import TrustGapApp


def main():
    app = TrustGapApp()
    app.mainloop()


if __name__ == "__main__":
    main()
