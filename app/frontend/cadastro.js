// ============================================================
// Configuração
// ============================================================
const API_BASE = "";
const REGISTER_ENDPOINT = `${API_BASE}/register`;
const TOKEN_STORAGE_KEY = "assistente_access_token";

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
const form = document.getElementById("cadastro-form");
const inputNome = document.getElementById("nome");
const inputEmail = document.getElementById("email");
const inputSenha = document.getElementById("senha");
const botaoCadastrar = document.getElementById("cadastrar");
const hint = document.getElementById("hint");

function setHint(texto, comoErro = false, comoSucesso = false) {
  hint.textContent = texto || "";
  hint.classList.toggle("is-error", comoErro);
  hint.classList.toggle("is-success", comoSucesso);
}

// ============================================================
// Envio
// ============================================================
form.addEventListener("submit", async (evento) => {
  evento.preventDefault();
  setHint("");

  if (inputSenha.value.length < 8) {
    setHint("A senha precisa ter no mínimo 8 caracteres.", true);
    return;
  }

  botaoCadastrar.disabled = true;

  try {
    const resposta = await fetch(REGISTER_ENDPOINT, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        nome: inputNome.value.trim(),
        email: inputEmail.value.trim(),
        senha: inputSenha.value,
      }),
    });

    if (!resposta.ok) {
      const detalhe = await resposta.json().catch(() => null);
      const mensagem = mensagemDeErro(resposta.status, detalhe, "concluir o cadastro");
      throw new Error(mensagem);
    }

    const respostaLogin = await fetch(`${API_BASE}/login`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email: inputEmail.value.trim(), senha: inputSenha.value }),
    });

    if (!respostaLogin.ok) {
      setHint("Conta criada! Faça login para entrar…", false, true);
      setTimeout(() => {
        window.location.href = "login.html";
      }, 1200);
      return;
    }

    const dados = await respostaLogin.json();
    localStorage.setItem(TOKEN_STORAGE_KEY, dados.access_token);
    setHint("Conta criada! Entrando…", false, true);
    window.location.replace("index.html");
  } catch (erro) {
    setHint(
      erro.message.includes("Failed to fetch")
        ? "Não foi possível falar com o servidor. Ele está rodando?"
        : erro.message,
      true
    );
    botaoCadastrar.disabled = false;
  }
});
