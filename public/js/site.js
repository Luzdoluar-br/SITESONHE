// Único comportamento do site: filtrar tabelas (campo com data-filtro="<classe da tabela>").
// Sem o JavaScript, as tabelas continuam completas.
(function () {
  "use strict";
  function sem(t) {
    return (t || "").toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "");
  }
  document.querySelectorAll("input[data-filtro]").forEach(function (campo) {
    var tabela = document.querySelector("table." + campo.getAttribute("data-filtro"));
    if (!tabela) return;
    var linhas = tabela.querySelectorAll("tbody tr");
    campo.addEventListener("input", function () {
      var q = sem(campo.value).trim();
      linhas.forEach(function (tr) {
        tr.hidden = q !== "" && sem(tr.textContent).indexOf(q) === -1;
      });
    });
  });
})();
