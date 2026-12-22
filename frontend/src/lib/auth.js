/**
 * @typedef {Object} RegisterData
 * @property {string} name
 * @property {string} lname
 * @property {string} email
 * @property {string} pass
 * @property {string} rpass
 * @property {string} dob
 * @property {string} gender
 * @property {string} country
 * @property {string} street
 * @property {string} streetn
 *
 * @typedef {Object} LoginData
 * @property {string} email
 * @property {string} pass
 */

import { engineFetch } from './fetch';

/** @type {Record<keyof RegisterData, string>} */
const userDTOMap = {
    id: 'id',
    name: 'ime',
    lname: 'prezime',
    email: 'email',
    dob: 'datum_rodjenja',
    gender: 'pol',
    country: 'drzava',
    street: 'ulica',
    streetn: 'broj',
    pass: 'lozinka',
    role: 'uloga',
    profileUrl: 'profilna_slika_url',
};

const userDTOMapRev = Object.fromEntries(
    Object.entries(userDTOMap).map(([key, val]) => [val, key]),
);

const genderDTOMap = {
    male: 'musko',
    female: 'zensko',
    other: 'nesto_drugo',
};

const genderDTOMapRev = Object.fromEntries(
    Object.entries(genderDTOMap).map(([key, val]) => [val, key]),
);

/** @param {RegisterData} data */
function regDataInvalid(data) {
    // TODO: add validation here
    if (data.pass !== data.rpass) {
        return { pass: 'Lozinka i ponovljena lozinka se razlikuju' };
    }

    return false;
}

function alignRegData(data) {
    return { ...data, gender: genderDTOMap[data.gender] };
}

/** @param {RegisterData} data */
export async function register(data) {
    const dataInvalid = regDataInvalid(data);
    if (dataInvalid) {
        return { success: false, data: dataInvalid };
    }

    const aligned = alignRegData(data);

    const dtoEntries = Object.entries(aligned)
        .map(([key, val]) => [userDTOMap[key], val])
        .filter(([key, _]) => !!key);

    const registerDto = Object.fromEntries(dtoEntries);

    const res = await engineFetch('api/auth/registracija', {
        method: 'POST',
        body: JSON.stringify(registerDto),
    });

    if (res.ok) {
        const user = await res.json();
        return { success: true, data: user };
    } else {
        const body = await res.json();
        const alignedDtoEntries = Object.entries(body.fields ?? {}).map(
            ([key, val]) => [userDTOMapRev[key], val],
        );
        const alignedDto = Object.fromEntries(alignedDtoEntries);

        return { success: false, data: alignedDto };
    }
}

/** @param {LoginData} data */
export async function login(data) {
    const dtoEntries = Object.entries(data)
        .map(([key, val]) => [userDTOMap[key], val])
        .filter(([key, _val]) => !!key);
    const loginDto = Object.fromEntries(dtoEntries);
    const res = await engineFetch('api/auth/prijava', {
        method: 'POST',
        body: JSON.stringify(loginDto),
    });

    let body;
    if (res.ok) {
        body = await res.json();
        const alignedDtoEntries = Object.entries(body.korisnik).map(
            ([key, val]) => [userDTOMapRev[key], val],
        );
        const alignedDto = Object.fromEntries(alignedDtoEntries);
        if (alignedDto.gender) {
            alignedDto.gender = genderDTOMapRev[alignedDto.gender];
        }

        return {
            success: true,
            data: {
                ['access_token']: body['access_token'],
                user: alignedDto,
            },
        };
    } else {
        body = await res.json();
        return { success: false, data: body };
    }
}
