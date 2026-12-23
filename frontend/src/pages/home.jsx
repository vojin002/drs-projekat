export default function HomePage() {
    const user = JSON.parse(sessionStorage.getItem('user'));

    function handleLogout(event) {
        if (!user) return;
        event.preventDefault();
        sessionStorage.removeItem('user');
        sessionStorage.removeItem('access_token');
        window.location.reload();
    }

    return (
        <>
            <h1>Platforma za pecanje</h1>

            {user && <p>Dobrodošli, {user.name}</p>}
            {!user && <p>Dobrodošli</p>}

            <h2>Navigacija</h2>
            {user?.role === 'admin' && (
                <a href="/admin/accounts">Upravljajte nalozima</a>
            )}
            <br />
            {user && <a href="/locations">Pregled dostupnih lokacija</a>}
            <br />
            {user?.role && ['autor', 'admin'].includes(user.role) && (
                <a href="/locations/create">Unesite novu lokaciju</a>
            )}
            <br />
            {!user && <a href="/login">Ulogujte se</a>}
            <br />
            <a href="/signup">Kreirajte nalog</a>
            <br />
            {user && (
                <a href="/" onClick={handleLogout}>
                    Izlogujte se
                </a>
            )}
            <br />
            {/*user && <a href="/options/">Opcije</a>*/}
            <br />
        </>
    );
}
