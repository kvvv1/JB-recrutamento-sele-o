function isImageCurriculo(path) {
    return /\.(jpg|jpeg|png|gif|webp|bmp)$/i.test(path.split('?')[0]);
}

function uniquePaths(paths) {
    return paths.filter((path, index) => path && paths.indexOf(path) === index);
}

function buildCurriculoCandidates(curriculoPath) {
    const pathParts = curriculoPath.split('/');
    const encodedFileName = pathParts[pathParts.length - 1] || '';
    const decodedFileName = decodeURIComponent(encodedFileName);
    const normalizedFileName = decodedFileName.normalize
        ? decodedFileName.normalize('NFD').replace(/[\u0300-\u036f]/g, '')
        : decodedFileName;

    const names = uniquePaths([
        encodedFileName,
        encodeURIComponent(decodedFileName),
        decodedFileName,
        decodedFileName.replace(/ /g, '_'),
        normalizedFileName.replace(/ /g, '_'),
        normalizedFileName.replace(/ /g, '_').toLowerCase()
    ]);

    return uniquePaths(names.map((name) => {
        const candidateParts = pathParts.slice(0, -1);
        candidateParts.push(name);
        return candidateParts.join('/');
    }));
}

async function findExistingCurriculo(curriculoPath) {
    const candidates = buildCurriculoCandidates(curriculoPath);

    for (const candidate of candidates) {
        try {
            const response = await fetch(candidate, { method: 'HEAD', cache: 'no-store' });
            if (response.ok) {
                return candidate;
            }
        } catch (error) {
            console.error('Erro ao verificar curriculo:', candidate, error);
        }
    }

    return null;
}

function showCurriculoModal(curriculoPath, modalTitleText) {
    const iframe = document.getElementById('curriculoIframe');
    const image = document.getElementById('curriculoImage');
    const baixar = document.getElementById('baixarCurriculo');
    const modalTitle = document.getElementById('curriculoModalLabel');

    if (baixar) {
        baixar.href = curriculoPath;
    }

    if (modalTitle && modalTitleText) {
        modalTitle.textContent = modalTitleText;
    }

    if (isImageCurriculo(curriculoPath) && image) {
        if (iframe) {
            iframe.src = 'about:blank';
            iframe.style.display = 'none';
        }
        image.src = curriculoPath;
        image.style.display = 'block';
    } else {
        if (image) {
            image.removeAttribute('src');
            image.style.display = 'none';
        }
        if (iframe) {
            iframe.src = curriculoPath;
            iframe.style.display = 'block';
        }
    }

    if (window.jQuery && $('#curriculoModal').modal) {
        $('#curriculoModal').modal('show');
    }
}

document.addEventListener('click', async function (event) {
    const viewButton = event.target.closest('#viewCurriculo, #viewFormularioPessoasInspiram');
    if (!viewButton) {
        return;
    }

    event.preventDefault();

    const curriculoPath = viewButton.getAttribute('data-curriculo');
    const modalTitleText = viewButton.getAttribute('data-modal-title') || 'Documento';
    if (!curriculoPath) {
        alert('Nenhum documento disponivel.');
        return;
    }

    const existingPath = await findExistingCurriculo(curriculoPath);
    if (!existingPath) {
        alert('Nao foi possivel encontrar o documento na pasta de uploads. Reenvie o arquivo ou atualize o cadastro.');
        return;
    }

    viewButton.setAttribute('data-curriculo', existingPath);
    showCurriculoModal(existingPath, modalTitleText);
});

document.addEventListener('click', function (event) {
    const closeButton = event.target.closest('#closeModalButton');
    if (!closeButton) {
        return;
    }

    if (window.jQuery && $('#curriculoModal').modal) {
        $('#curriculoModal').modal('hide');
    }
});
