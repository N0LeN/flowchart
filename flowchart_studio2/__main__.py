import sys
from . import legacy

def main():
    if len(sys.argv) > 1:
        return legacy.main(sys.argv[1:])
    try:
        from .desktop import launch
    except ImportError as exc:
        print('PySide6 is required for desktop mode: pip install PySide6', exc)
        return 1
    return launch()

if __name__ == '__main__':
    sys.exit(main())
