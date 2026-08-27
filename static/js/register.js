(function () {
    if (AuthStore.isLoggedIn()) {
        window.location.href = AuthStore.getRole() === 'AUTHOR' ? '/author/dashboard/' : '/member/dashboard/';
        return;
    }

    const roleSelect = document.getElementById('role');
    const bioGroup = document.getElementById('biography-group');
    const phoneGroup = document.getElementById('phone-group');

    roleSelect.addEventListener('change', () => {
        bioGroup.classList.toggle('hidden', roleSelect.value !== 'AUTHOR');
        phoneGroup.classList.toggle('hidden', roleSelect.value !== 'MEMBER');
    });

    const form = document.getElementById('register-form');
    const btn = document.getElementById('register-btn');
    const errorBox = document.getElementById('form-error');
    const successBox = document.getElementById('form-success');

    form.addEventListener('submit', async (e) => {
        e.preventDefault();
        errorBox.classList.add('hidden');
        successBox.classList.add('hidden');
        btn.disabled = true;
        btn.querySelector('.btn-text').classList.add('hidden');
        btn.querySelector('.spinner').classList.remove('hidden');

        const payload = {
            name: document.getElementById('name').value.trim(),
            email: document.getElementById('email').value.trim(),
            password: document.getElementById('password').value,
            role: roleSelect.value,
            biography: document.getElementById('biography').value.trim(),
            phone: document.getElementById('phone').value.trim(),
        };

        try {
            const response = await fetch(`${API_BASE}/auth/register/`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload),
            });

            if (!response.ok) {
                const message = await parseErrorMessage(response);
                errorBox.textContent = message;
                errorBox.classList.remove('hidden');
                return;
            }

            successBox.textContent = 'Account created! Redirecting to login…';
            successBox.classList.remove('hidden');
            setTimeout(() => { window.location.href = '/login/'; }, 1200);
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
