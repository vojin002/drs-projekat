import { useRef, useState } from 'react';
import { register } from '../lib/auth';
import authClasses from './auth.module.css';

export default function SignupPage() {
    /** @type {RefObject<HTMLFormElement | null>} */
    const formRef = useRef(null);
    const [errors, setErrors] = useState({});
    /** @param {SubmitEvent} event */
    async function handleSubmit(event) {
        event.preventDefault();
        const formData = new FormData(formRef.current);
        const regData = Object.fromEntries(formData.entries());

        const res = await register(regData);
        if (!res.success) {
            setErrors(res.data);
        } else {
            setErrors({});
            window.location.assign("/login");
        }
    }

    return (
        <>
            <h1>Kreiraj nalog</h1>
            <form
                onSubmit={handleSubmit}
                ref={formRef}
                className={authClasses['auth-form']}
            >
                <label>
                    Ime
                    <input
                        type="text"
                        name="name"
                        placeholder="Pera"
                        maxLength={45}
                    />
                </label>
                {errors['name'] && (
                    <p className={authClasses['error']}>{errors['name']}</p>
                )}
                <label>
                    Prezime
                    <input
                        type="text"
                        name="lname"
                        required
                        placeholder="Perić"
                        maxLength={45}
                    />
                </label>
                {errors['lname'] && (
                    <p className={authClasses['error']}>{errors['lname']}</p>
                )}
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
                {errors['email'] && (
                    <p className={authClasses['error']}>{errors['email']}</p>
                )}
                <label>
                    Lozinka
                    <input type="password" minLength={8} name="pass" required />
                </label>
                {errors['pass'] && (
                    <p className={authClasses['error']}>{errors['pass']}</p>
                )}
                <label>
                    Ponovite lozinku
                    <input
                        type="password"
                        minLength={8}
                        name="rpass"
                        required
                    />
                </label>
                {errors['rpass'] && (
                    <p className={authClasses['error']}>{errors['rpass']}</p>
                )}

                <label>
                    Datum rođenja
                    <input type="date" name="dob" required />
                </label>
                {errors['dob'] && (
                    <p className={authClasses['error']}>{errors['dob']}</p>
                )}
                <label>
                    Pol
                    <label>
                        <input
                            type="radio"
                            value="male"
                            name="gender"
                            required
                        />
                        Muško
                    </label>
                    <label>
                        <input
                            type="radio"
                            value="female"
                            name="gender"
                            required
                        />
                        Žensko
                    </label>
                    <label>
                        <input
                            type="radio"
                            value="other"
                            name="gender"
                            required
                        />
                        Drugo
                    </label>
                </label>
                {errors['gender'] && (
                    <p className={authClasses['error']}>{errors['gender']}</p>
                )}
                <label>
                    Država
                    <input
                        type="text"
                        placeholder="Srbija"
                        name="country"
                        required
                        maxLength={45}
                    />
                </label>
                {errors['country'] && (
                    <p className={authClasses['error']}>{errors['country']}</p>
                )}
                <label>
                    Ulica
                    <input
                        type="text"
                        placeholder="Bul. Patrijarha Pavla"
                        name="street"
                        required
                        maxLength={100}
                    />
                </label>
                {errors['street'] && (
                    <p className={authClasses['error']}>{errors['street']}</p>
                )}
                <label>
                    Broj stana
                    <input type="number" min={1} name="streetn" />
                </label>
                {errors['streetn'] && (
                    <p className={authClasses['error']}>{errors['streetn']}</p>
                )}
                <input type="submit" value="Kreiraj" />
            </form>
        </>
    );
}
