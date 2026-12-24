import { useEffect, useState } from 'react';
import { fetchLocationById } from '../../lib/locations';

function isNum(num) {
    return !isNaN(parseFloat(num));
}

export default function LocationsDetailsPage({ params }) {
    if (!params.id) {
        window.location.assign('/locations/');
        return;
    }

    const [location, setLocation] = useState(null);

    useEffect(() => {
        fetchLocationById(params.id).then((res) => setLocation(res));
    }, []);

    return (
        <>
            <h1>{location?.naziv ?? 'Detalji'}</h1>
            {location?.datum_objavljivanja && (
                <p>
                    Objavljeno:{' '}
                    {new Date(location.datum_objavljivanja).toLocaleString()}
                </p>
            )}
            {isNum(location?.broj_ocena) && (
                <p>Broj ocena: {location?.broj_ocena}</p>
            )}
            {isNum(location?.prosecna_ocena) && (
                <p>Prosečna ocena: {location?.prosecna_ocena}</p>
            )}
            {isNum(location?.broj_omiljenih) && (
                <p>Broj omiljenih: {location.broj_omiljenih}</p>
            )}
            {location?.ribe && (
                <>
                    <p>Ribe: </p>
                    <ul>
                        {location.ribe.map((r) => (
                            <li key={r.id}>{r.vrsta}</li>
                        ))}
                    </ul>
                </>
            )}
            {isNum(location?.broj_ribolovaca) && (
                <p>Broj ribolovaca: {location.broj_ribolovaca}</p>
            )}
            {location?.doba_dana && <p>Doba dana: {location.doba_dana}</p>}
            {location?.oprema_i_mamci && (
                <p>Oprema i mamci: {location.oprema_i_mamci}</p>
            )}
            {location?.oznake && (
                <>
                    <p>Oznake: </p>
                    <ul>
                        {location.oznake.map((o) => (
                            <li key={o.id}>{o.vrsta}</li>
                        ))}
                    </ul>
                </>
            )}
            {location?.preporucena_sezona && (
                <p>Preporučena sezona: {location.preporucena_sezona}</p>
            )}
            {isNum(location?.preporuceno_trajanje_izleta_u_satima) && (
                <p>
                    Preporučeno trajanje izleta:{' '}
                    {location.preporuceno_trajanje_izleta_u_satima}h
                </p>
            )}
        </>
    );
}
