"""WebSocket (Flask-SocketIO): prijava tokenom, sobe i real-time obaveštenja.

Sobe:
- "admini"            svi povezani admini (admin događaji)
- "korisnik:<id>"     sve veze jednog korisnika (lični događaji)
- "token:<jti>"       veze otvorene jednim tokenom (prekid pri odjavi)
"""
