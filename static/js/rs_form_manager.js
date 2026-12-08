/* Single write queue; acknowledge only the snapshot actually committed by SQL. */
(() => {
  'use strict';
  const uuid = () => crypto.randomUUID ? crypto.randomUUID() : 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, c => { const n = crypto.getRandomValues(new Uint8Array(1))[0] & 15; return (c === 'x' ? n : (n & 3) | 8).toString(16); });
  const dateISO = value => { const text = String(value || '').trim(), m = /^(\d{2})\/(\d{2})\/(\d{4})$/.exec(text); return m ? `${m[3]}-${m[2]}-${m[1]}` : text; };
  class FormManager {
    constructor() {
      this.form = document.querySelector('#registrationForm'); if (!this.form) return;
      this.cpfField = this.form.querySelector('[name="cpf"]');
      this.recordId = this.form.dataset.recordId || ''; this.version = this.form.dataset.version || ''; this.actor = this.form.dataset.actor || '';
      this.ack = this.getFormData(); this.pending = null; this.inFlight = null; this.blocked = false; this.manualRequested = false;
      this.statusElement = document.createElement('div'); this.statusElement.id = 'form-save-status'; this.statusElement.setAttribute('role', 'status');
      this.statusElement.style.cssText = 'position:fixed;bottom:18px;right:18px;padding:12px;background:#fff;border:1px solid #aaa;max-width:480px;z-index:10000;white-space:pre-wrap';
      document.body.appendChild(this.statusElement);
      const changed = () => { this.saveToLocalStorage(); this.debouncedSave(); };
      this.form.addEventListener('input', changed); this.form.addEventListener('change', changed);
      this.form.addEventListener('submit', event => { event.preventDefault(); this.submit(); });
      document.getElementById('confirmSubmitButton')?.addEventListener('click', event => { event.preventDefault(); this.submit(); });
      document.getElementById('openConfirmModal')?.addEventListener('click', () => {
        const modal = document.getElementById('confirmSubmitModal');
        if (modal && window.bootstrap?.Modal) bootstrap.Modal.getOrCreateInstance(modal).show(); else this.submit();
      });
      setInterval(() => { if (this.hasFormChanged() && !this.blocked) this.saveFormData().catch(() => {}); }, 300000);
      document.addEventListener('visibilitychange', () => { if (document.hidden && this.hasFormChanged()) { this.saveToLocalStorage(); this.preserveOnServer(); } });
      window.addEventListener('beforeunload', event => {
        if (this.hasFormChanged() || this.pending) { this.saveToLocalStorage(); this.preserveOnServer(); event.preventDefault(); event.returnValue = ''; }
      });
      this.checkLocalBackups();
    }
    getFormData() {
      const values = {}, groups = new Map();
      for (const field of this.form.elements) {
        if (!field.name || field.disabled || ['file', 'submit', 'button', 'reset'].includes(field.type)) continue;
        if (['record_id', 'version', 'request_id', 'situacao', 'avaliacoes', 'avaliacoesField', 'csrf_token'].includes(field.name)) continue;
        if (!groups.has(field.name)) groups.set(field.name, []); groups.get(field.name).push(field);
      }
      for (const [name, fields] of groups) {
        const field = fields[0];
        if (field.type === 'checkbox') values[name] = fields.filter(x => x.checked).map(x => x.value).join(',');
        else if (field.type === 'radio') values[name] = fields.find(x => x.checked)?.value || '';
        else if (field.multiple) values[name] = Array.from(field.selectedOptions).map(x => x.value).join(',');
        else values[name] = field.value;
        if (field.type === 'date' || name === 'data_nasc') values[name] = dateISO(values[name]);
        if (name === 'filhos') values[name] = ({ Sim: 'S', 'Não': 'N' })[values[name]] || values[name];
      }
      return values;
    }
    hasFormChanged() { return JSON.stringify(this.getFormData()) !== JSON.stringify(this.ack); }
    onFieldChange() { this.saveToLocalStorage(); this.debouncedSave(); }
    onFieldBlur() { this.onFieldChange(); }
    normalizeRecruiterName(value) { return String(value || '').trim(); }
    debouncedSave() { clearTimeout(this.timer); if (!this.blocked) this.timer = setTimeout(() => this.saveFormData().catch(() => {}), 2000); }
    showStatusMessage(message, type = '') { this.statusElement.replaceChildren(document.createTextNode(message)); this.statusElement.style.borderColor = type === 'error' ? '#ab1a18' : '#aaa'; }
    get storageKey() { return `rs_draft_${this.actor}_${this.recordId || this.cpfField.value.replace(/\D/g, '')}`; }
    saveToLocalStorage() {
      try { localStorage.setItem(this.storageKey, JSON.stringify({ data: this.getFormData(), version: this.version, record_id: this.recordId, pending: this.pending, timestamp: new Date().toISOString() })); return true; } catch (_) { return false; }
    }
    removeLocalBackup() { try { localStorage.removeItem(this.storageKey); } catch (_) {} }
    preserveOnServer() {
      const data = { cpf: this.cpfField.value, backup_data: { changes: this.getFormData(), version: this.version, record_id: this.recordId } };
      try { navigator.sendBeacon('/sync_local_backup', new Blob([JSON.stringify(data)], { type: 'application/json' })); } catch (_) {}
    }
    checkLocalBackups() {
      try {
        const saved = JSON.parse(localStorage.getItem(this.storageKey) || localStorage.getItem('form_backup_' + this.cpfField.value.replace(/\D/g, '')) || 'null');
        if (!saved?.data || JSON.stringify(saved.data) === JSON.stringify(this.ack)) return;
        this.showStatusMessage('Há um rascunho local. Compare antes de recuperar.');
        const button = document.createElement('button'); button.type = 'button'; button.textContent = 'Comparar rascunho local'; this.statusElement.appendChild(button);
        button.addEventListener('click', async () => {
          try {
            const response = await fetch(`/get_registration/${this.cpfField.value}?record_id=${this.recordId}`, { headers: { 'X-Requested-With': 'XMLHttpRequest' } });
            if (!response.ok) throw new Error('Não foi possível consultar a ficha atual.'); this.openConflict(await response.json(), saved.data);
          } catch (error) { this.showStatusMessage(error.message, 'error'); }
        });
      } catch (_) {}
    }
    async submit() {
      if (!this.form.reportValidity()) return;
      const recruiter = document.getElementById('recrutador-select');
      if (recruiter && !recruiter.value) { this.showStatusMessage('Selecione um recrutador antes de concluir.', 'error'); return; }
      const button = document.getElementById('confirmSubmitButton'); if (button) button.disabled = true;
      try {
        await this.saveFormData({ manual: true });
        const modal = document.getElementById('confirmSubmitModal'); if (modal && window.bootstrap?.Modal) bootstrap.Modal.getInstance(modal)?.hide();
        this.showStatusMessage('Salvo no banco. A ficha está atualizada.');
      } catch (_) {} finally { if (button) button.disabled = false; }
    }
    saveFormData(options = {}) {
      if (this.externalPromise) return this.externalPromise.then(() => this.saveFormData(options));
      if (this.blocked) return Promise.reject(new Error('Compare ou recarregue a ficha antes de salvar.'));
      this.manualRequested ||= Boolean(options.manual); clearTimeout(this.timer);
      if (!this.inFlight) this.inFlight = this.drain().finally(() => { this.inFlight = null; });
      return this.inFlight;
    }
    async drain() {
      let last = { success: true, code: 'unchanged' };
      do {
        const manual = this.manualRequested; this.manualRequested = false;
        if (!this.pending) {
          const snapshot = this.getFormData(), changes = {};
          for (const [key, value] of Object.entries(snapshot)) if (key !== 'cpf' && (!this.recordId || value !== this.ack[key])) changes[key] = value;
          const uploads = manual ? Array.from(this.form.querySelectorAll('input[type="file"]')).filter(x => x.files.length) : [];
          if (!Object.keys(changes).length && !uploads.length) break;
          this.pending = { snapshot, changes, version: this.version, record_id: this.recordId, request_id: uuid(), uploads: uploads.map(x => x.name) };
        }
        const sent = this.pending; this.saveToLocalStorage(); this.showStatusMessage('Salvando…');
        try {
          last = await this.send(sent);
          const oldKey = this.storageKey; this.recordId = String(last.id); this.version = last.version;
          this.form.dataset.recordId = this.recordId; this.form.dataset.version = this.version;
          this.ack = JSON.parse(JSON.stringify(sent.snapshot));
          this.pending = null;
          try { localStorage.removeItem(oldKey); } catch (_) {}
          if (this.hasFormChanged()) this.saveToLocalStorage(); else this.removeLocalBackup();
          for (const name of sent.uploads) { const field = Array.from(this.form.elements).find(x => x.name === name && x.type === 'file'); if (field) field.value = ''; }
          const status = document.getElementById('form-status'); if (status) status.textContent = last.situacao;
          const hidden = document.getElementById('situacao'); if (hidden) hidden.value = last.situacao;
          this.showStatusMessage('Salvo no banco.');
        } catch (error) {
          const localSaved = this.saveToLocalStorage();
          const fields = Object.entries(error.data?.errors || {}).map(([key, message]) => `${key}: ${message}`).join('\n');
          this.showStatusMessage(`${error.message}${fields ? '\n' + fields : ''}\n${error.data?.recovery_message || (localSaved ? 'Rascunho preservado neste navegador.' : 'Não foi possível preservar o rascunho. Mantenha esta tela aberta.')}`, 'error');
          if (error.data?.code === 'conflict' && error.data.current) { this.blocked = true; this.openConflict(error.data.current, this.getFormData()); }
          else if ([400, 401, 403, 409].includes(error.status)) { this.pending = null; this.blocked = [401, 403, 409].includes(error.status); }
          throw error;
        }
      } while (this.hasFormChanged() || this.manualRequested);
      return last;
    }
    async send(sent) {
      for (let attempt = 0; ; attempt++) {
        const body = new FormData(); Object.entries(sent.changes).forEach(([key, value]) => body.append(key, value));
        Object.entries({ cpf: this.cpfField.value, record_id: sent.record_id, version: sent.version, request_id: sent.request_id }).forEach(([key, value]) => body.append(key, value || ''));
        sent.uploads.forEach(name => { const field = Array.from(this.form.elements).find(x => x.name === name && x.type === 'file'); if (field?.files[0]) body.append(name, field.files[0]); });
        const controller = new AbortController(), timeout = setTimeout(() => controller.abort(), 30000);
        try {
          const response = await fetch(`/auto_save_form/${this.cpfField.value.replace(/\D/g, '')}`, { method: 'POST', body, credentials: 'same-origin', headers: { 'X-Requested-With': 'XMLHttpRequest' }, signal: controller.signal });
          const data = response.headers.get('content-type')?.includes('application/json') ? await response.json() : { message: response.redirected ? 'Sessão expirada. Entre novamente e recupere o rascunho.' : 'Resposta inesperada do servidor.' };
          if (!response.ok || !data.success) { const error = new Error(data.message || 'Falha no salvamento.'); error.status = response.redirected ? 401 : response.status; error.data = data; throw error; }
          return data;
        } catch (error) {
          const transient = error.name === 'TypeError' || error.name === 'AbortError' || [502, 503, 504].includes(error.status);
          if (!transient || attempt >= 2) throw error;
          this.showStatusMessage('Conexão indisponível. Rascunho preservado; tentando novamente…');
          await new Promise(resolve => setTimeout(resolve, 2000 * 2 ** attempt));
        } finally { clearTimeout(timeout); }
      }
    }
    setField(name, value) {
      const text = value == null ? '' : String(value);
      for (const field of Array.from(this.form.elements).filter(x => x.name === name && x.type !== 'file')) {
        if (field.type === 'checkbox') field.checked = text.split(',').includes(field.value);
        else if (field.type === 'radio') field.checked = field.value === text || (name === 'filhos' && ({ S: 'Sim', N: 'Não' })[text] === field.value);
        else if (field.multiple) Array.from(field.options).forEach(option => { option.selected = text.split(',').includes(option.value); });
        else if (name === 'data_nasc' && field.type !== 'date' && /^\d{4}-\d{2}-\d{2}$/.test(text)) field.value = text.split('-').reverse().join('/');
        else field.value = text;
      }
    }
    openConflict(current, local) {
      document.getElementById('rs-conflict-dialog')?.remove();
      const dialog = document.createElement('dialog'); dialog.id = 'rs-conflict-dialog'; dialog.style.cssText = 'max-width:95vw;max-height:90vh;overflow:auto';
      const title = document.createElement('h2'); title.textContent = 'Comparar versões da ficha'; dialog.appendChild(title);
      const info = document.createElement('p'); info.textContent = 'Selecione somente os campos locais que deseja aplicar sobre a versão atual. Fechar mantém o rascunho sem gravar.'; dialog.appendChild(info);
      const table = document.createElement('table'), choices = [];
      for (const [name, value] of Object.entries(local)) {
        if (name === 'cpf' || String(value ?? '') === String(current[name] ?? '')) continue;
        const row = table.insertRow(), box = document.createElement('input'); box.type = 'checkbox'; choices.push([name, box]); row.insertCell().appendChild(box);
        for (const text of [name, `Banco: ${current[name] ?? ''}`, `Local: ${value ?? ''}`]) { const cell = row.insertCell(); cell.textContent = text; cell.style.cssText = 'white-space:pre-wrap;padding:8px;max-width:32vw;overflow-wrap:anywhere'; }
      }
      dialog.appendChild(table);
      const apply = document.createElement('button'); apply.type = 'button'; apply.textContent = 'Aplicar campos selecionados';
      apply.addEventListener('click', () => {
        const selected = choices.filter(([, box]) => box.checked).map(([name]) => name);
        this.saveToLocalStorage(); this.preserveOnServer();
        Object.keys(this.getFormData()).forEach(name => { if (name !== 'cpf') this.setField(name, current[name]); });
        this.version = current.version; this.recordId = String(current.id); this.ack = this.getFormData();
        selected.forEach(name => this.setField(name, local[name])); this.pending = null; this.blocked = false; dialog.close(); dialog.remove(); this.saveFormData().catch(() => {});
      });
      const close = document.createElement('button'); close.type = 'button'; close.textContent = 'Manter rascunho sem salvar'; close.addEventListener('click', () => dialog.close());
      dialog.append(apply, close); document.body.appendChild(dialog); dialog.showModal();
    }
    async prepareExternal(body) {
      await this.saveFormData();
      this.externalPromise = new Promise(resolve => { this.releaseExternal = resolve; });
      for (const [key, value] of Object.entries({ record_id: this.recordId, version: this.version, request_id: uuid() })) body.set(key, value);
    }
    finishExternal() { const release = this.releaseExternal; this.externalPromise = null; this.releaseExternal = null; release?.(); }
    applyExternal(result) { if (result.success && result.version) { this.version = result.version; this.recordId = String(result.id); } this.finishExternal(); }
  }
  window.FormManager = FormManager;
  document.addEventListener('DOMContentLoaded', () => setTimeout(() => { window.formManager = new FormManager(); }, 0));
})();
