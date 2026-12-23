import { useEffect, useState } from 'react';
import { fetchAllUsers } from '../../lib/admin';

export default function AdminAccountsPage() {
    const user = JSON.parse(sessionStorage.getItem('user'));
    if (!user || user.role !== 'admin') {
        window.location.assign('/');
    }

    const [users, setUsers] = useState([]);

    useEffect(() => {
        fetchAllUsers().then(setUsers);
    }, []);

    return (
        <>
            <h1>Upravljanje nalozima</h1>
            <table>
                <thead>
                    <tr>
                        <th>Ime</th>
                        <th>Prezime</th>
                        <th>Zemlja</th>
                        <th>Uloga</th>
                    </tr>
                </thead>
                <tbody>
                    {users.map((user) => (
                        <tr key={user.id}>
                            <td>{user.name}</td>
                            <td>{user.lname}</td>
                            <td>{user.country}</td>
                            <td>{user.role}</td>
                        </tr>
                    ))}
                </tbody>
            </table>
            {users.length === 0 && <p>Nema korisnika</p>}
        </>
    );
}
