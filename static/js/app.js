document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("formBusqueda");
    const input = document.getElementById("inputQuery");
    const btnClear = document.getElementById("btnClear");
    const btnBuscar = document.getElementById("btnBuscar");
    const contenedor = document.getElementById("resultados");

    let resultadosActuales = [];
    let filtroSedeActivo = "TODAS";

    // Permitir únicamente dígitos (máximo 8) y mostrar/ocultar botón de limpiar
    const actualizarBotonLimpiar = () => {
        const soloDigitos = input.value.replace(/\D/g, "").slice(0, 8);
        if (input.value !== soloDigitos) {
            input.value = soloDigitos;
        }
        if (input.value.length > 0) {
            btnClear.classList.add("visible");
        } else {
            btnClear.classList.remove("visible");
        }
    };

    input.addEventListener("input", actualizarBotonLimpiar);

    btnClear.addEventListener("click", () => {
        input.value = "";
        actualizarBotonLimpiar();
        contenedor.classList.add("hidden");
        contenedor.innerHTML = "";
        resultadosActuales = [];
        filtroSedeActivo = "TODAS";
        input.focus();
    });

    // Atajo de teclado Escape para limpiar búsqueda rápidamente
    document.addEventListener("keydown", (e) => {
        if (e.key === "Escape") {
            btnClear.click();
        }
    });

    const escapeHTML = (str) => {
        if (str === null || str === undefined) return "";
        return String(str)
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#039;");
    };

    const renderizarResultados = () => {
        const filtrados = filtroSedeActivo === "TODAS"
            ? resultadosActuales
            : resultadosActuales.filter(item => (item.Sede || "").toLowerCase() === filtroSedeActivo.toLowerCase());

        // Obtener sedes únicas presentes en la respuesta
        const sedesUnicas = [...new Set(resultadosActuales.map(a => a.Sede).filter(Boolean))];

        let barraFiltroHTML = "";
        if (resultadosActuales.length > 1) {
            const pills = ["TODAS", ...sedesUnicas].map(sede => {
                const etiqueta = sede === "TODAS" ? `Todas (${resultadosActuales.length})` : sede;
                const activeClass = filtroSedeActivo.toLowerCase() === sede.toLowerCase() ? "active" : "";
                return `<button type="button" class="sede-pill ${activeClass}" data-sede="${escapeHTML(sede)}">${escapeHTML(etiqueta)}</button>`;
            }).join("");

            barraFiltroHTML = `
                <div class="sede-filter-bar">
                    <span class="results-counter">Mostrando ${filtrados.length} de ${resultadosActuales.length} coincidencia(s)</span>
                    <div class="sede-pills">${pills}</div>
                </div>
            `;
        }

        const tarjetasHTML = filtrados.map((a, idx) => {
            const nombre = escapeHTML(a.ApellidosNombres ?? a.apellidos_nombres ?? a.nombre ?? "Sin nombre");
            const dni = escapeHTML(a.DNI ?? a.dni ?? "-");
            const salon = escapeHTML(a.Salon ?? a.salon ?? "-");
            const sede = escapeHTML(a.Sede ?? a.sede ?? "-");

            return `
                <article class="student-card" style="animation-delay: ${idx * 0.04}s">
                    <div class="student-header">
                        <div>
                            <span class="student-tag">
                                <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round">
                                    <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"></path>
                                    <circle cx="12" cy="7" r="4"></circle>
                                </svg>
                                Alumno Matriculado
                            </span>
                            <h2 class="student-name">${nombre}</h2>
                            <div class="student-meta">
                                <span class="meta-chip">DNI: <strong>${dni}</strong></span>
                            </div>
                        </div>
                    </div>

                    <div class="assignment-box">
                        <div class="assignment-item">
                            <span class="assignment-label">Salón Asignado</span>
                            <span class="salon-value">${salon}</span>
                        </div>
                        <div class="assignment-item sede-col">
                            <span class="assignment-label">Sede</span>
                            <span class="sede-badge">
                                <span class="sede-dot"></span>
                                ${sede}
                            </span>
                        </div>
                    </div>
                </article>
            `;
        }).join("");

        contenedor.innerHTML = barraFiltroHTML + tarjetasHTML;

        // Asignar eventos a las píldoras de filtro por sede
        contenedor.querySelectorAll(".sede-pill").forEach(btn => {
            btn.addEventListener("click", () => {
                filtroSedeActivo = btn.getAttribute("data-sede");
                renderizarResultados();
            });
        });
    };

    form.addEventListener("submit", async (e) => {
        e.preventDefault();
        const q = input.value.replace(/\D/g, "").trim();
        if (q.length !== 8) {
            contenedor.classList.remove("hidden");
            contenedor.innerHTML = `
                <div class="alert-box alert-warning">
                    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
                        <circle cx="12" cy="12" r="10"></circle>
                        <line x1="12" y1="8" x2="12" y2="12"></line>
                        <line x1="12" y1="16" x2="12.01" y2="16"></line>
                    </svg>
                    <span>Por favor, ingresa un número de DNI válido de 8 dígitos.</span>
                </div>
            `;
            input.focus();
            return;
        }

        filtroSedeActivo = "TODAS";
        btnBuscar.disabled = true;
        contenedor.classList.remove("hidden");
        contenedor.innerHTML = `
            <div class="loading-box">
                <div class="spinner"></div>
                <span>Consultando base de datos ALBA...</span>
            </div>
        `;

        try {
            const res = await fetch(`/api/buscar?q=${encodeURIComponent(q)}`);
            const data = await res.json();

            if (data.encontrado && Array.isArray(data.datos) && data.datos.length > 0) {
                resultadosActuales = data.datos;
                renderizarResultados();
            } else {
                resultadosActuales = [];
                contenedor.innerHTML = `
                    <div class="alert-box alert-warning">
                        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
                            <circle cx="12" cy="12" r="10"></circle>
                            <line x1="12" y1="8" x2="12" y2="12"></line>
                            <line x1="12" y1="16" x2="12.01" y2="16"></line>
                        </svg>
                        <span>${escapeHTML(data.mensaje || "No se encontraron resultados.")}</span>
                    </div>
                `;
            }
        } catch (err) {
            resultadosActuales = [];
            contenedor.innerHTML = `
                <div class="alert-box alert-error">
                    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
                        <polygon points="7.86 2 16.14 2 22 7.86 22 16.14 16.14 22 7.86 22 2 16.14 2 7.86 7.86 2"></polygon>
                        <line x1="12" y1="8" x2="12" y2="12"></line>
                        <line x1="12" y1="16" x2="12.01" y2="16"></line>
                    </svg>
                    <span>Error de conexión con el servidor. Verifica que Flask y MySQL estén activos.</span>
                </div>
            `;
        } finally {
            btnBuscar.disabled = false;
            input.select();
        }
    });
});
