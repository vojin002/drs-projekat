import { engineFetch } from './fetch';

export async function fetchAllFish() {
    const res = await engineFetch('api/ribe');
    if (res.ok) {
        const body = await res.json();
        return body;
    } else {
        // TODO: actually handle erros well
        return [];
    }
}

export async function fetchAllLabels() {
    const res = await engineFetch('api/oznake');
    if (res.ok) {
        const body = await res.json();
        return body;
    } else {
        // TODO: actually handle erros well
        return [];
    }
}
