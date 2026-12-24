import { useEffect, useState } from 'react';
import { fetchAllLocations, removeLocationById } from '../../lib/locations';

export default function ListLocationsPage() {
    const user = JSON.parse(sessionStorage.getItem('user'));
    const [locations, setLocations] = useState([]);
    useEffect(() => {
        fetchAllLocations().then((l) => {
            console.log(l);
            setLocations(l);
        });
    }, []);

    async function handleRemove(location) {
        const want = confirm(
            `Da li ste sigurni da želite da obrišete lokaciju "${location.naziv}"?`,
        );
        if (!want) return;

        const res = await removeLocationById(location.id);
        alert(res.msg);

        if (res.success) {
            setLocations((old) => old.filter((l) => l.id !== location.id));
        }
    }

    return (
        <>
            <h1>Dostupne lokacije</h1>
            <table>
                <thead>
                    <tr>
                        <th>Naziv</th>
                        <th>Geografska širina</th>
                        <th>Geografska dužina</th>
                        <th>Oprema i mamci</th>
                        <th>Dostupne akcije</th>
                    </tr>
                </thead>
                <tbody>
                    {locations.map((l) => (
                        <tr key={l.id}>
                            <td>{l.naziv}</td>
                            <td>{l.geo_sirina}</td>
                            <td>{l.geo_duzina}</td>
                            <td>{l.oprema_i_mamci}</td>
                            <td>
                                {user.id === l.id_korisnika_objave && (
                                    <button>izmeni</button>
                                )}{' '}
                                {user.id === l.id_korisnika_objave && (
                                    <button onClick={() => handleRemove(l)}>
                                        obriši
                                    </button>
                                )}{' '}
                                <a href={`/locations/${l.id}`}>detalji</a>
                            </td>
                        </tr>
                    ))}
                </tbody>
            </table>
        </>
    );
}
