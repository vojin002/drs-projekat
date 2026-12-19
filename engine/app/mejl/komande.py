import click
from flask import current_app
from flask.cli import with_appcontext

from .radnik import KOD_NEUSPESNIH
from .servis import posalji_mejl, zaustavi_radnika

CEKANJE_SEKUNDI = 90


@click.command('test-mejl')
@click.argument('adresa')
@with_appcontext
def test_mejl(adresa):
    """Šalje probni mejl na ADRESU istim putem kao aplikacija (zaseban proces, SMTP iz .env)."""
    if current_app.config.get('MAIL_SUPPRESS_SEND'):
        raise click.ClickException('Slanje mejlova je isključeno (MAIL_SUPPRESS_SEND).')

    predat = posalji_mejl(
        adresa,
        'Probni mejl – platforma za ribolov',
        'Ovo je probni mejl sa platforme za razmenu ribolovnih lokacija.\n'
        'Ako ga vidiš, slanje mejlova radi.',
    )
    if not predat:
        raise click.ClickException('Mejl nije predat procesu za slanje; razlog je u logu iznad.')

    click.echo(f'Mejl za {adresa} je predat procesu za slanje, čekam da završi...')
    kod = zaustavi_radnika(timeout=CEKANJE_SEKUNDI)
    if kod == 0:
        click.echo('Server je primio mejl. Proveri inbox (i Spam).')
    elif kod == KOD_NEUSPESNIH:
        raise click.ClickException('Mejl nije poslat; razlog je u logu procesa iznad.')
    else:
        raise click.ClickException(f'Proces za slanje je završio neočekivano (izlazni kod {kod}).')
