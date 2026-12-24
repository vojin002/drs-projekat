import { engineFetch } from './fetch';

export async function fetchAllLocations() {
    const res = await engineFetch('api/lokacije');
    if (res.ok) {
        const body = await res.json();
        return body.lokacije;
    } else {
        // TODO: actually handle erros well
        return [];
    }
}

export async function fetchLocationById(id) {
    const res = await engineFetch(`api/lokacije/${id}`);
    if (res.ok) {
        const body = await res.json();
        return body;
    } else {
        // TODO: actually handle erros well
        return null;
    }
}
