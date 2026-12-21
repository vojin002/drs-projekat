import { useRef } from 'react';
import authClasses from './auth.module.css';

export default function SignupPage() {
    /** @type {RefObject<HTMLFormElement | null>} */
    const formRef = useRef(null);
    /** @param {SubmitEvent} event */
    function handleSubmit(event) {
        event.preventDefault();
        const formData = new FormData(formRef.current);
        console.log(Array.from(formData.entries()));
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
                    <input type="text" name="name" placeholder="Pera" />
                </label>
                <label>
                    Prezime
                    <input type="text" name="lname" placeholder="Perić" />
                </label>
                <label>
                    Email
                    <input
                        type="email"
                        name="email"
                        placeholder="petar@gmail.com"
                    />
                </label>
                <label>
                    Lozinka
                    <input type="password" name="pass" />
                </label>
                <label>
                    Ponovite lozinku
                    <input type="password" name="rpass" />
                </label>

                <label>
                    Datum rođenja
                    <input type="date" name="dob" />
                </label>
                <label>
                    Pol
                    <label>
                        <input type="radio" value="male" name="gender" />M
                    </label>
                    <label>
                        <input type="radio" value="female" name="gender" />Ž
                    </label>
                </label>
                <label>
                    Država
                    <input type="text" placeholder="Srbija" name="country" />
                </label>
                <label>
                    Ulica
                    <input
                        type="text"
                        placeholder="Bul. Patrijarha Pavla"
                        name="street"
                    />
                </label>
                <label>
                    Broj stana
                    <input type="number" min={1} name="streetn" />
                </label>
                <input type="submit" value="Kreiraj" />
            </form>
        </>
    );
}
