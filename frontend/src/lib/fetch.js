/**
 * @param {string} url
 * @param {RequestInit} init
 * */
export async function engineFetch(url, init) {
    const headers = { 'content-type': 'application/json', ...init.headers };
    const options = { ...init, headers };
    return fetch(`http://localhost:3000/${url}`, options);
}
