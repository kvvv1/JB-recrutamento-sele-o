window.gerarCamposIdadesFilhos = function () {
  const select = document.getElementById('numero_filhos');
  if (!select) return;
  const count = Number(select.value || 0);
  document.querySelectorAll('#filhos_idades [data-child-index]').forEach(group => {
    const visible = Number(group.dataset.childIndex) <= count;
    group.hidden = !visible;
    group.querySelector('input').disabled = !visible;
  });
};
document.addEventListener('DOMContentLoaded', window.gerarCamposIdadesFilhos);
