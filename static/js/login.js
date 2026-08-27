(function () {
    if (AuthStore.isLoggedIn()) {
        window.location.href = AuthStore.getRole() === 'AUTHOR' ? '/author/dashboard/' : '/member/dashboard/';
        return;
    }

    const form = document.getElementById('login-form');
    const btn = document.getElementById('login-btn');
    const errorBox = document.getElementById('form-error');

    form.addEventListener('submit', async (e) => {
        e.preventDefault();
        errorBox.classList.add('hidden');
        btn.disabled = true;
        btn.querySelector('.btn-text').classList.add('hidden');
        btn.querySelector('.spinner').classList.remove('hidden');

        const email = document.getElementById('email').value.trim();
        const password = document.getElementById('password').value;

        try {
            const response = await fetch(`${API_BASE}/auth/login/`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ email, password }),
            });

            if (!response.ok) {
                const message = await parseErrorMessage(response);
                errorBox.textContent = message || 'Invalid email or password.';
                errorBox.classList.remove('hidden');
                return;
            }

            const data = await response.json();
            AuthStore.save({
                access: data.access,
                refresh: data.refresh,
                role: data.role,
                name: data.name || data.email,
                profileId: data.author_id || data.member_id,
            });

            window.location.href = data.role === 'AUTHOR' ? '/author/dashboard/' : '/member/dashboard/';
        } catch (err) {
            errorBox.textContent = 'Unable to reach the server. Please try again.';
            errorBox.classList.remove('hidden');
        } finally {
            btn.disabled = false;
            btn.querySelector('.btn-text').classList.remove('hidden');
            btn.querySelector('.spinner').classList.add('hidden');
        }
    });
})();
