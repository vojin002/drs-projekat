import { engineFetch } from './fetch';

function locationDataInvalid(locationData) {
    if (!locationData.ribe || locationData.ribe.length === 0) {
        return {
            ribe: 'Morate naznačiti makar jednu vrstu ribe',
        };
    }

    return false;
}

function alignLocationData(data) {
    return {
        ...data,
        geo_duzina: Number(data.geo_duzina),
        geo_sirina: Number(data.geo_sirina),
        preporuceno_trajanje_izleta_u_satima: Number(
            data.preporuceno_trajanje_izleta_u_satima,
        ),
        broj_ribolovaca: Number.parseInt(data.broj_ribolovaca),
    };
}

export async function createLocation(locationData) {
    const locInvalid = locationDataInvalid(locationData);
    if (locInvalid) {
        return { success: false, data: locInvalid };
    }
    const aligned = alignLocationData(locationData);

    console.log(aligned);
    const res = await engineFetch('api/lokacije', {
        method: 'POST',
        body: JSON.stringify(aligned),
    });
    const body = await res.json();
    console.log(body);

    if (res.ok) {
        return { success: true, data: null };
    } else {
        return { success: false, data: body.fields };
    }
}
