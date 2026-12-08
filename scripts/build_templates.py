import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rs_config import ROOT, PRIVATE_DIR


def build():
    if 'data-record-id=' in (ROOT / 'templates/view_registration.html').read_text(encoding='utf-8'):
        raise SystemExit('Templates already published. Edit the migrated templates directly.')
    destination = PRIVATE_DIR / 'staging_templates'
    shutil.copytree(ROOT / 'templates', destination, dirs_exist_ok=True)
    libraries = '''<script src="{{ url_for('static',filename='vendor/jquery.min.js') }}"></script>
<script src="{{ url_for('static',filename='vendor/bootstrap.bundle.min.js') }}"></script>
<script src="{{ url_for('static',filename='vendor/select2.min.js') }}"></script>
<script src="{{ url_for('static',filename='vendor/jquery.mask.min.js') }}"></script>
<script src="{{ url_for('static',filename='vendor/socket.io.min.js') }}"></script>'''
    def remove_library(match):
        tag = match.group()
        if any(key in tag for key in ['jquery-', '/jquery/', 'jquery.mask', 'bootstrap', 'select2', 'popper', 'socket.io']):
            return ''
        return tag
    base = (destination / 'base.html').read_text(encoding='utf-8')
    base = re.sub(r'<script\b[^>]*src=[^>]*>\s*</script>', remove_library, base)
    base = base.replace('<head>', '<head>\n' + libraries, 1)
    (destination / 'base.html').write_text(base, encoding='utf-8')
    path = destination / 'view_registration.html'
    text = path.read_text(encoding='utf-8')
    text = text.replace('<form id="registrationForm"', '<form id="registrationForm" data-record-id="{{ form_data.id or \'\' }}" data-version="{{ form_data.version or \'\' }}" data-actor="{{ rs_actor }}"')
    text = text.replace("filename='js/auto_sav.js'", "filename='js/rs_form_manager.js', v=rs_asset_version")
    for filename in ('form_submission.js', 'avaliacoes.js', 'socket_recruiter.js'):
        text = re.sub(r'<script[^>]*' + re.escape('js/' + filename) + r'[^>]*></script>', '', text)
    def script(match):
        block = match.group()
        if "fetch('/set_recruiter'" in block or "typeof autoSave === 'function'" in block:
            return ''
        if "fetch('/upload_curriculo'" in block or "fetch('/upload_formulario_pessoas_inspiram'" in block:
            block = block.replace('const response = await fetch(', 'await window.formManager.prepareExternal(formData);\n                const response = await fetch(')
            block = block.replace('const result = await response.json();', 'const result = await response.json();\n                window.formManager.applyExternal(result);')
            block = block.replace('} catch (error) {', '} catch (error) {\n                window.formManager?.finishExternal();')
        return block
    text = re.sub(r'<script\b[^>]*>[\s\S]*?</script>', script, text)
    text = re.sub(r'<script\b[^>]*src=[^>]*>\s*</script>', remove_library, text)
    text = text.replace("filename='js/idadeFilhos.js'", "filename='js/rs_children.js', v=rs_asset_version")
    marker = '</select>'
    start = text.index('id="numero_filhos"')
    position = text.index(marker, start) + len(marker)
    children = '''<div id="filhos_idades">{% for child in range(1,11) %}
<div data-child-index="{{ child }}"><label for="idade_filho_{{ child }}">Idade do filho {{ child }}:</label>
<input type="number" class="form-control" id="idade_filho_{{ child }}" name="idade_filho_{{ child }}" min="0" max="120" value="{{ form_data.get('idade_filho_' ~ child) or '' }}"></div>
{% endfor %}</div>'''
    text = text[:position] + children + text[position:]
    path.write_text(text, encoding='utf-8')
    # The bank modal is read-only; actual edits use the versioned full registration.
    path = destination / 'banco_rs.html'
    text = path.read_text(encoding='utf-8')
    text = text.replace('<form id="edit-registration-form" action="/update_registration" method="POST">', '<form id="edit-registration-form" action="/update_registration" method="POST">\n<p>Para editar com proteção contra alterações simultâneas, <a id="rs-edit-full-link" href="#">abra a ficha completa</a>.</p>')
    # Old modal submit routes cannot silently bypass the versioned queue.
    text = re.sub(r'(<form id="edit-registration-form"[\s\S]*?)(</form>)', lambda m: re.sub(r'<button\b[^>]*type="submit"[^>]*>[\s\S]*?</button>', '', m.group(1)) + m.group(2), text, count=1)
    text = text.replace("filename='js/editRegistrationModal.js'", "filename='js/rs_read_modal.js', v=rs_asset_version")
    path.write_text(text, encoding='utf-8')
    path = destination / 'painel.html'
    text = path.read_text(encoding='utf-8')
    text = re.sub(r'function parseDateForInput\(raw\)\s*\{[\s\S]*?(?=\s*// Tratamento especial para a data de nascimento)', lambda _: '''function parseDateForInput(raw) {
                        if (!raw) return '';
                        const value = String(raw).trim();
                        let match = /^(\\d{4})-(\\d{2})-(\\d{2})(?:$|T| )/.exec(value);
                        if (match) return `${match[1]}-${match[2]}-${match[3]}`;
                        match = /^(\\d{2})[\\/\\-](\\d{2})[\\/\\-](\\d{4})$/.exec(value);
                        return match ? `${match[3]}-${match[2]}-${match[1]}` : '';
                    }
''', text)
    text = re.sub(r'console\.log\("Data de nascimento:", data\.data_nasc\);', '', text)
    path.write_text(text, encoding='utf-8')
    print('Staging templates built.')


if __name__ == '__main__':
    build()
