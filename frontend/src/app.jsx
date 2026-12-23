import AdminAccountsPage from './pages/admin/accounts';
import HomePage from './pages/home';
import CreateLocationPage from './pages/locations/create';
import ListLocationsPage from './pages/locations/list';
import LoginPage from './pages/login';
import SignupPage from './pages/signup';
import Router from './router';

export default function App() {
    return (
        <Router
            routes={{
                '/': HomePage,
                '/login/': LoginPage,
                '/signup/': SignupPage,
                '/locations/': ListLocationsPage,
                '/locations/create/': CreateLocationPage,
                '/admin/accounts/': AdminAccountsPage,
            }}
        />
    );
}
