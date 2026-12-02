    // /monitor exige login, como o /chat: sem token vai pro login, e um 401
    // (token expirado) faz o mesmo.
    const TOKEN_STORAGE_KEY = "assistente_access_token";
    const accessToken = localStorage.getItem(TOKEN_STORAGE_KEY);
    if (!accessToken) {
      window.location.href = "login.html";
    }

    const API_BASE = window.location.protocol === "file:" ? "http://localhost:8000" : "";

    const numerosSre = document.getElementById("numeros-sre");
    const numerosIa = document.getElementById("numeros-ia");
    const aviso = document.getElementById("aviso");
    const ponto = document.getElementById("ponto");
    const atualizado = document.getElementById("atualizado");

    // session_id, rota e modelo entram em innerHTML e podem vir de texto
    // controlado pelo usuário: escapar antes de montar a tabela.
    function esc(valor) {
      return String(valor ?? "").replace(/[&<>"']/g, (c) => ({
        "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
      }[c]));
    }

    function ms(valor) {
      if (valor >= 1000) {
        return (valor / 1000).toLocaleString("pt-BR", { maximumFractionDigits: 1 }) + " s";
      }
      return Math.round(valor).toLocaleString("pt-BR") + " ms";
    }

    function usd(valor) {
      return valor.toLocaleString("pt-BR", { style: "currency", currency: "USD", minimumFractionDigits: 4, maximumFractionDigits: 6 });
    }

    function inteiro(valor) {
      return Number(valor || 0).toLocaleString("pt-BR");
    }

    function pct(valor) {
      return (valor * 100).toLocaleString("pt-BR", { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + "%";
    }

    function duracao(segundos) {
      const minutos = Math.floor(segundos / 60);
      const resto = segundos % 60;
      if (minutos <= 0) return resto + "s";
      return minutos + "min " + resto + "s";
    }

    function card(rotulo, valor, nota, pequeno) {
      return `<article class="card"><div class="rotulo">${rotulo}</div><div class="valor${pequeno ? " pequeno" : ""}">${esc(valor)}</div>${nota ? `<div class="nota">${nota}</div>` : ""}</article>`;
    }

    // `celula.texto` já chega escapado (ou é HTML nosso, como a tag de status).
    function tabela(colunas, linhas, vazio) {
      if (!linhas.length) return `<p class="vazio">${vazio}</p>`;
      const cabeca = colunas.map((c) => `<th>${c}</th>`).join("");
      const corpo = linhas.map((linha) => `<tr>${linha.map((celula) => `<td class="${celula.classe || ""}">${celula.texto}</td>`).join("")}</tr>`).join("");
      return `<table><thead><tr>${cabeca}</tr></thead><tbody>${corpo}</tbody></table>`;
    }

    function tagStatus(status) {
      const seguro = ["ok", "erro", "bloqueado"].includes(status) ? status : "erro";
      return `<span class="tag ${seguro}">${seguro}</span>`;
    }

    function desenharLinha(canvas, pontos, cor, limite) {
      const ctx = canvas.getContext("2d");
      const dpr = window.devicePixelRatio || 1;
      const largura = canvas.clientWidth || 320;
      const altura = canvas.clientHeight || 180;
      canvas.width = Math.floor(largura * dpr);
      canvas.height = Math.floor(altura * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, largura, altura);

      if (!pontos.length) {
        ctx.fillStyle = "#4c5866";
        ctx.font = "13px Inter, sans-serif";
        ctx.fillText("sem turnos ainda", 12, altura / 2);
        return;
      }

      const valores = pontos.map((p) => p.valor);
      let min = Math.min(...valores, 0);
      let max = Math.max(...valores);
      if (limite != null) max = Math.max(max, limite);
      const folga = Math.max((max - min) * 0.08, max * 0.05);
      max = max + folga;
      if (max === min) max = min + 1;
      const span = max - min || 1;
      const pad = { l: 48, r: 12, t: 14, b: 26 };
      const xDe = (i) => pad.l + (pontos.length === 1 ? (largura - pad.l - pad.r) / 2 : (i / (pontos.length - 1)) * (largura - pad.l - pad.r));
      const yDe = (v) => pad.t + (1 - (v - min) / span) * (altura - pad.t - pad.b);

      ctx.strokeStyle = "#232c38";
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(pad.l, pad.t);
      ctx.lineTo(pad.l, altura - pad.b);
      ctx.lineTo(largura - pad.r, altura - pad.b);
      ctx.stroke();

      ctx.fillStyle = "#4c5866";
      ctx.font = "10px JetBrains Mono, monospace";
      ctx.fillText(String(Math.round(max)), 4, pad.t + 4);
      ctx.fillText(String(Math.round(min)), 4, altura - pad.b);

      if (limite != null) {
        const y = yDe(limite);
        ctx.setLineDash([4, 4]);
        ctx.strokeStyle = "rgba(249, 112, 102, 0.8)";
        ctx.beginPath();
        ctx.moveTo(pad.l, y);
        ctx.lineTo(largura - pad.r, y);
        ctx.stroke();
        ctx.setLineDash([]);
      }

      ctx.beginPath();
      pontos.forEach((pontoAtual, i) => {
        const x = xDe(i);
        const y = yDe(pontoAtual.valor);
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      });
      ctx.strokeStyle = cor;
      ctx.lineWidth = 2;
      ctx.stroke();

      ctx.fillStyle = cor;
      pontos.forEach((pontoAtual, i) => {
        ctx.beginPath();
        ctx.arc(xDe(i), yDe(pontoAtual.valor), 3, 0, Math.PI * 2);
        ctx.fill();
      });
    }

    function render(dados) {
      const r = dados.resumo;
      const slo = dados.slo;
      const caixa = document.getElementById("slo");
      caixa.classList.remove("ok", "estourou");
      if (!r.turnos) {
        document.getElementById("slo-titulo").textContent = "sem turnos";
        document.getElementById("slo-texto").textContent = "Mande uma mensagem no chat. O registro vive na memória deste processo.";
      } else if (r.slo_ok) {
        caixa.classList.add("ok");
        document.getElementById("slo-titulo").textContent = "dentro do SLO";
        document.getElementById("slo-texto").textContent = `p95 até ${ms(slo.latencia_p95_limite_ms)} e erro até ${pct(slo.taxa_erro_limite)}.`;
      } else {
        caixa.classList.add("estourou");
        document.getElementById("slo-titulo").textContent = "SLO estourou";
        document.getElementById("slo-texto").textContent = `p95 até ${ms(slo.latencia_p95_limite_ms)} e erro até ${pct(slo.taxa_erro_limite)}.`;
      }

      numerosSre.innerHTML = [
        card("turnos", inteiro(r.turnos)),
        card("taxa de erro", pct(r.taxa_erro), "exceção no turno"),
        card("latência média", ms(r.latencia_media_ms)),
        card("latência p95", ms(r.latencia_p95_ms)),
        card("no ar", duracao(r.no_ar_segundos)),
        card("em andamento", inteiro(r.em_andamento)),
        card("bloqueios", inteiro(r.bloqueios), "guardrail de entrada"),
      ].join("");

      numerosIa.innerHTML = [
        card("tokens", inteiro(r.tokens_total), `${inteiro(r.tokens_entrada)} entrada · ${inteiro(r.tokens_saida)} saída`),
        card("custo", usd(r.custo_usd), "tabela fixa, não é a fatura"),
        card("modelo mais usado", r.modelo_mais_usado, "", true),
        card("fallbacks", inteiro(r.fallbacks), "especialista saiu do Gemini"),
      ].join("");

      desenharLinha(
        document.getElementById("grafico-latencia"),
        dados.serie_latencia.map((p) => ({ valor: p.latencia_ms })),
        "#4fd1c5",
        slo.latencia_p95_limite_ms,
      );
      desenharLinha(
        document.getElementById("grafico-custo"),
        dados.serie_custo.map((p) => ({ valor: p.custo_acumulado_usd })),
        "#7ee8dd",
        null,
      );

      document.getElementById("tabela-turnos").innerHTML = tabela(
        ["hora", "latência", "rota", "status", "tokens", "custo", "sessão"],
        dados.turnos.map((t) => [
          { texto: esc(t.hora) },
          { texto: ms(t.latencia_ms) },
          { texto: esc(t.rota) },
          { texto: tagStatus(t.status) },
          { texto: inteiro(t.tokens_total) },
          { texto: usd(t.custo_usd) },
          { texto: esc(t.session_id), classe: "sessao" },
        ]),
        "Nenhum turno neste processo.",
      );

      document.getElementById("tabela-modelo").innerHTML = tabela(
        ["modelo", "chamadas", "entrada", "saída", "custo", "latência"],
        dados.por_modelo.map((m) => [
          { texto: esc(m.modelo), classe: "modelo" },
          { texto: inteiro(m.chamadas) },
          { texto: inteiro(m.tokens_entrada) },
          { texto: inteiro(m.tokens_saida) },
          { texto: usd(m.custo_usd) },
          { texto: ms(m.latencia_media_ms) },
        ]),
        "Nenhuma chamada de modelo.",
      );

      document.getElementById("tabela-rota").innerHTML = tabela(
        ["rota", "turnos", "erros", "latência", "custo"],
        dados.por_rota.map((rota) => [
          { texto: esc(rota.rota) },
          { texto: inteiro(rota.turnos) },
          { texto: inteiro(rota.erros) },
          { texto: ms(rota.latencia_media_ms) },
          { texto: usd(rota.custo_usd) },
        ]),
        "Nenhuma rota ainda.",
      );
    }

    async function carregar() {
      try {
        const resposta = await fetch(API_BASE + "/monitor", {
          headers: { Authorization: `Bearer ${accessToken}` },
        });
        if (resposta.status === 401) {
          localStorage.removeItem(TOKEN_STORAGE_KEY);
          window.location.href = "login.html";
          return;
        }
        if (!resposta.ok) throw new Error("HTTP " + resposta.status);
        const dados = await resposta.json();
        aviso.hidden = true;
        ponto.className = "ponto ok";
        atualizado.textContent = "atualizado " + new Date().toLocaleTimeString("pt-BR") + " · a cada 4 s";
        render(dados);
      } catch (erro) {
        ponto.className = "ponto erro";
        aviso.hidden = false;
        aviso.textContent = "Não consegui ler /monitor. A API está no ar? " + erro.message;
      }
    }

    document.getElementById("atualizar").addEventListener("click", carregar);
    if (accessToken) {
      carregar();
      setInterval(carregar, 4000);
      window.addEventListener("resize", carregar);
    }
