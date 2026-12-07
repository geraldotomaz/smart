// Chat do tutor: envia a pergunta e mostra a resposta conforme ela chega (SSE).
// Sem este script (ou num navegador antigo), os formulários funcionam do jeito
// tradicional, recarregando a página.
(function () {
  "use strict";
  if (!window.fetch || !window.TextDecoder || !window.ReadableStream) return;

  var conversa = document.getElementById("conversa");
  if (!conversa) return;

  function el(tag, classe, texto) {
    var e = document.createElement(tag);
    if (classe) e.className = classe;
    if (texto) e.textContent = texto;  // sempre texto puro: nada vira HTML
    return e;
  }

  function bloquear(sim) {
    var botoes = document.querySelectorAll("form[data-stream] button[type=submit]");
    for (var i = 0; i < botoes.length; i++) botoes[i].disabled = sim;
  }

  function ligar(raiz) {
    var forms = raiz.querySelectorAll("form[data-stream]");
    for (var i = 0; i < forms.length; i++) {
      if (!forms[i].dataset.ligado) {
        forms[i].dataset.ligado = "1";
        forms[i].addEventListener("submit", enviar);
      }
    }
  }

  // Lê o corpo em eventos SSE ("event: x\ndata: {...}\n\n").
  function ler(corpo, tratar) {
    var leitor = corpo.getReader();
    var decodificador = new TextDecoder();
    var buffer = "";
    function passo() {
      return leitor.read().then(function (r) {
        if (r.done) return;
        buffer += decodificador.decode(r.value, { stream: true });
        var blocos = buffer.split("\n\n");
        buffer = blocos.pop();
        blocos.forEach(function (bloco) {
          var tipo = "message";
          var dados = "";
          bloco.split("\n").forEach(function (linha) {
            if (linha.indexOf("event: ") === 0) tipo = linha.slice(7);
            else if (linha.indexOf("data: ") === 0) dados += linha.slice(6);
          });
          if (dados) tratar(tipo, JSON.parse(dados));
        });
        return passo();
      });
    }
    return passo();
  }

  function enviar(evento) {
    var form = evento.currentTarget;
    var dados = new FormData(form);
    var pergunta = (dados.get("pergunta") || "").trim();
    if (!pergunta) return;
    evento.preventDefault();
    var naoEntendeu = dados.get("nao_entendeu");

    var antigos = document.querySelectorAll(".feedback-turno");
    for (var i = 0; i < antigos.length; i++) antigos[i].parentNode.removeChild(antigos[i]);
    var vazia = document.getElementById("conversa-vazia");
    if (vazia) vazia.parentNode.removeChild(vazia);

    var turno = el("div", "turno");
    turno.appendChild(el("div", "bolha-aluno",
      naoEntendeu ? "Não entendi. Pode explicar de outro jeito?" : pergunta));
    var status = el("p", "status-tutor", "O tutor está pensando…");
    var resposta = el("div", "resposta well");
    resposta.style.display = "none";
    turno.appendChild(status);
    turno.appendChild(resposta);
    conversa.appendChild(turno);
    turno.scrollIntoView({ behavior: "smooth", block: "start" });

    var campo = document.querySelector("#form-pergunta input[name=pergunta]");
    if (campo && form.id === "form-pergunta") campo.value = "";
    bloquear(true);

    function tratar(tipo, d) {
      if (tipo === "texto") {
        resposta.style.display = "";
        resposta.textContent += d.t;
        status.textContent = "O tutor está escrevendo…";
      } else if (tipo === "limpar") {
        resposta.textContent = "";
        resposta.style.display = "none";
      } else if (tipo === "busca") {
        status.textContent = "Pesquisou em " + d.rotulo + ": \"" + d.consulta + "\" (" +
          d.resultados + " resultado" + (d.resultados === 1 ? "" : "s") + ")";
      } else if (tipo === "fim") {
        // HTML gerado pelo servidor (com escape) e já com fontes e citações.
        var caixa = document.createElement("div");
        caixa.innerHTML = d.html;
        var novo = caixa.firstElementChild;
        if (d.aviso) {
          var aviso = el("div", "alert", d.aviso);
          novo.insertBefore(aviso, novo.firstChild);
        }
        turno.parentNode.replaceChild(novo, turno);
        ligar(novo);
      } else if (tipo === "erro") {
        status.textContent = d.mensagem;
      }
    }

    fetch(form.dataset.stream, { method: "POST", body: dados, credentials: "same-origin" })
      .then(function (r) {
        if (!r.ok || !r.body) throw new Error("HTTP " + r.status);
        return ler(r.body, tratar);
      })
      .catch(function () {
        status.textContent = "Não consegui falar com o tutor agora. Tente de novo.";
      })
      .then(function () {
        bloquear(false);
        if (campo) campo.focus();
      });
  }

  ligar(document);
})();
