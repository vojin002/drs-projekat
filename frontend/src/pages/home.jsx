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
            <a href="/login">Uloguj se</a>
            <br />
            <a href="/signup">Kreiraj nalog</a>
            <br />
            {user && <a href="/options/">Opcije</a>}
            <br />
            {user && (
                <a href="/" onClick={handleLogout}>
                    Izlogujte se
                </a>
            )}
        </>
    );
}
