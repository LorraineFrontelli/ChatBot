const NOMES_DOS_CAMPOS = { nome: "Nome", email: "E-mail", senha: "Senha", pergunta: "Mensagem", session_id: "Sessão" };

function mensagemDoCampo(erro) {
  const campo = NOMES_DOS_CAMPOS[erro.loc?.[erro.loc.length - 1]] || "Campo";
  const limite = erro.ctx?.max_length ?? erro.ctx?.min_length;
  if (erro.type === "string_too_long") return `${campo}: passa do limite de ${limite} caracteres.`;
  if (erro.type === "string_too_short") return `${campo}: precisa ter pelo menos ${limite} caracteres.`;
  if (erro.type === "missing") return `${campo}: é obrigatório.`;
  if (erro.type === "value_error" && erro.loc?.includes("email")) return "E-mail: formato inválido.";
  return `${campo}: ${String(erro.msg || "valor inválido").replace(/^Value error, /, "")}`;
}

function mensagemDeErro(status, detalhe, acao) {
  if (status === 422 && Array.isArray(detalhe?.detail)) {
    return detalhe.detail.map(mensagemDoCampo).join(" ");
  }
  if (typeof detalhe?.detail === "string" && detalhe.detail) {
    if (status === 429) return "Muitas tentativas seguidas. Aguarde um minuto e tente de novo.";
    return detalhe.detail;
  }
  if (status >= 500) return `Erro no servidor ao ${acao}. Veja o terminal onde o servidor está rodando.`;
  return `Não foi possível ${acao} (erro ${status}).`;
}
