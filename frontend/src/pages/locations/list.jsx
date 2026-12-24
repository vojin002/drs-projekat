import { useEffect, useState } from 'react';
import { fetchAllLocations } from '../../lib/locations';

export default function ListLocationsPage() {
    const [locations, setLocations] = useState([]);
    useEffect(() => {
        fetchAllLocations().then((l) => setLocations(l));
    }, []);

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
                                <a href={`/locations/${l.id}`}>Detalji</a>
                            </td>
                        </tr>
                    ))}
                </tbody>
            </table>
        </>
    );
}
