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
 */

import { engineFetch } from './fetch';

/** @type {Record<keyof RegisterData, string>} */
const registerDTOMap = {
    name: 'ime',
    lname: 'prezime',
    email: 'email',
    dob: 'datum_rodjenja',
    gender: 'pol',
    country: 'drzava',
    street: 'ulica',
    streetn: 'broj',
    pass: 'lozinka',
};

/** @param {RegisterData} data */
function regDataInvalid(data) {
    // TODO: add validation here
    if (data.pass !== data.rpass) {
        return 'Lozinka i ponovljena lozinka se razlikuju';
    }

    return false;
}

/** @param {RegisterData} data */
export async function register(data) {
    const dataInvalid = regDataInvalid(data);
    if (dataInvalid) {
        // TODO: prob just return the err string
    }

    dtoEntries = Object.entries(data)
        .map(([key, val]) => [registerDTOMap[key], val])
        .filter(([key, _]) => !!key);

    const registerDto = Object.fromEntries(dtoEntries);

    const res = await engineFetch('api/auth/registracija', {
        method: 'POST',
    });

    if (res.ok) {
        console.log(await res.json());
        return;
    } else {
        console.log(await res.text());
    }
}
