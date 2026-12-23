import { engineFetch } from './fetch';
import { userDTOMapRev } from './shared';

function alignUserDto(user) {
    return Object.fromEntries(
        Object.entries(user).map(([key, val]) => [userDTOMapRev[key], val]),
    );
}

export async function fetchAllUsers() {
    const res = await engineFetch('api/korisnici');
    if (res.ok) {
        const body = await res.json();
        const users = body.korisnici.map(alignUserDto);
        return users;
    } else {
        // TODO: actually handle erros well
        return [];
    }
}
