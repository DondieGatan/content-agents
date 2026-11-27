"""Start the dashboard: python run.py  ->  http://127.0.0.1:5057"""
from app.envfile import load_env

load_env()   # the keys in .env (GEMINI_API_KEY, ...), before the app reads its settings

from app import create_app, start_ticker  # noqa: E402

app = create_app()

if __name__ == "__main__":
    start_ticker(app, 30)
    app.run(host="127.0.0.1", port=5057, debug=False)
