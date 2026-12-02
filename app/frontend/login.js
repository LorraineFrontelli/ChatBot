// ============================================================
// Configuração
// ============================================================
const API_BASE = "";
const LOGIN_ENDPOINT = `${API_BASE}/login`;
const TOKEN_STORAGE_KEY = "assistente_access_token";

// Já logado? Não faz sentido ficar na tela de login.
const tokenSalvo = localStorage.getItem(TOKEN_STORAGE_KEY);
if (tokenSalvo) {
  fetch("/me", { headers: { Authorization: `Bearer ${tokenSalvo}` } })
    .then((r) => {
      if (r.ok) window.location.replace("index.html");
      else localStorage.removeItem(TOKEN_STORAGE_KEY);
    })
    .catch(() => {});
}

// ============================================================
// Elementos
// ============================================================
const form = document.getElementById("login-form");
const inputEmail = document.getElementById("email");
const inputSenha = document.getElementById("senha");
const botaoEntrar = document.getElementById("entrar");
const hint = document.getElementById("hint");

function setHint(texto, comoErro = false) {
  hint.textContent = texto || "";
  hint.classList.toggle("is-error", comoErro);
}

// ============================================================
// Envio
// ============================================================
form.addEventListener("submit", async (evento) => {
  evento.preventDefault();
  setHint("");
  botaoEntrar.disabled = true;

  try {
    const resposta = await fetch(LOGIN_ENDPOINT, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        email: inputEmail.value.trim(),
        senha: inputSenha.value,
      }),
    });

    if (!resposta.ok) {
      const detalhe = await resposta.json().catch(() => null);
      throw new Error(mensagemDeErro(resposta.status, detalhe, "entrar"));
    }

    const dados = await resposta.json();
    localStorage.setItem(TOKEN_STORAGE_KEY, dados.access_token);
    window.location.href = "index.html";
  } catch (erro) {
    setHint(
      erro.message.includes("Failed to fetch")
        ? "Não foi possível falar com o servidor. Ele está rodando?"
        : erro.message,
      true
    );
    botaoEntrar.disabled = false;
  }
});
