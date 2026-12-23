import { engineFetch } from './fetch';

export async function fetchAllLocations() {
    const res = await engineFetch('api/lokacije');
    if (res.ok) {
        const body = await res.json();
        console.log(body);
        return body.lokacije;
    } else {
        // TODO: actually handle erros well
        return [];
    }
}
