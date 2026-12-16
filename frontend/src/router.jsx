/**
 * Router maps routes to react elements. Passes params and searchParams object
 * to the element (WIP).
 *
 * Each route path should end with '/' char. For example '/signup' is bad,
 * '/signup/' is good.
 *
 * @param {Object} props
 * @param {{[path: string]: JSX.Element}} props.routes
 * */
export default function Router({ routes }) {
    let path = window.location.pathname;
    if (path[path.length - 1] !== '/') {
        path += '/';
    }

    // const search = window.location.search;

    const TargetEl = routes[path];

    if (!TargetEl) {
        return <>404: not found</>;
    }

    return <TargetEl />;
}
