from flask.helpers import get_debug_flag

from app import create_app

app = create_app()
if __name__ == '__main__':
    # FLASK_DEBUG iz .env (učitava ga create_app), ista pravila kao za "flask run"; podrazumevano isključen.
    app.run(debug=get_debug_flag())
