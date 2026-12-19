from pathlib import Path

from fastapi.templating import Jinja2Templates

BASE_DIR = Path(__file__).parent
PAGE_SIZE = 10

templates = Jinja2Templates(directory=BASE_DIR / "templates")
