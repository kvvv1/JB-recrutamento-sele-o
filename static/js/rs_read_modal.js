/* The summary modal links to the full, version-protected editor. */
window.openEditForm = async function (cpf) {
  try {
    const response = await fetch(`/get_registration/${encodeURIComponent(cpf)}`, { headers: { 'X-Requested-With': 'XMLHttpRequest' } });
    const data = await response.json();
    if (!response.ok) {
      if (data.code === 'ambiguous_cpf') { window.location.href = `/view_form/${encodeURIComponent(cpf)}`; return; }
      throw new Error(data.message || data.error || 'Não foi possível consultar a ficha.');
    }
    const form = document.getElementById('edit-registration-form');
    for (const field of form.elements) {
      if (field.name in data && !['button', 'submit'].includes(field.type)) {
        let value = data[field.name] ?? '';
        if (field.name === 'data_nasc' && /^\d{4}-\d{2}-\d{2}$/.test(value)) value = value.split('-').reverse().join('/');
        field.value = value;
        if (field.tagName === 'SELECT') field.disabled = true; else field.readOnly = true;
      }
    }
    document.getElementById('rs-edit-full-link').href = `/view_form/${encodeURIComponent(data.cpf)}?record_id=${data.id}`;
    bootstrap.Modal.getOrCreateInstance(document.getElementById('editRegistrationModal')).show();
  } catch (error) { alert(error.message); }
};
document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('.btn-edit').forEach(button => button.addEventListener('click', () => window.openEditForm(button.dataset.id)));
});
