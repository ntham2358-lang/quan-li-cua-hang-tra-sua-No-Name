from pathlib import Path
from flask import Flask
from controllers.bartender_controller import bartender_bp

BASE_DIR = Path(__file__).resolve().parent

app = Flask(
    __name__,
    template_folder=str(BASE_DIR / "views"),
    static_folder=str(BASE_DIR / "views"),
)
app.register_blueprint(bartender_bp)

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5001, debug=True)
