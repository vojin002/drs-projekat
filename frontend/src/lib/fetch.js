/**
 * @param {string} url
 * @param {RequestInit} init
 * */
export async function engineFetch(url, init) {
    const token = sessionStorage.getItem('access_token');
    const h = [['content-type', 'application/json']];

    if (token) {
        h.push(['authorization', `Bearer ${token}`]);
    }

    if (init && init.headers) {
        h.push(...Object.entries(init.headers));
    }

    const options = { ...init, headers: Object.fromEntries(h) };

    const host = import.meta.env.VITE_ENGINE_HOST ?? 'localhost';
    const port = import.meta.env.VITE_ENGINE_PORT ?? '5000';

    return fetch(`http://${host}:${port}/${url}`, options);
}
