"""Minimalni lokalni SMTP server za testove (samo stdlib). Ništa ne šalje dalje.

Prima mejl kao pravi server i pamti ga, da bi testovi proverili šta je zaista
stiglo iz procesa za slanje.
"""
import email
import socketserver
import threading
import time
from email import policy


class _Obrada(socketserver.StreamRequestHandler):
    def _odgovori(self, linija):
        self.wfile.write(linija.encode('ascii') + b'\r\n')

    def handle(self):
        server = self.server
        if server.kasnjenje:
            time.sleep(server.kasnjenje)
        self._odgovori('220 lazni-smtp spreman')
        posiljalac, primaoci = None, []
        while True:
            linija = self.rfile.readline()
            if not linija:
                return
            komanda = linija.decode('ascii', 'replace').strip()
            velika = komanda.upper()
            if velika.startswith('EHLO'):
                self.wfile.write(b'250-lazni-smtp\r\n250 8BITMIME\r\n')
            elif velika.startswith('HELO'):
                self._odgovori('250 lazni-smtp')
            elif velika.startswith('MAIL FROM:'):
                posiljalac, primaoci = komanda[10:].strip(' <>'), []
                self._odgovori('250 OK')
            elif velika.startswith('RCPT TO:'):
                primaoci.append(komanda[8:].strip(' <>'))
                self._odgovori('250 OK')
            elif velika == 'DATA':
                self._odgovori('354 kraj sa <CRLF>.<CRLF>')
                linije = []
                while True:
                    red = self.rfile.readline()
                    if red in (b'.\r\n', b'.\n', b''):
                        break
                    linije.append(red[1:] if red.startswith(b'..') else red)
                mejl = email.message_from_bytes(b''.join(linije), policy=policy.default)
                server.primljeni.append({'od': posiljalac, 'za': primaoci, 'mejl': mejl})
                self._odgovori('250 primljeno')
            elif velika == 'QUIT':
                self._odgovori('221 dovidjenja')
                return
            else:
                self._odgovori('250 OK')


class LazniSmtp(socketserver.ThreadingTCPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, kasnjenje=0):
        super().__init__(('127.0.0.1', 0), _Obrada)
        self.primljeni = []
        self.kasnjenje = kasnjenje
        self._nit = threading.Thread(target=self.serve_forever, daemon=True)

    @property
    def port(self):
        return self.server_address[1]

    def pokreni(self):
        self._nit.start()
        return self

    def zaustavi(self):
        self.shutdown()
        self.server_close()

    def sacekaj(self, broj, timeout=30):
        kraj = time.monotonic() + timeout
        while len(self.primljeni) < broj and time.monotonic() < kraj:
            time.sleep(0.05)
        return len(self.primljeni) >= broj
