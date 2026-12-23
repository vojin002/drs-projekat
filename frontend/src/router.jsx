/**
 * @param {{[path: string]: JSX.Element}} routes
 * @returns {{regex: RegExp, element: JSX.Element, paramKeys: string[]}[]}
 * */
function parseRoutes(routes) {
    const paramRegex = /:(\w+)\//g;
    const ret = [];
    Object.keys(routes).forEach((path) => {
        const matches = path.match(paramRegex);

        let reStr = path;
        const paramKeys = [];
        matches?.forEach((match) => {
            reStr = reStr.replace(match, '(\\w+)\\/');
            paramKeys.push(match.slice(1, -1));
        });

        const regex = new RegExp(reStr);
        ret.push({ regex, element: routes[path], paramKeys });
    });

    return ret;
}

/**
 * Router maps routes to react elements. Passes params and searchParams object
 * to the element.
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

    const parsed = parseRoutes(routes);
    const route = parsed.reverse().find((el) => el.regex.test(path));
    if (!route) {
        return <>404: not found</>;
    }

    const params = path
        .match(route.regex)
        .slice(1)
        .map((match, ind) => [route.paramKeys[ind], match]);

    const search = new URLSearchParams(window.location.search);

    return (
        <route.element
            searchParams={Object.fromEntries(search.entries())}
            params={Object.fromEntries(params)}
        />
    );
}
