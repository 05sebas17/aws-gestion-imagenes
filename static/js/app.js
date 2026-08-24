document.addEventListener('DOMContentLoaded', () => {
    const dropzone = document.getElementById('dropzone');
    const fileInput = document.getElementById('imageInput');
    const dropzoneContent = document.getElementById('dropzoneContent');
    const filePreviewZone = document.getElementById('filePreviewZone');
    const previewImg = document.getElementById('previewImg');
    const previewName = document.getElementById('previewName');
    const previewSize = document.getElementById('previewSize');
    const removeFileBtn = document.getElementById('removeFileBtn');
    const btnSubmitUpload = document.getElementById('btnSubmitUpload');
    const uploadForm = document.getElementById('uploadForm');

    if (!dropzone || !fileInput) return;

    const MAX_SIZE_BYTES = 5 * 1024 * 1024;
    const ALLOWED_TYPES = ['image/jpeg', 'image/png', 'image/webp'];

    ['dragenter', 'dragover'].forEach(eventName => {
        dropzone.addEventListener(eventName, (e) => {
            e.preventDefault();
            e.stopPropagation();
            dropzone.classList.add('dragover');
        });
    });

    ['dragleave', 'drop'].forEach(eventName => {
        dropzone.addEventListener(eventName, (e) => {
            e.preventDefault();
            e.stopPropagation();
            dropzone.classList.remove('dragover');
        });
    });

    dropzone.addEventListener('drop', (e) => {
        const dt = e.dataTransfer;
        const files = dt.files;
        if (files && files.length > 0) {
            handleFileSelect(files[0]);
        }
    });

    fileInput.addEventListener('change', (e) => {
        if (e.target.files && e.target.files.length > 0) {
            handleFileSelect(e.target.files[0]);
        }
    });

    function handleFileSelect(file) {
        if (!ALLOWED_TYPES.includes(file.type)) {
            alert('Formato de archivo no válido. Solo se permiten imágenes JPEG, PNG o WebP.');
            resetFileSelection();
            return;
        }

        if (file.size > MAX_SIZE_BYTES) {
            const sizeMB = (file.size / (1024 * 1024)).toFixed(2);
            alert(`El archivo seleccionado (${sizeMB} MB) supera el límite máximo de 5 MB.`);
            resetFileSelection();
            return;
        }

        const reader = new FileReader();
        reader.onload = (e) => {
            previewImg.src = e.target.result;
            previewName.textContent = file.name;
            previewSize.textContent = `${(file.size / 1024).toFixed(1)} KB`;
            
            dropzoneContent.style.display = 'none';
            filePreviewZone.style.display = 'flex';
            if (btnSubmitUpload) btnSubmitUpload.disabled = false;
        };
        reader.readAsDataURL(file);
    }

    function resetFileSelection() {
        fileInput.value = '';
        previewImg.src = '';
        previewName.textContent = '';
        previewSize.textContent = '';
        dropzoneContent.style.display = 'block';
        filePreviewZone.style.display = 'none';
        if (btnSubmitUpload) btnSubmitUpload.disabled = true;
    }

    if (removeFileBtn) {
        removeFileBtn.addEventListener('click', (e) => {
            e.stopPropagation();
            resetFileSelection();
        });
    }

    if (uploadForm) {
        uploadForm.addEventListener('submit', () => {
            if (btnSubmitUpload) {
                btnSubmitUpload.disabled = true;
                btnSubmitUpload.innerHTML = `
                    <svg class="spinner" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                        <circle cx="12" cy="12" r="10" stroke-opacity="0.25"></circle>
                        <path d="M12 2a10 10 0 0 1 10 10" stroke-linecap="round"></path>
                    </svg>
                    <span>Subiendo a AWS S3 y DynamoDB...</span>
                `;
            }
        });
    }

    const togglePasswordBtn = document.getElementById('togglePasswordBtn');
    const passwordInput = document.getElementById('password');
    const eyeIconShow = document.getElementById('eyeIconShow');
    const eyeIconHide = document.getElementById('eyeIconHide');

    if (togglePasswordBtn && passwordInput) {
        togglePasswordBtn.addEventListener('click', () => {
            const isPassword = passwordInput.type === 'password';
            passwordInput.type = isPassword ? 'text' : 'password';
            if (eyeIconShow && eyeIconHide) {
                eyeIconShow.style.display = isPassword ? 'none' : 'block';
                eyeIconHide.style.display = isPassword ? 'block' : 'none';
            }
        });
    }
});
