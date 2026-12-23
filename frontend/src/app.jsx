import AdminAccountsPage from './pages/admin/accounts';
import HomePage from './pages/home';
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
                '/admin/accounts': AdminAccountsPage,
            }}
        />
    );
}
