/**
 * PJ_Psicologa — Interações progressivas sem JavaScript inline (CSP estrito).
 */
(function () {
  "use strict";

  /**
   * Formata dígitos para o padrão brasileiro de celular/WhatsApp: (XX) 9XXXX-XXXX.
   */
  function formatarWhatsApp(valorBruto) {
    let digitos = String(valorBruto || "").replace(/\D/g, "");
    if (digitos.length > 11 && digitos.startsWith("55")) {
      digitos = digitos.slice(2);
    }
    digitos = digitos.slice(0, 11);

    if (digitos.length === 0) return "";
    if (digitos.length <= 2) return "(" + digitos;
    if (digitos.length <= 7) {
      return "(" + digitos.slice(0, 2) + ") " + digitos.slice(2);
    }
    return (
      "(" +
      digitos.slice(0, 2) +
      ") " +
      digitos.slice(2, 7) +
      "-" +
      digitos.slice(7)
    );
  }

  function inicializarMascarasWhatsApp() {
    const campos = document.querySelectorAll('input[data-mask="whatsapp"]');
    campos.forEach(function (campo) {
      if (campo.value) {
        campo.value = formatarWhatsApp(campo.value);
      }
      campo.addEventListener("input", function () {
        campo.value = formatarWhatsApp(campo.value);
      });
      campo.addEventListener("blur", function () {
        campo.value = formatarWhatsApp(campo.value);
      });
    });
  }

  function inicializarModalAgendamento() {
    const modal = document.getElementById("confirmacao-modal");
    const inputDataHora = document.getElementById("modal-slot-input");
    const labelHorario = document.getElementById("modal-slot-label");
    if (!modal || !inputDataHora || !labelHorario) return;

    let ultimoBotaoAcionador = null;

    function abrirModal(botao) {
      const dataHoraIso = botao.getAttribute("data-datetime") || "";
      const label = botao.getAttribute("data-label") || dataHoraIso;
      if (!dataHoraIso) return;

      ultimoBotaoAcionador = botao;
      inputDataHora.value = dataHoraIso;
      labelHorario.textContent = label;
      modal.hidden = false;
      modal.setAttribute("aria-hidden", "false");

      const campoObs = document.getElementById("observacoes");
      if (campoObs) {
        campoObs.focus();
      }
    }

    function fecharModal() {
      modal.hidden = true;
      modal.setAttribute("aria-hidden", "true");
      inputDataHora.value = "";
      if (ultimoBotaoAcionador && typeof ultimoBotaoAcionador.focus === "function") {
        ultimoBotaoAcionador.focus();
      }
    }

    document.querySelectorAll("[data-select-slot]").forEach(function (botao) {
      botao.addEventListener("click", function () {
        abrirModal(botao);
      });
    });

    modal.querySelectorAll("[data-close-modal]").forEach(function (botao) {
      botao.addEventListener("click", fecharModal);
    });

    modal.addEventListener("click", function (evento) {
      if (evento.target === modal) {
        fecharModal();
      }
    });

    document.addEventListener("keydown", function (evento) {
      if (evento.key === "Escape" && !modal.hidden) {
        fecharModal();
      }
    });
  }

  function inicializarConfirmacoes() {
    document.querySelectorAll("form[data-confirm]").forEach(function (form) {
      form.addEventListener("submit", function (evento) {
        const mensagem = form.getAttribute("data-confirm") || "Confirmar esta ação?";
        if (!window.confirm(mensagem)) {
          evento.preventDefault();
        }
      });
    });
  }

  function inicializarFlashMessages() {
    document.querySelectorAll("[data-flash-item]").forEach(function (item) {
      const btnFechar = item.querySelector("[data-flash-close]");
      function remover() {
        item.classList.add("flash-hiding");
        window.setTimeout(function () {
          if (item.parentNode) {
            item.parentNode.removeChild(item);
          }
        }, 260);
      }

      if (btnFechar) {
        btnFechar.addEventListener("click", remover);
      }

      // Auto-dismiss suave apenas para mensagens de sucesso/informação.
      if (item.classList.contains("flash-sucesso") || item.classList.contains("flash-info")) {
        window.setTimeout(remover, 7000);
      }
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    inicializarMascarasWhatsApp();
    inicializarModalAgendamento();
    inicializarConfirmacoes();
    inicializarFlashMessages();
  });
})();
