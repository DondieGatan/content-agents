"""Start the dashboard: python run.py  ->  http://127.0.0.1:5057"""
from app import create_app, start_ticker

app = create_app()

if __name__ == "__main__":
    start_ticker(app, 30)
    app.run(host="127.0.0.1", port=5057, debug=False)
