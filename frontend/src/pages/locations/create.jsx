import { useEffect, useRef, useState } from 'react';
import authClasses from '../auth.module.css';
import { createLocation } from '../../lib/owner';
import { fetchAllFish, fetchAllLabels } from '../../lib/cipher';

export default function CreateLocationPage() {
    const user = JSON.parse(sessionStorage.getItem('user'));
    if (!user || !['admin', 'autor'].includes(user?.role)) {
        window.location.assign('/');
    }

    /** @type {RefObject<HTMLFormElement | null>} */
    const formRef = useRef(null);
    const [errors, setErrors] = useState({});
    const [fish, setFish] = useState([]);
    const [labels, setLabels] = useState([]);

    useEffect(() => {
        fetchAllFish().then((f) => setFish(f));
        fetchAllLabels().then((l) => setLabels(l));
    }, []);

    /** @param {SubmitEvent} event */
    async function handleSubmit(event) {
        event.preventDefault();
        const formData = new FormData(formRef.current);
        const ribe = formData.getAll('ribe').map(Number);
        const oznake = formData.getAll('oznake').map(Number);
        const locationData = Object.fromEntries(formData.entries());
        locationData.ribe = ribe;
        locationData.oznake = oznake;
        const res = await createLocation(locationData);
        if (!res.success) {
            setErrors(res.data);
        } else {
            alert('Usešno ste uneli novu lokaciju');
            window.location.assign('/locations/');
        }
    }

    return (
        <>
            <h1>Unesi novu lokaciju</h1>
            <form
                onSubmit={handleSubmit}
                ref={formRef}
                className={authClasses['auth-form']}
            >
                <label>
                    Naziv
                    <input
                        type="text"
                        name="naziv"
                        placeholder="Dunav kod Banatske Palanke"
                        maxLength={100}
                        required
                    />
                </label>
                {errors['naziv'] && (
                    <p className={authClasses['error']}>{errors['naziv']}</p>
                )}
                <label>
                    Geografska širina
                    <input
                        type="number"
                        step="0.001"
                        name="geo_sirina"
                        min={-90}
                        max={90}
                        required
                    />
                </label>
                {errors['geo_sirina'] && (
                    <p className={authClasses['error']}>
                        {errors['geo_sirina']}
                    </p>
                )}
                <label>
                    Geografska dužina
                    <input
                        type="number"
                        step="0.001"
                        name="geo_duzina"
                        min={-180}
                        max={180}
                        required
                    />
                </label>
                {errors['geo_duzina'] && (
                    <p className={authClasses['error']}>
                        {errors['geo_duzina']}
                    </p>
                )}
                <label>
                    Tip vode
                    <select name="tip_vode" required>
                        <option value="reka">Reka</option>
                        <option value="jezero">Jezero</option>
                        <option value="more">More</option>
                        <option value="kanal">Kanal</option>
                        <option value="sljuncara">Šljunčara</option>
                    </select>
                </label>
                {errors['tip_vode'] && (
                    <p className={authClasses['error']}>{errors['tip_vode']}</p>
                )}
                <label>
                    Preporučena sezona
                    <select name="preporucena_sezona" required>
                        <option value="prolece">Proleće</option>
                        <option value="leto">Leto</option>
                        <option value="jesen">Jesen</option>
                        <option value="zima">Zima</option>
                        <option value="cela_godina">Cela godina</option>
                    </select>
                </label>
                {errors['preporucena_sezona'] && (
                    <p className={authClasses['error']}>
                        {errors['preporucena_sezona']}
                    </p>
                )}
                <label>
                    Doba dana
                    <select name="doba_dana" required>
                        <option value="jutro">Jutro</option>
                        <option value="dan">Dan</option>
                        <option value="vece">Veče</option>
                        <option value="noc">Noć</option>
                    </select>
                </label>
                {errors['doba_dana'] && (
                    <p className={authClasses['error']}>
                        {errors['doba_dana']}
                    </p>
                )}
                <label>
                    Težina ribolova
                    <select name="tezina_ribolova" required>
                        <option value="pocetnik">Početnik</option>
                        <option value="srednji">Srednji</option>
                        <option value="napredni">Napredni</option>
                    </select>
                </label>
                {errors['tezina_ribolova'] && (
                    <p className={authClasses['error']}>
                        {errors['tezina_ribolova']}
                    </p>
                )}
                <label>
                    Preporučeno trajanje izleta u satima
                    <input
                        name="preporuceno_trajanje_izleta_u_satima"
                        type="number"
                        max={720}
                        min={0}
                        required
                    />
                </label>
                {errors['preporuceno_trajanje_izleta_u_satima'] && (
                    <p className={authClasses['error']}>
                        {errors['preporuceno_trajanje_izleta_u_satima']}
                    </p>
                )}
                <label>
                    Broj ribolovaca
                    <input
                        name="broj_ribolovaca"
                        type="number"
                        max={100}
                        min={0}
                        required
                    />
                </label>
                {errors['broj_ribolovaca'] && (
                    <p className={authClasses['error']}>
                        {errors['broj_ribolovaca']}
                    </p>
                )}
                <label>
                    Oprema i mamci
                    <textarea name="oprema_i_mamci" maxLength={5000} required />
                </label>
                {errors['oprema_i_mamci'] && (
                    <p className={authClasses['error']}>
                        {errors['oprema_i_mamci']}
                    </p>
                )}
                <label>
                    Koraci tehnika
                    <textarea name="koraci_tehnika" maxLength={5000} />
                </label>
                {errors['koraci_tehnika'] && (
                    <p className={authClasses['error']}>
                        {errors['koraci_tehnika']}
                    </p>
                )}
                <label>
                    Ribe
                    {fish.map((f) => (
                        <span key={f.id}>
                            <input type="checkbox" value={f.id} name="ribe" />
                            {f.vrsta}
                        </span>
                    ))}
                </label>
                {errors['ribe'] && (
                    <p className={authClasses['error']}>{errors['ribe']}</p>
                )}
                <label>
                    Oznake
                    {labels.map((l) => (
                        <span key={l.id}>
                            <input type="checkbox" value={l.id} name="oznake" />
                            {l.vrsta}
                        </span>
                    ))}
                </label>
                {errors['oznake'] && (
                    <p className={authClasses['error']}>{errors['oznake']}</p>
                )}
                <input type="submit" value="Kreiraj" />
            </form>
        </>
    );
}
