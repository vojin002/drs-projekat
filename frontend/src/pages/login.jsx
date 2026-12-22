import { useRef, useState } from 'react';
import authClasses from './auth.module.css';
import { login } from '../lib/auth';

export default function LoginPage() {
    /** @type {RefObject<HTMLFormElement | null>} */
    const formRef = useRef(null);
    const [error, setError] = useState(null);
    async function handleSubmit(event) {
        event.preventDefault();
        const formData = new FormData(formRef.current);
        const loginData = Object.fromEntries(formData.entries());

        const res = await login(loginData);
        if (!res.success) {
            setError(res.data.error);
        } else {
            sessionStorage.setItem('access_token', res.data['access_token']);
            sessionStorage.setItem('user', JSON.stringify(res.data['user']));
            alert('Uspešno ste se prijavili');
            window.location.assign('/');
        }
    }

    return (
        <>
            <h1>Prijavi se</h1>
            <form
                onSubmit={handleSubmit}
                ref={formRef}
                className={authClasses['auth-form']}
            >
                <label>
                    Email
                    <input
                        type="email"
                        name="email"
                        placeholder="petar@gmail.com"
                        required
                        maxLength={100}
                    />
                </label>
                <label>
                    Lozinka
                    <input type="password" minLength={8} name="pass" required />
                </label>
                <input type="submit" value="Prijavi se" />
                {error && <p className={authClasses['error']}>{error}</p>}
            </form>
        </>
    );
}
