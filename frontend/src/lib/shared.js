/** @type {Record<keyof RegisterData, string>} */
export const userDTOMap = {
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

export const userDTOMapRev = Object.fromEntries(
    Object.entries(userDTOMap).map(([key, val]) => [val, key]),
);

export const genderDTOMap = {
    male: 'musko',
    female: 'zensko',
    other: 'nesto_drugo',
};

export const genderDTOMapRev = Object.fromEntries(
    Object.entries(genderDTOMap).map(([key, val]) => [val, key]),
);
