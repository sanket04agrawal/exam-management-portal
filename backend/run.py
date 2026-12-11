"""Start the REST API on its own:

    cd backend
    python run.py            ->  http://localhost:5001/api  (health: /api/health)

Host/port come from API_HOST / API_PORT (backend/.env). Port 5001 is the default
because macOS uses port 5000 for AirPlay Receiver.
"""
import os

from app import create_app

app = create_app()

if __name__ == '__main__':
    app.run(host=os.environ.get('API_HOST', '127.0.0.1'),
            port=int(os.environ.get('API_PORT', 5001)),
            debug=app.config['DEBUG'])
