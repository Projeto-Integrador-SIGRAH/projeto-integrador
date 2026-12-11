// Dados temporários do fluxo de recuperação.
let resetEmail = "";
let resetToken = "";

function showStep(step) {
    const steps = [
        ["request-header", "request-reset-form"],
        ["validate-header", "validate-code-form"],
        ["new-password-header", "reset-password-form"]
    ];

    steps.forEach((elements, index) => {
        elements.forEach(id => {
            const element = document.getElementById(id);
            if (element) element.classList.toggle("hidden", index !== step);
        });
    });
}

function showError(container, message) {
    container.textContent = message;
    container.classList.remove("hidden");
}

function getErrorMessage(data, fallback) {
    if (typeof data.detail === "string") return data.detail;
    const messages = Object.values(data).flatMap(value =>
        Array.isArray(value) ? value : [value]
    ).filter(value => typeof value === "string");
    return messages.join(" ") || fallback;
}

async function postJson(form, body) {
    const response = await fetch(form.dataset.apiUrl, {
        method: "POST",
        headers: { "Content-Type": "application/json", "Accept": "application/json" },
        body: JSON.stringify(body)
    });
    const data = await response.json();
    if (!response.ok) {
        throw new Error(getErrorMessage(data, "Não foi possível processar sua solicitação."));
    }
    return data;
}

function prepareSubmit(form, errorContainer, loadingLabel) {
    errorContainer.classList.add("hidden");
    errorContainer.textContent = "";
    const button = form.querySelector('button[type="submit"]');
    button.dataset.originalLabel = button.textContent;
    button.textContent = loadingLabel;
    button.disabled = true;
    form.setAttribute("aria-busy", "true");
    return button;
}

function finishSubmit(button) {
    button.textContent = button.dataset.originalLabel;
    button.disabled = false;
    button.closest("form")?.removeAttribute("aria-busy");
}

const requestForm = document.getElementById("request-reset-form");
if (requestForm) {
    requestForm.addEventListener("submit", async event => {
        event.preventDefault();
        const email = document.getElementById("reset-email").value.trim();
        const errors = document.getElementById("request-reset-errors");
        const button = prepareSubmit(requestForm, errors, "Enviando código…");
        try {
            await postJson(requestForm, { email });
            resetEmail = email;
            showStep(1);
            document.querySelector('[name="code_digit"]')?.focus();
        } catch (error) {
            showError(errors, error.message);
        } finally {
            finishSubmit(button);
        }
    });
}

const verifyForm = document.getElementById("validate-code-form");
if (verifyForm) {
    const digitInputs = Array.from(verifyForm.querySelectorAll('[name="code_digit"]'));

    digitInputs.forEach((input, index) => {
        input.addEventListener("input", () => {
            input.value = input.value.replace(/\D/g, "").slice(-1);
            if (input.value && index < digitInputs.length - 1) {
                digitInputs[index + 1].focus();
            }
        });

        input.addEventListener("keydown", event => {
            if (event.key === "Backspace" && !input.value && index > 0) {
                digitInputs[index - 1].focus();
            }
            if (event.key === "ArrowLeft" && index > 0) {
                digitInputs[index - 1].focus();
            }
            if (event.key === "ArrowRight" && index < digitInputs.length - 1) {
                digitInputs[index + 1].focus();
            }
        });

        input.addEventListener("paste", event => {
            const digits = event.clipboardData.getData("text").replace(/\D/g, "").slice(0, digitInputs.length);
            if (!digits) return;
            event.preventDefault();
            digits.split("").forEach((digit, digitIndex) => {
                digitInputs[digitIndex].value = digit;
            });
            digitInputs[Math.min(digits.length, digitInputs.length - 1)].focus();
        });
    });

    verifyForm.addEventListener("submit", async event => {
        event.preventDefault();
        const errors = document.getElementById("verify-reset-errors");
        const button = prepareSubmit(verifyForm, errors, "Verificando…");
        const code = Array.from(verifyForm.querySelectorAll('[name="code_digit"]'))
            .map(input => input.value.trim()).join("");
        try {
            const data = await postJson(verifyForm, { email: resetEmail, code });
            resetToken = data.reset_token;
            showStep(2);
            document.getElementById("password")?.focus();
        } catch (error) {
            showError(errors, error.message);
        } finally {
            finishSubmit(button);
        }
    });
}

const resetForm = document.getElementById("reset-password-form");
if (resetForm) {
    resetForm.addEventListener("submit", async event => {
        event.preventDefault();
        const errors = document.getElementById("reset-password-errors");
        const button = prepareSubmit(resetForm, errors, "Atualizando senha…");
        const password = document.getElementById("password").value;
        const confirmPassword = document.getElementById("confirm-password").value;
        if (password !== confirmPassword) {
            showError(errors, "As senhas não coincidem.");
            finishSubmit(button);
            return;
        }
        try {
            await postJson(resetForm, {
                email: resetEmail,
                reset_token: resetToken,
                password,
                confirm_password: confirmPassword
            });
            const loginUrl = document.querySelector("[data-login-url]")?.dataset.loginUrl;
            window.location.assign(loginUrl || "/user/login/");
        } catch (error) {
            showError(errors, error.message);
        } finally {
            finishSubmit(button);
        }
    });
}
