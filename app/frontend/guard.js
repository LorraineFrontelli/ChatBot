(function () {
  const TOKEN_STORAGE_KEY = "assistente_access_token";
  const token = localStorage.getItem(TOKEN_STORAGE_KEY);
  if (!token) {
    window.location.replace("login.html");
    return;
  }
  const raiz = document.documentElement;
  raiz.style.visibility = "hidden";
  fetch("/me", { headers: { Authorization: `Bearer ${token}` } })
    .then((resposta) => {
      if (resposta.status === 401) {
        localStorage.removeItem(TOKEN_STORAGE_KEY);
        window.location.replace("login.html");
        return;
      }
      raiz.style.visibility = "";
    })
    .catch(() => {
      raiz.style.visibility = "";
    });
})();

document.addEventListener("DOMContentLoaded", () => {
  const sair = document.getElementById("sair-conta");
  if (sair) {
    sair.addEventListener("click", () => {
      localStorage.removeItem("assistente_access_token");
    });
  }
});

window.addEventListener("pageshow", (evento) => {
  if (evento.persisted && !localStorage.getItem("assistente_access_token")) {
    window.location.replace("login.html");
  }
});

window.addEventListener("storage", (evento) => {
  if (evento.key === "assistente_access_token" && !evento.newValue) {
    window.location.replace("login.html");
  }
});
