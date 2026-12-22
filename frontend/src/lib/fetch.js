/**
 * @param {string} url
 * @param {RequestInit} init
 * */
export async function engineFetch(url, init) {
    const headers = { 'content-type': 'application/json', ...init.headers };
    const options = { ...init, headers };

    const host = import.meta.env.VITE_ENGINE_HOST ?? 'localhost';
    const port = import.meta.env.VITE_ENGINE_PORT ?? '5000';

    return fetch(`http://${host}:${port}/${url}`, options);
}
