import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

from app import create_app

app = create_app(os.getenv('FLASK_ENV', 'development'))

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    debug = os.environ.get('FLASK_ENV', 'development') == 'development'
    # the debugger can run code, so by default it is reachable from this computer only
    host = os.environ.get('HOST') or ('127.0.0.1' if debug else '0.0.0.0')
    app.run(host=host, port=port, debug=debug)